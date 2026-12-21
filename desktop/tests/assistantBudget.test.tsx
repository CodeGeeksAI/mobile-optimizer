// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Assistant } from "../src/Assistant";
import type { Budget } from "../src/assistantBridge";

afterEach(() => {
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
});

const report = { serial: "FAKE", total_bytes: 100, free_bytes: 10 };
const budget = { token_limit: 10000, tokens: 750, calls: 1, wait_ms: 4000, consultations: 0, correcting: false, corrected: false };
type Request = { token_limit?: number; budget?: Budget; consent?: string; question: string };

function setup(replies: object[]) {
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  const calls: Request[] = [];
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "connected" };
    expect(command).toBe("assistant_request");
    const { provider, billing, request } = args as { provider: string; billing: string; request: Request };
    expect([provider, billing]).toEqual(["codex", "plan"]);
    calls.push(request);
    return { provider, billing, ...replies.shift() };
  });
  const user = userEvent.setup();
  const ui = render(<Assistant title="Storage" language="en" report={report} />);
  return { calls, user, ui };
}

const question = "How much free space?";
const retry = { status: "network", shared: { question }, partial: "Free 10 B.", budget };
const reason = { status: "limit", limit_reason: "wait", shared: { question }, partial: "Free 10 B.",
  budget: { ...budget, wait_ms: 60000, calls: 2, tokens: 780 },
  usage: { input_tokens: 25, output_tokens: 5, total_tokens: 30 } };

test("retry charges the same request, Continue renews limits and preserves the estimated session", async () => {
  const { calls, user } = setup([retry, reason, { status: "answered", answer: "Ten bytes available.", shared: { question },
    budget: { ...budget, tokens: 40 }, usage: { input_tokens: 20, output_tokens: 20, total_tokens: 40 } }]);
  const settings = await screen.findByRole("button", { name: /Codex ·/ });
  await user.type(screen.getByRole("textbox"), question + "{Enter}");
  const details = await screen.findByText("Request details");
  expect(details.closest("details")?.open).toBe(false);
  await user.click(details);
  expect(screen.getByRole("row", { name: "Total tokens Unavailable Unavailable" })).toBeTruthy();
  expect(screen.getByRole("row", { name: "Total including estimates 750 750" })).toBeTruthy();
  expect(calls).toHaveLength(1);
  await user.click(screen.getByText("Retry"));
  expect(calls[1].budget).toEqual(budget);
  expect((await screen.findByRole("alert")).textContent).toContain("Free 10 B.");
  expect(screen.getByText("60 s")).toBeTruthy();
  expect(screen.getByRole("row", { name: "Total including estimates 780 780" })).toBeTruthy();
  expect(calls).toHaveLength(2);
  await user.click(settings);
  const limit = screen.getByLabelText("Token limit per request");
  await user.clear(limit);
  await user.type(limit, "12000");
  await user.click(settings);
  await user.click(screen.getByText("Continue"));
  await screen.findByText("Ten bytes available.");
  expect(calls[2].question).toEqual(question);
  expect(calls[2].budget).toBeUndefined();
  expect(calls[2].token_limit).toBe(12000);
  expect(screen.getByRole("row", { name: "Total including estimates 40 820" })).toBeTruthy();
});

test("replaced measurements cannot be resumed", async () => {
  const { calls, user, ui } = setup([reason]);
  await screen.findByRole("button", { name: /Codex ·/ });
  await user.type(screen.getByRole("textbox"), question + "{Enter}");
  const resume = await screen.findByText("Continue");
  ui.rerender(<Assistant title="Storage" language="en" report={{ ...report, free_bytes: 23 }} />);
  await user.click(resume);
  await screen.findByText(/Your view has changed/);
  expect(calls).toHaveLength(1);
});

test("zero local usage is distinct from a missing provider count", async () => {
  const { user } = setup([{ status: "limit", limit_reason: "tokens", partial: "Liberi 10 B.",
    budget: { ...budget, calls: 0, wait_ms: 0, tokens: 0 } }]);
  await screen.findByRole("button", { name: /Codex ·/ });
  await user.type(screen.getByRole("textbox"), "Quanto spazio ho?{Enter}");
  await screen.findByText("Continua");
  await user.click(screen.getByText("Request details"));
  expect(screen.getByText("Local only")).toBeTruthy();
  expect(screen.getByRole("row", { name: "Total tokens 0 0" })).toBeTruthy();
  expect(screen.queryByText("Total including estimates")).toBeNull();
});

test("phone investigation keeps readings at the consultation limit and requires Continue", async () => {
  const { calls, user } = setup([{ status: "limit", limit_reason: "consultations",
    partial: "RAM · 2 GB. CPU · Pending", budget: { ...budget, calls: 0, tokens: 0, wait_ms: 0, consultations: 10 } },
    { status: "answered", answer: "Fresh reading", budget: { ...budget, calls: 0, tokens: 0 } }]);
  await screen.findByRole("button", { name: /Codex ·/ });
  await user.type(screen.getByRole("textbox"), "My phone is slow{Enter}");
  const panel = await screen.findByRole("alert");
  expect(panel.textContent).toContain("RAM · 2 GB. CPU · Pending");
  expect(panel.textContent).not.toMatch(/filters|highlight/);
  expect(calls).toHaveLength(1);
  await user.click(screen.getByText("Continue"));
  expect(await screen.findByText("Fresh reading")).toBeTruthy();
  expect(calls).toHaveLength(2);
  expect(calls[1].budget).toBeUndefined();
});

test("a correction keeps the same budget through a fresh disclosure review", async () => {
  const question = "What storage is left for Example?";
  const first = { ...budget, correcting: true };
  const shared = { question };
  const { calls, user } = setup([
    { status: "clarify", budget: first, shared },
    { status: "preview", shared, disclosure_id: "fresh", recipient: "api.openai.com" },
    { status: "clarify", shared, limit_reason: "correction",
      budget: { ...budget, calls: 2, corrected: true, tokens: 1000 } },
  ]);
  await screen.findByRole("button", { name: /Codex ·/ });
  await user.type(screen.getByRole("textbox"), question + "{Enter}");
  await user.click(await screen.findByText("Request correction"));
  expect(calls[1].budget).toEqual(first);
  expect(calls[1].consent).toBeUndefined();
  await user.click(await screen.findByText("Send once"));
  expect(calls[2].consent).toBe("fresh");
  expect(calls[2].budget).toEqual(first);
  expect(screen.queryByText("Request correction")).toBeNull();
  expect(await screen.findByText("One correction already attempted.")).toBeTruthy();
  expect(calls).toHaveLength(3);
});
