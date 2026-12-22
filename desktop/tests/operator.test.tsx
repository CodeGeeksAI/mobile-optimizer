// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import App from "../src/App";
import { OperatorSession } from "../src/OperatorSession";

function phone(serial: string) {
  return {
    status: "ready", phone: { serial, model: "Same model", android: "15", battery: 95, free: 500, total: 1000 },
    devices: ["FAKE123", "FAKE456"].map(serial => ({ serial, state: "device" })),
  };
}

function mount() {
  render(<OperatorSession><App /></OperatorSession>);
}

beforeEach(() => {
  const values = new Map<string, string>([["locale", "en"], ["codexPaused", "no"], ["thumbnail.keep.FAKE123", "true"]]);
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
  });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
});

afterEach(() => {
  cleanup();
  clearMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("startup never reads personal data while cleanup is pending or unavailable", async () => {
  localStorage.setItem("locale", "it");
  let reject!: () => void;
  const waiting = new Promise((_, fail) => { reject = fail; });
  const calls: string[] = [];
  mockIPC(command => {
    calls.push(command);
    return calls.length === 1 ? waiting : "idle";
  });
  mount();
  expect(screen.queryByRole("complementary")).toBeNull();
  await act(async () => reject());
  expect(screen.getByRole("alert").textContent).toContain("Impossibile");
  await userEvent.click(screen.getByText("Riprova"));
  expect(await screen.findByText("Avvia sessione cliente")).toBeTruthy();
  expect(calls).toEqual(["operator_session", "operator_session"]);
});

test("end and phone chooser clear drafts and never reuse personal sign-in or thumbnail settings", async () => {
  let personal = true;
  let serial = "FAKE123";
  const actions: string[] = [];
  const loginChecks: boolean[] = [];
  mockIPC((command, data) => {
    if (command === "operator_session") {
      const { action } = data as { action: string };
      actions.push(action);
      personal = action === "startup" || action === "personal";
      return personal ? "personal" : action === "begin" ? "customer" : "idle";
    }
    if (command === "connection") return phone(serial);
    if (command === "codex_status") {
      loginChecks.push(personal);
      return { status: "connected" };
    }
    throw Error(command);
  });
  const user = userEvent.setup();
  mount();
  const question = () => screen.getByRole<HTMLInputElement>("textbox", { name: /Show files/ });
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  await screen.findByRole("heading", { name: "Same model" });
  await click("Settings");
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Same model" });
  await user.type(question(), "private customer draft");
  await click("Settings");
  expect(screen.queryByText("Thumbnails")).toBeNull();
  expect(screen.getByText("Professional destinations")).toBeTruthy();
  await click("End session");
  expect(screen.queryByRole("complementary")).toBeNull();
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Same model" });
  expect(question().value).toBe("");
  await user.type(question(), "another draft");
  await user.selectOptions(screen.getByLabelText("Choose phone"), "FAKE456");
  expect(screen.queryByRole("complementary")).toBeNull();
  serial = "FAKE456";
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Same model" });
  expect(question().value).toBe("");
  await click("End session");
  await click("Return to personal mode");
  await screen.findByRole("heading", { name: "Same model" });
  expect(loginChecks.length).toBeGreaterThan(0);
  expect(loginChecks.every(Boolean)).toBe(true);
  expect(localStorage.getItem("thumbnail.keep.FAKE123")).toBe("true");
  expect(actions).toEqual(["startup", "begin", "end", "begin", "end", "begin", "end", "personal"]);
});

test("USB interruption locks the screen and only resumes by explicit original-phone check", async () => {
  vi.useFakeTimers();
  let current = "FAKE123";
  mockIPC((command, data) => {
    if (command === "operator_session") return (data as { action: string }).action === "begin" ? "customer" : "idle";
    if (command === "connection") return current ? phone(current) : { status: "no_device", devices: [] };
    throw Error(command);
  });
  await act(async () => mount());
  const click = (name: string) => act(async () => { fireEvent.click(screen.getByText(name)); });
  await click("Start customer session");
  expect(screen.getByRole("heading", { name: "Same model" })).toBeTruthy();
  current = "";
  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(screen.queryByRole("complementary")).toBeNull();
  current = "FAKE456";
  await click("Resume with same customer");
  expect(screen.getByRole("alert").textContent).toContain("Cannot verify");
  expect(screen.queryByText("Same model")).toBeNull();
  current = "FAKE123";
  await click("Resume with same customer");
  expect(screen.getByRole("heading", { name: "Same model" })).toBeTruthy();
});

test("a late private suggestion cannot populate or save in a new customer session", async () => {
  let answer!: (payload: unknown) => void;
  const pending = new Promise(resolve => { answer = resolve; });
  const commands: string[] = [];
  mockIPC((command, data) => {
    if (command === "operator_session") return (data as { action: string }).action === "begin" ? "customer" : "idle";
    if (command === "connection") return phone("FAKE123");
    commands.push(command);
    if (command === "ask_history") return pending;
    throw Error(command);
  });
  const user = userEvent.setup();
  mount();
  const start = async () => {
    await user.click(await screen.findByText("Start customer session"));
    await screen.findByRole("heading", { name: "Same model" });
  };
  await start();
  await user.type(screen.getByRole("textbox", { name: /Show files/ }), "find customer.pdf{Enter}");
  expect(commands).toContain("ask_history");
  await user.click(screen.getByText("End session"));
  await start();
  await act(async () => answer({ status: "answered", answer: "Old private suggestion" }));
  expect(screen.queryByText("Old private suggestion")).toBeNull();
  expect(commands).not.toContain("conversation");
  expect(commands).not.toContain("assistant_request");
});

test.each(["end", "restart"])("only explicitly reviewed professional shortcuts survive a customer change after %s", async close => {
  const home = mkdtempSync(resolve(tmpdir(), "operator-shortcuts-"));
  let session: string | undefined;
  const calls: string[] = [];
  function cli(args: string[], input?: unknown) {
    const result = execFileSync("python3", [
      resolve("../plugins/mobile-optimizer/scripts/mobile_optimizer.py"), "--json", ...args,
    ], { encoding: "utf8", input: JSON.stringify(input),
      env: { ...process.env, MOBILE_OPTIMIZER_HOME: home, MOBILE_OPTIMIZER_SESSION: session } });
    return JSON.parse(result).data;
  }
  mockIPC((command, data) => {
    calls.push(command);
    if (command === "operator_session") {
      const { action } = data as { action: string };
      if (action === "startup" && !session) return "idle";
      if (action === "startup") session = undefined;
      const state = cli(["operator", action, "--confirm"]);
      session = state.session;
      return state.mode;
    }
    if (command === "connection") return phone("FAKE123");
    if (command === "ask_history") return { status: "answered", answer: "First customer answer" };
    if (command === "assistant_phrases") {
      const { request, professional, serial } = data as { request: { action: string }; professional: boolean; serial: string };
      const flags = ["list", "review"].includes(request.action) ? [] : ["--confirm"];
      return cli(["--serial", serial, "assistant", "phrases", ...flags],
        { ...request, scope: professional ? "professional" : undefined });
    }
    throw Error(command);
  });
  const user = userEvent.setup();
  const click = async (label: string) => user.click(await screen.findByText(label));
  try {
    mount();
    await click("Start customer session");
    await screen.findByRole("heading", { name: "Same model" });
    await user.type(await screen.findByRole("textbox", { name: /Show files/ }), "private customer question{Enter}");
    await screen.findByText("First customer answer");
    expect(calls).not.toContain("assistant_phrases");
    await click("Temporary chat");
    expect(screen.queryByText("Save conversations on this Mac")).toBeNull();
    expect(screen.queryByText("Saved phrases")).toBeNull();
    await click("Professional shortcuts");
    const choice = await screen.findByRole("option", { name: "heavy rotation" });
    await user.selectOptions(choice.closest("select")!, "heavy rotation");
    const meaning = screen.getByLabelText<HTMLInputElement>("Meaning");
    expect(meaning.value).toBe("");
    await user.type(meaning, "show videos");
    await click("Review meaning");
    await screen.findByText("Show · Videos");
    expect(screen.queryByText("Save for all customers")).toBeNull();
    await click("This is what I mean");
    await click("Save for all customers");
    await screen.findByText("Disable");
    const pending = await screen.findByRole("option", { name: "quick check" });
    await user.selectOptions(pending.closest("select")!, "quick check");
    await user.type(meaning, "show documents");
    await click("Review meaning");
    await click("This is what I mean");
    if (close === "restart") {
      cleanup();
      mount();
    } else await click("End session");
    await click("Start customer session");
    await screen.findByRole("heading", { name: "Same model" });
    await click("Temporary chat");
    expect(screen.queryByText("First customer answer")).toBeNull();
    expect(screen.queryByText("private customer question")).toBeNull();
    await click("Temporary chat");
    await click("Settings");
    await click("Professional shortcuts");
    await screen.findByText("Show · Videos");
    expect(screen.queryByText("Show · Documents")).toBeNull();
    expect(screen.queryByText("Save for all customers")).toBeNull();
    expect(screen.getByLabelText<HTMLInputElement>("Meaning").value).toBe("");
    await click("Edit");
    await user.type(screen.getByLabelText("Meaning"), "show screenshots");
    await click("Review meaning");
    await click("This is what I mean");
    await click("Save for all customers");
    await screen.findByText("Show · Screenshots");
    await click("Disable");
    await screen.findByText("Enable");
    await click("Forget");
    expect(screen.queryByText("Show · Screenshots")).toBeNull();
    expect(calls).not.toContain("conversation");
  } finally { rmSync(home, { recursive: true, force: true }); }
}, 15000);
