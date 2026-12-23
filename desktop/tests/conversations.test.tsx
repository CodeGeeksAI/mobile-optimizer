// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Assistant } from "../src/Assistant";

let home: string;
beforeEach(() => {
  home = mkdtempSync(join(tmpdir(), "optimizer-chat-"));
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
});
afterEach(() => {
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
  rmSync(home, { recursive: true, force: true });
});

function cli(serial: string, args: string[], input?: unknown) {
  const script = resolve("../plugins/mobile-optimizer/scripts/mobile_optimizer.py");
  return JSON.parse(execFileSync("python3", [script, "--json", "--serial", serial, "conversations", ...args], {
    input: JSON.stringify(input), encoding: "utf8", env: { ...process.env, MOBILE_OPTIMIZER_HOME: home },
  })).data;
}

function bridge(provider?: (question: string) => Promise<unknown>) {
  const writes: string[] = [];
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "disconnected" };
    const { serial, request, question, connected } = args as {
      serial: string; question: string; connected: boolean;
      request: { action: string; id: string | null; enabled: boolean; question: string; answer: string };
    };
    if (command === "ask_history") return cli(serial, connected ? ["ask", "--connected"] : ["ask"], { question });
    if (command === "conversation") {
      const flags = [request.action];
      if (request.id) flags.push("--id", request.id);
      if (request.action === "history") flags.push("--history", request.enabled ? "on" : "off");
      if (["delete", "append", "history"].includes(request.action)) flags.push("--confirm");
      if (request.action === "append") writes.push(request.question);
      return cli(serial, flags, request.action === "append" ? { question: request.question, answer: request.answer } : undefined);
    }
    if (command === "assistant_request" && provider) {
      if (request.action === "connect") return { provider: "codex", billing: "plan", status: "connected" };
      return provider(request.question);
    }
    throw new Error(command);
  });
  return writes;
}

test.each(["en", "it"] as const)("offline activity, temporary session, restart and history off in %s", async language => {
  const it = language === "it";
  const user = userEvent.setup();
  const writes = bridge();
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  const day = yesterday.toLocaleDateString("sv-SE");
  const folder = join(home, "FAKE", "test");
  mkdirSync(folder, { recursive: true });
  const journal = join(folder, "journal.jsonl");
  const entry = JSON.stringify({ serial: "FAKE", time: day + " 12:00:00", action: "copy", outcome: "copied", detail: "private.pdf" });
  writeFileSync(journal, entry);
  const question = it ? "Cosa è cambiato ieri?" : "What changed yesterday?";
  const history = it ? "Conversazioni" : "Conversations";
  const temporary = it ? "Chat temporanea" : "Temporary chat";
  const button = (name: string) => screen.getByRole("button", { name });
  const phone = (serial: string) => <Assistant serial={serial} title="Test" language={language} />;
  const first = render(phone("FAKE"));
  await user.type(screen.getByRole("textbox"), question + "{Enter}");
  expect(await screen.findByText(/(Records|Voci) 1/)).toBeTruthy();
  expect(screen.queryByText(/private.pdf/)).toBeNull();
  await user.click(button(history));
  await user.click(button(temporary));
  await user.type(screen.getByRole("textbox"), "Free space?{Enter}");
  expect(await screen.findByText(/Reconnect this phone/)).toBeTruthy();
  first.unmount();

  const second = render(phone("OTHER"));
  await user.click(button(history));
  expect(await screen.findByText(it ? "Nessuna conversazione salvata." : "No saved conversations.")).toBeTruthy();
  second.rerender(phone("FAKE"));
  await user.click(button(history));
  const select = await screen.findByRole<HTMLSelectElement>("combobox");
  expect(select.options.length).toBe(2);
  await user.selectOptions(select, select.options[1]);
  expect(await screen.findByText(question)).toBeTruthy();
  expect(screen.queryByText("Free space?")).toBeNull();
  await user.click(screen.getByRole("checkbox"));
  await user.click(button(it ? "Cronologia disattivata" : "History off"));
  await user.type(screen.getByRole("textbox"), "Activity today?{Enter}");
  expect(await screen.findByText(/No activity recorded for this phone/)).toBeTruthy();
  expect(writes).toEqual([question]);
  expect(cli("FAKE", ["list"]).history).toBe(false);
  expect(readFileSync(journal, "utf8")).toBe(entry);
}, 15000);

test.each(["delete", "switch"])("discard late provider text after %s", async action => {
  let reply!: (result: unknown) => void;
  const answers = new Promise(resolve => { reply = resolve; });
  const provider = vi.fn(() => answers);
  const writes = bridge(provider);
  const user = userEvent.setup();
  const phone = (serial: string) => <Assistant serial={serial} title="Test" language="en"
      report={{ serial, total_bytes: 100, free_bytes: 10 }} />;
  const ui = render(phone("FAKE"));
  await user.type(screen.getByRole("textbox"), "What changed yesterday?{Enter}");
  await screen.findByText(/No activity recorded for this phone/);
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await user.type(screen.getByRole("textbox"), "Explain my storage?{Enter}");
  expect(provider).toHaveBeenCalledOnce();
  expect(screen.getByRole("status")).toBeTruthy();
  if (action === "delete") {
    await user.click(screen.getByRole("button", { name: "Conversations" }));
    const panel = within(screen.getByRole("region", { name: "Conversations" }));
    await user.click(panel.getByText("Delete conversation"));
    await user.click(panel.getByText("Delete from this Mac"));
    expect(await panel.findByText("No saved conversations.")).toBeTruthy();
  } else {
    ui.rerender(phone("OTHER"));
  }
  await act(async () => reply({ status:"answered", provider:"codex", billing:"plan", answer:"Late answer." }));
  expect(screen.queryByText("Late answer.")).toBeNull();
  expect(writes).toEqual(["What changed yesterday?"]);
  expect(cli("FAKE", ["list"]).conversations).toHaveLength(action === "delete" ? 0 : 1);
  expect(cli("OTHER", ["list"]).conversations).toHaveLength(0);
}, 10000);

test("a saved phone can answer help without offering live controls or using the connected account", async () => {
  const provider = vi.fn();
  const writes = bridge(provider);
  const user = userEvent.setup();
  render(<Assistant serial="FAKE" title="Test" language="en"
    report={{ serial: "FAKE", total_bytes: 100, free_bytes: 10, historical: true }} />);
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await user.type(screen.getByRole("textbox"), "Aiuto{Enter}");
  await screen.findByText(/Collega un telefono Android.*misure salvate/);
  expect(screen.queryByRole("button", { name: "Browse files" })).toBeNull();
  await user.type(screen.getByRole("textbox"), "Spiegami lo spazio cosmico{Enter}");
  await screen.findByText(/gestire il telefono/);
  expect(provider).not.toHaveBeenCalled();
  expect(writes).toEqual([]);
});
