// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Assistant } from "../src/Assistant";
import type { AssistantResult } from "../src/assistantBridge";

let home: string;
afterEach(() => {
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
  rmSync(home, { recursive: true, force: true });
});

const report = { serial: "FAKE", total_bytes: 100, free_bytes: 10 };
function workspace() {
  home = mkdtempSync(join(tmpdir(), "optimizer-disclosure-"));
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  const approvals: string[] = [];
  const saved: unknown[] = [];
  const previews: AssistantResult[] = [];
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "connected" };
    const { request, provider, billing, question } = args as {
      request: { action: string; consent?: string }; provider: string; billing: string; question: string;
    };
    if (command === "conversation") {
      if (request.action === "append") saved.push(request);
      return { history: true, conversations: [], id: null, turns: [] };
    }
    if (command === "ask_history") return question === "Help"
      ? { status: "help", answer: "Local help." } : { status: "unhandled" };
    expect(command).toBe("assistant_request");
    if (request.action === "connect") return { provider, billing, status: "connected" };
    if (request.consent) {
      approvals.push(request.consent);
      if (approvals.length === 1) return { provider, billing, status: "network" };
      return { provider, billing, status: "answered", answer: "Ten bytes available." };
    }
    // Real local preflight. There is no account, key or saved session in this home.
    const preview = JSON.parse(execFileSync("python3", [
      resolve("../plugins/mobile-optimizer/scripts/mobile_optimizer.py"), "--json", "assistant", request.action,
      "--provider", provider, "--billing", billing, "--confirm",
    ], { env: { ...process.env, MOBILE_OPTIMIZER_HOME: home }, input: JSON.stringify(request), encoding: "utf8" })).data;
    previews.push(preview);
    return preview;
  });
  const user = userEvent.setup();
  const ui = render(<Assistant title="Storage" language="en" serial={report.serial} report={report} />);
  return { user, ui, approvals, previews, saved };
}

test("decline, keep local help, and ask again before retrying a failed disclosure", async () => {
  const { user, approvals, saved, previews } = workspace();
  await screen.findByRole("button", { name: /Codex ·/ });
  const input = screen.getByRole("textbox");
  const question = "How much free space for test@example.invalid?";
  await user.type(input, question + "{Enter}");
  const review = await screen.findByRole("region", { name: "Review before sharing" });
  expect(review.textContent).toContain("OpenAI · Codex");
  expect(review.textContent).toContain("Free 10 B · Total 100 B");
  expect(review.textContent).not.toContain("test@example.invalid");
  expect(within(review).getByText("How much free space for [local-1]")).toBeTruthy();
  expect(review.querySelector("details")?.open).toBe(false);
  await user.click(within(review).getByText("See exact data"));
  expect(within(review).getByText("api.openai.com")).toBeTruthy();
  expect(JSON.parse(review.querySelector("pre")!.textContent!)).toEqual(previews[0].shared);
  await user.click(screen.getByText("Don’t send"));
  expect(approvals).toEqual([]);
  await user.clear(input);
  await user.type(input, "Help{Enter}");
  await screen.findByText("Local help.");
  expect(previews).toHaveLength(1);
  await user.type(input, question + "{Enter}");
  await user.click(await screen.findByText("Send once"));
  expect((await screen.findByRole("alert")).textContent).toContain("Connection failed");
  await user.click(screen.getByLabelText("Send question"));
  expect(approvals).toEqual([previews[1].disclosure_id]);
  await user.click(await screen.findByText("Send once"));
  await screen.findByText("Ten bytes available.");
  expect(approvals).toEqual([previews[1].disclosure_id, previews[2].disclosure_id]);
  expect(saved).toEqual([]);
});

test("typing, changing provider and replacing the measurement invalidate the review", async () => {
  const { user, ui, approvals } = workspace();
  await screen.findByRole("button", { name: /Codex ·/ });
  const input = screen.getByRole("textbox");
  await user.type(input, "Quanto spazio per Tullia?{Enter}");
  await screen.findByText("Invia una volta");
  await user.type(input, "!");
  expect(screen.queryByText("Invia una volta")).toBeNull();
  await user.keyboard("{Enter}");
  await screen.findByText("Invia una volta");
  await user.click(screen.getByRole("button", { name: /Codex ·/ }));
  await user.selectOptions(screen.getByLabelText("Provider"), "claude");
  expect(screen.queryByText("Invia una volta")).toBeNull();
  await user.selectOptions(screen.getByLabelText("Billing"), "api");
  await user.type(screen.getByLabelText("Personal API key"), "example-key");
  await user.click(screen.getByText("Use key for this session"));
  await user.type(input, "Quanto spazio per Tullia?{Enter}");
  const review = await screen.findByRole("region", { name: "Controlla prima di condividere" });
  expect(review.textContent).toContain("Anthropic · Claude");
  expect(review.textContent).not.toContain("example-key");
  ui.rerender(<Assistant title="Storage" language="en" serial={report.serial} report={{ ...report, free_bytes: 15 }} />);
  expect(screen.queryByText("Invia una volta")).toBeNull();
  expect(approvals).toEqual([]);
});
