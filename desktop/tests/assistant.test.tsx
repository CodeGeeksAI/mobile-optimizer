// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Assistant } from "../src/Assistant";
import type { Language } from "../src/i18n";

const report = { serial: "FAKE", total_bytes: 100, free_bytes: 10 };
beforeEach(() => {
  const values = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  cleanup();
  clearMocks();
});

test.each([
  ["en", "Connect assistant", "Continue with ChatGPT", "Send question"],
  ["it", "Collega assistente", "Continua con ChatGPT", "Invia domanda"],
])("plan login and storage question only on explicit actions in %s", async (locale, setup, connect, send) => {
  const language = locale as Language;
  const calls: string[] = [];
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "disconnected" };
    expect(command).toBe("assistant_request");
    const { request, billing, provider, apiKey } = args as {
      request: {action: string}; billing: string; provider: string; apiKey: string | null;
    };
    calls.push(request.action);
    expect(billing).toBe("plan");
    expect(apiKey).toBeNull();
    return { billing, provider, status: request.action === "connect" ? "connected" : "answered",
      answer: "<img src=x onerror=deleteAll()>" };
  });
  const user = userEvent.setup();
  const ui = render(<Assistant title="Storage" language={language} report={report} />);
  expect(calls).toEqual([]);
  await user.click(screen.getByText(setup));
  await user.click(screen.getByText(connect));
  expect(calls).toEqual(["connect"]);
  await user.type(screen.getByRole("textbox"), "Storage?");
  await user.click(screen.getByLabelText(send));
  expect(await screen.findByText(/<img/)).toBeTruthy();
  expect(document.querySelector(".assistant-answer img")).toBeNull();
  expect(calls).toEqual(["connect", "explain"]);
  ui.rerender(<Assistant title="Storage" language={language} report={{ ...report, free_bytes: 12 }} />);
  expect(screen.queryByText(/<img/)).toBeNull();
});

test.each([
  ["en", "Connect assistant", "Provider", "Billing", "Personal API key", "Use key for this session", "Send question"],
  ["it", "Collega assistente", "Fornitore", "Fatturazione", "Chiave API personale", "Usa la chiave per questa sessione", "Invia domanda"],
])("Claude requires an independent key and cannot expose prior text (%s)", async (locale, setup, providerLabel, billingLabel, keyLabel, activate, send) => {
  const calls: string[] = [];
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "disconnected" };
    expect(command).toBe("assistant_request");
    const { request, billing, provider, apiKey } = args as {
      request: {action: string; question: string}; billing: string; provider: string; apiKey: string;
    };
    calls.push(request.action);
    expect(provider).toBe("claude");
    expect(billing).toBe("api");
    expect(apiKey).toBe("sample-key");
    if (request.action === "explain") {
      expect(request.question).toBe("Space?");
      return { billing, provider, status: "answered", answer: "Ten bytes available." };
    }
    return { billing, provider, status: "connected" };
  });
  const user = userEvent.setup();
  render(<Assistant title="Storage" language={locale as Language} report={report} />);
  await user.type(screen.getByRole("textbox"), "Private draft");
  await user.click(screen.getByText(setup));
  await user.selectOptions(screen.getByLabelText(providerLabel), "claude");
  expect(screen.getByText(/Claude Code/)).toBeTruthy();
  expect(screen.queryByDisplayValue("Private draft")).toBeNull();
  expect(calls).toEqual([]);
  await user.selectOptions(screen.getByLabelText(billingLabel), "api");
  await user.type(screen.getByLabelText(keyLabel), "sample-key");
  await user.click(screen.getByText(activate));
  await user.type(screen.getByRole("textbox"), "Space?");
  await user.click(screen.getByLabelText(send));
  expect(await screen.findByText("Ten bytes available.")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: /Claude ·/ }));
  await user.selectOptions(screen.getByLabelText(providerLabel), "codex");
  expect(screen.queryByText("Ten bytes available.")).toBeNull();
  await user.selectOptions(screen.getByLabelText(billingLabel), "api");
  expect((screen.getByLabelText(keyLabel) as HTMLInputElement).value).toBe("");
  expect(calls).toEqual(["connect", "explain"]);
});

test("model selection affects future requests and keeps reported model and session usage", async () => {
  const models: (string | undefined)[] = [];
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "disconnected" };
    expect(command).toBe("assistant_request");
    const { request, billing, provider } = args as {
      request: { action: string; question: string; model?: string }; billing: string; provider: string;
    };
    if (request.action === "connect") return { billing, provider, status: "connected" };
    if (request.action === "models") return { billing, provider, status: "available",
      models: [{ id: "sample", name: "Sample model" }, { id: "locked", name: "Locked model" }] };
    models.push(request.model);
    if (request.model === "locked") return { billing, provider, status: "rejected", requested_model: "locked",
      shared: { question: request.question }, usage: { input_tokens: null, output_tokens: null, total_tokens: null },
      budget: { calls: 1, tokens: 1300, wait_ms: 500 } };
    return { billing, provider, status: "answered", answer: "Ten bytes free.", model: `${request.model ?? "default"}-snapshot`,
      shared: { question: request.question, total_bytes: 100, free_bytes: 10, coverage: "partial" },
      usage: { input_tokens: 15, output_tokens: 5, total_tokens: 20 }, estimated_cost_usd: null };
  });
  const user = userEvent.setup();
  render(<Assistant title="Storage" language="en" report={report} />);
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await user.type(screen.getByRole("textbox"), "Space?");
  await user.click(screen.getByLabelText("Send question"));
  await user.click(await screen.findByText("Request details"));
  expect(screen.getByText("default-snapshot")).toBeTruthy();
  expect(screen.getByText("Unavailable")).toBeTruthy();
  expect(screen.getByText("Partial")).toBeTruthy();
  const settings = () => screen.getByRole("button", { name: /Codex ·/ });
  await user.click(settings());
  await user.click(screen.getByText("Load model options"));
  const select = () => screen.getByLabelText("Model for future requests");
  expect((select() as HTMLSelectElement).value).toBe("");
  await user.selectOptions(select(), "sample");
  expect(screen.getByText("default-snapshot")).toBeTruthy();
  await user.click(screen.getByLabelText("Send question"));
  expect(screen.getByText("sample-snapshot")).toBeTruthy();
  expect(screen.getByRole("row", { name: "Total tokens 20 40" })).toBeTruthy();
  await user.click(settings());
  await user.selectOptions(select(), "locked");
  await user.click(screen.getByLabelText("Send question"));
  expect(screen.getByRole("alert").textContent).toContain("selected model");
  expect(screen.queryByText("sample-snapshot")).toBeNull();
  expect(screen.getByText("locked")).toBeTruthy();
  expect(screen.getByRole("row", { name: "Total tokens Unavailable Unavailable" })).toBeTruthy();
  expect(screen.getByRole("row", { name: "Total including estimates 1,300 1,340" })).toBeTruthy();
  expect(models).toEqual([undefined, "sample", "locked"]);
});

test("a measurement replaced during the provider wait invalidates the response", async () => {
  let release!: () => void;
  const wait = new Promise<void>(resolve => { release = resolve; });
  mockIPC(async command => {
    if (command === "codex_status") return { status: "connected" };
    expect(command).toBe("assistant_request");
    await wait;
    return { provider: "codex", billing: "plan", status: "answered", answer: "Stale measurement",
      shared: { question: "How much free space?" }, usage: { input_tokens: 9, output_tokens: 5, total_tokens: 14 } };
  });
  const user = userEvent.setup();
  const ui = render(<Assistant title="Storage" language="en" report={report} />);
  await screen.findByRole("button", { name: /Codex ·/ });
  await user.type(screen.getByRole("textbox"), "How much free space?{Enter}");
  await screen.findByText("Waiting for a response…");
  ui.rerender(<Assistant title="Storage" language="en" report={{ ...report, free_bytes: 12 }} />);
  await act(async () => release());
  expect((await screen.findByRole("alert")).textContent).toContain("view has changed");
  expect(screen.queryByText("Stale measurement")).toBeNull();
  await user.click(screen.getByText("Request details"));
  expect(screen.getByRole("row", { name: "Total tokens 14 14" })).toBeTruthy();
  await user.click(screen.getByText("Session attempts (1)"));
  expect(await screen.findByText(/Discarded/)).toBeTruthy();
});

test("Codex return keeps the account visible after reopening Files", async () => {
  let authorized = false;
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: authorized ? "connected" : "disconnected" };
    const { request } = args as {request: { action: string }};
    if (request.action === "connect") authorized = true;
    return {provider: "codex", billing: "plan", status: authorized ? "connected" : "disconnected"};
  });
  const user = userEvent.setup();
  const view = () => render(<Assistant title="Files" language="en" report={report} />);
  const first = view();
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await screen.findByRole("button", { name: /Codex/ });
  first.unmount();
  const second = view();
  await user.click(await screen.findByRole("button", { name: /Codex ·/ }));
  expect(screen.getByLabelText("Connected")).toBeTruthy();
  expect(screen.getByText("Codex · Connected")).toBeTruthy();
  expect(screen.queryByText("Connect assistant")).toBeNull();
  await user.click(screen.getByText("Use local features only"));
  second.unmount();
  view();
  expect(screen.getByText("Connect assistant")).toBeTruthy();
});

test("a failed browser return shows the reason inside the open setup panel", async () => {
  mockIPC(command => command === "codex_status" ? { status: "disconnected" } :
    { provider: "codex", billing: "plan", status: "denied" });
  const user = userEvent.setup();
  render(<Assistant title="Files" language="en" report={report} />);
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  const failure = await screen.findByRole("alert");
  expect(failure.closest(".assistant-panel")).toBeTruthy();
  expect(failure.textContent).toContain("Access denied");
  expect(screen.queryByLabelText("Connected")).toBeNull();
});

test.each(["Privacy", "Connect assistant"])("Escape closes %s even when WebKit leaves focus on the page", async name => {
  mockIPC(() => ({ status: "disconnected" }));
  const user = userEvent.setup();
  render(<Assistant title="Storage" language="en" report={report} />);
  const button = screen.getByRole("button", { name });
  await user.click(button);
  button.blur();
  expect(button.getAttribute("aria-expanded")).toBe("true");
  await user.keyboard("{Escape}");
  expect(button.getAttribute("aria-expanded")).toBe("false");
  expect(document.activeElement).toBe(button);
});
