// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import App from "../src/App";
import { OperatorSession } from "../src/OperatorSession";

const serial = "SIM-A";
const sample = { serial, measured_at: "2026-01-03T02:03:04Z" };
const health = { ...sample, temperature_c: { status: "unavailable", value: null } };
const storage = {
  ...sample, root: "/sdcard/", top: 20, total_bytes: 4096, used_bytes: 1024, free_bytes: 3072,
  android_categories: { status: "unavailable", rows: [] },
  files: { status: "partial", count: 0, bytes: 0, categories: [], folders: [], largest: [] },
};
const plan = { ...sample, plan_id: "plan", coverage: "partial", groups: [] };
const performance = {
  ...sample, top: 5, cpu_percent: 28, animations: {}, by_memory: [{ name: "Example", pss_bytes: 1024 }],
};

function setup() {
  let phone: string | undefined = serial;
  const calls: string[] = [];
  const streams: Channel<unknown>[] = [];
  mockIPC((command, data) => {
    calls.push(command);
    if (command === "operator_session") return (data as { action: string }).action === "startup" ? "personal" : "customer";
    if (command === "connection") return phone ? {
      status: "ready", devices: [], phone: { serial: phone, model: phone, android: "15", battery: 30, total: 4096, free: 1024 },
    } : { status: "no_device", devices: [] };
    if (command === "codex_status") return { status: "disconnected" };
    if (command === "ask_history") return { status: "maintenance", proposal: { action: "apps", filter: "unused", days: 183 } };
    if (command === "app_inventory") return { ...sample, apps: [] };
    if (command === "transfer_pending") return { serial, jobs: [] };
    if (command === "scan_files") {
      const { events } = data as { events: Channel<unknown> };
      events.onmessage({ event: "final", data: { serial, status: "complete", count: 0, bytes: 0, sources: [], gaps: [] } });
      return 1;
    }
    if (command === "analyze_phone") return streams.push((data as { events: Channel<unknown> }).events);
    return null;
  });
  return { calls, connect: (next?: string) => { phone = next; },
    emit: (event: string, data: unknown, i = 0) => act(() => streams[i].onmessage({ event, data })) };
}

beforeEach(() => {
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  vi.spyOn(navigator, "language", "get").mockReturnValue("en");
});
afterEach(() => {
  cleanup();
  clearMocks();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test("an idle guided archive does not block analysis in Overview", async () => {
  const { calls } = setup();
  const user = userEvent.setup();
  render(<App />);
  const button = (name: string) => screen.findByRole("button", { name });
  await button("Analyze phone");
  await user.click(await button("Files"));
  await user.click(await button("Archive by year"));
  await screen.findByRole("heading", { name: "Archive by year" });
  await user.click(await button("Overview"));
  await user.click(await button("Analyze phone"));
  expect(calls).toContain("analyze_phone");
  expect(calls).not.toContain("transfer_run");
});

test("a guided archive draft permits unrelated local questions and stays open in Files", async () => {
  const { calls } = setup();
  const user = userEvent.setup();
  render(<App />);
  const button = (name: string) => screen.findByRole("button", { name });
  await button("Analyze phone");
  await user.click(await button("Files"));
  await user.click(await button("Archive by year"));
  await user.click(await button("Overview"));
  await user.type(screen.getByRole("textbox", { name: /Show files/ }), "Show unused apps{Enter}");
  const days = await screen.findByLabelText<HTMLInputElement>("Minimum days since use");
  expect(days.value).toBe("183");
  await user.click(await button("Files"));
  expect(screen.getByRole("heading", { name: "Archive by year" })).toBeTruthy();
  expect(calls).not.toContain("transfer_run");
  expect(calls).not.toContain("assistant_request");
});

test("one explicit analysis across views reuses the measured scope without approval or a provider", async () => {
  const { calls, emit } = setup();
  const user = userEvent.setup();
  render(<App />);
  const button = await screen.findByRole("button", { name: "Analyze phone" });
  expect(calls).not.toContain("analyze_phone");
  button.focus();
  await user.keyboard("{Enter}");
  emit("health", health);
  await user.click(screen.getByRole("button", { name: "Storage" }));
  expect(screen.getByText(/1\/5 · Storage/)).toBeTruthy();
  expect(screen.getByText("Pending · 3")).toBeTruthy();
  emit("storage", storage);
  expect(await screen.findByText(/Partial scan/)).toBeTruthy();
  emit("cleanup", plan);
  emit("apps", { ...sample, apps: [] });
  emit("performance", performance);
  emit("final", { serial, space: "p" });
  const back = () => user.click(screen.getByRole("button", { name: "Back to results" }));
  const open = (name: RegExp) => user.click(within(screen.getByRole("region", { name: "Phone analysis" })).getByRole("button", { name }));
  await back();
  await open(/^Cleanup/);
  expect(screen.getByRole("heading", { name: "Cleanup" })).toBeTruthy();
  await back();
  await open(/^Apps/);
  expect(screen.getByRole("button", { name: "Refresh list" })).toBeTruthy();
  await back();
  await open(/^Performance/);
  expect(screen.getByText("Example")).toBeTruthy();
  await back();
  await open(/^Health/);
  expect(screen.getByRole("article", { name: "Battery temperature" }).textContent).toContain("Unavailable");
  await back();
  await open(/^Storage/);
  expect(await screen.findByText(/Partial scan/)).toBeTruthy();
  expect(calls.filter(command => !["codex_status", "connection", "health_summary"].includes(command))).toEqual(["analyze_phone"]);
});

test("stop in another view preserves earlier readings and ignores late replies in Italian dark mode", async () => {
  vi.spyOn(navigator, "language", "get").mockReturnValue("it");
  vi.spyOn(localStorage, "getItem").mockImplementation(key => key === "theme" ? "dark" : null);
  const { calls, emit } = setup();
  const user = userEvent.setup();
  render(<App />);
  await user.click(await screen.findByRole("button", { name: "Analizza il telefono" }));
  emit("health", null);
  emit("storage", storage);
  await user.click(screen.getByRole("button", { name: "Impostazioni" }));
  await user.click(screen.getByRole("button", { name: "Interrompi" }));
  emit("cleanup", plan);
  await user.click(screen.getByRole("button", { name: "Torna ai risultati" }));
  expect(screen.getByText("Analisi interrotta")).toBeTruthy();
  expect(screen.getByText(/3,0 KB liberi/)).toBeTruthy();
  expect(screen.getAllByText("Saltato")).toHaveLength(3);
  expect(calls).toContain("cancel_scan");
});

test.each(["disconnect", "phone", "customer"])("discards late analysis on %s transition", async change => {
  vi.useFakeTimers();
  const { calls, connect, emit } = setup();
  await act(async () => { render(<OperatorSession><App /></OperatorSession>); });
  await act(async () => { fireEvent.click(screen.getByText("Analyze phone")); });
  emit("health", health);
  if (change === "customer") {
    fireEvent.click(screen.getByText("Settings"));
    await act(async () => { fireEvent.click(screen.getByText("Start customer session")); });
  } else {
    connect(change === "phone" ? "SIM-B" : undefined);
    await act(() => vi.advanceTimersByTimeAsync(3000));
  }
  emit("storage", storage);
  expect(calls).toContain("cancel_scan");
  expect(screen.queryByText(/3.0 KB free/)).toBeNull();
  expect(screen.queryByText("Stop")).toBeNull();
});

test.each(["en", "it"])("shows three engine priorities first and opens measured details in %s", async language => {
  const it = language === "it";
  vi.spyOn(navigator, "language", "get").mockReturnValue(language);
  vi.spyOn(localStorage, "getItem").mockImplementation(key => key === "theme" ? it ? "dark" : "light" : null);
  const { calls, emit } = setup();
  const user = userEvent.setup();
  render(<App />);
  await user.click(await screen.findByRole("button", { name: it ? "Analizza il telefono" : "Analyze phone" }));
  emit("health", { ...health, temperature_c: { status: "warning", value: 46.5 } });
  emit("storage", { ...storage, free_bytes: 0 });
  emit("cleanup", { ...plan, groups: [
    { id: "app-caches", title: "App caches", note: "Rebuilt", action: "trim-caches", handling: "regenerable",
      coverage: "estimated", count: null, bytes: 1073741824 },
    { id: "empty-folders", title: "Empty folders", note: "Tidiness", action: "remove-folders", handling: "folders",
      coverage: "complete", count: 2, bytes: 0 },
  ] });
  emit("apps", { ...sample, apps: [{ package: "example.chat", name: "Chat", idle_days: 80, total_bytes: 660000000, status: "installed" }] });
  emit("performance", performance);
  emit("final", { serial, space: "p", findings: [
    { kind: "heat", priority: "attention", check: "health", value: 46.5 },
    { kind: "low_space", priority: "attention", check: "storage", value: 0 },
    { kind: "cache", priority: "recommended", check: "cleanup", value: 1073741824 },
    { kind: "idle_apps", priority: "review", check: "apps", value: 1 },
    { kind: "empty_folders", priority: "optional", check: "cleanup", value: 2 },
  ] });
  const results = () => within(screen.getByRole("region", { name: it ? "Priorità" : "Priorities" }));
  const back = () => user.click(screen.getByRole("button", { name: it ? "Torna ai risultati" : "Back to results" }));
  const buttons = results().getAllByRole("button").filter(button => !button.hasAttribute("aria-expanded"));
  expect(buttons).toHaveLength(3);
  expect(buttons[0].textContent).toContain(it ? "46,5 °C" : "46.5 °C");
  expect(buttons[1].textContent).toContain("0 B");
  expect(buttons[2].textContent).toContain(it ? "più lentamente" : "more slowly");
  buttons[0].focus();
  await user.keyboard("{Enter}");
  expect(document.activeElement?.getAttribute("aria-label")).toBe(it ? "Temperatura batteria" : "Battery temperature");
  await back();
  await user.click(results().getByRole("button", { name: /cache/ }));
  const cache = screen.getByRole("button", { name: it ? "Cache delle app" : "App caches" });
  expect(cache.getAttribute("aria-expanded")).toBe("true");
  await back();
  results().getByText(it ? /Mostra tutti i risultati/ : /Show all findings/).focus();
  await user.keyboard("{Enter}{Tab}");
  expect(results().getAllByRole("button").filter(button => !button.hasAttribute("aria-expanded"))).toHaveLength(5);
  expect(document.activeElement).toBe(results().getByRole("button", { name: /60/ }));
  await user.keyboard("{Enter}");
  expect(screen.getByRole("spinbutton").getAttribute("value")).toBe("60");
  expect(screen.getByText("Chat")).toBeTruthy();
  expect(calls.filter(command => !["codex_status", "connection", "health_summary"].includes(command))).toEqual(["analyze_phone"]);
});
