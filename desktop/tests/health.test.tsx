// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import App from "../src/App";
import type { HealthSummary } from "../src/useHealth";

function sample(serial: string): HealthSummary {
  return {
    serial, measured_at: new Date().toISOString(), security_patch: "2026-02-01",
    charge_percent: { value: 0, status: "info" },
    battery_condition: { value: 2, status: "ok" },
    temperature_c: { value: null, status: "unavailable" },
    free_bytes: { value: 1024, status: "warning" },
    available_ram_bytes: { value: 2 ** 31, status: "info" },
    uptime_days: { value: 1, status: "ok" },
    patch_age_days: { value: 201, status: "warning" },
  };
}

function ready(serial: string) {
  return { status: "ready", devices: [], phone: { serial, model: serial, android: "15", battery: 0, total: 99999, free: 1024 } };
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

test.each([
  ["en", "light", "Health", "Battery temperature", "Unavailable", "Charge", "Good", "201 days"],
  ["it", "dark", "Salute", "Temperatura batteria", "Non disponibile", "Carica", "Buona", "201 giorni"],
])("local keyboard drill-down into Health in %s", async (locale, theme, title, temp, missing, charge, good, age) => {
  vi.spyOn(navigator, "language", "get").mockReturnValue(locale);
  vi.spyOn(localStorage, "getItem").mockImplementation(key => key === "theme" ? theme : null);
  const calls: string[] = [];
  mockIPC(command => {
    if (command === "codex_status") return { status: "disconnected" };
    calls.push(command);
    return command === "connection" ? ready("FIRST") : sample("FIRST");
  });
  const user = userEvent.setup();
  render(<App />);
  const button = await screen.findByRole("button", { name: new RegExp(temp) });
  expect(button.textContent).toContain(missing);
  expect(document.documentElement.dataset.theme).toBe(theme);
  button.focus();
  await user.keyboard("{Enter}");
  const article = screen.getByRole("article", { name: temp });
  expect(document.activeElement).toBe(article);
  expect(within(article).getByText(missing)).toBeTruthy();
  expect(screen.getByRole("heading", { name: title })).toBeTruthy();
  expect(screen.getByRole("article", { name: charge }).textContent).toContain("0%");
  expect(screen.getByText(good)).toBeTruthy();
  expect(screen.getByText("2026-02-01 · " + age)).toBeTruthy();
  expect(calls).toEqual(["connection", "health_summary"]);
});

test("samples independently of doctor, expires stale values and recovers", async () => {
  vi.useFakeTimers();
  const first = sample("FIRST");
  let reads = 0;
  let polls = 0;
  mockIPC(command => {
    if (command === "connection") { polls++; return ready("FIRST"); }
    if (command !== "health_summary") return {};
    reads++;
    if (reads <= 3) return first;
    if (reads === 4) throw new Error("offline");
    return sample("FIRST");
  });
  await act(async () => { render(<App />); });
  await act(() => vi.advanceTimersByTimeAsync(59_000));
  expect(polls).toBeGreaterThan(10);
  expect(reads).toBe(1);
  expect(screen.getByText("Good")).toBeTruthy();
  await act(() => vi.advanceTimersByTimeAsync(31_000));
  expect(reads).toBe(2);
  expect(screen.getByText(/Readings expired/)).toBeTruthy();
  expect(screen.queryByText("Good")).toBeNull();
  await act(() => vi.advanceTimersByTimeAsync(30_000));
  expect(screen.getByText(/Readings expired/)).toBeTruthy();
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(screen.getByText(/Read failed/)).toBeTruthy();
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(screen.getByText("Good")).toBeTruthy();
});

test("late replies cannot cross a switch, disconnect or reconnect", async () => {
  vi.useFakeTimers();
  let active = "FIRST";
  const reads: string[] = [];
  const replies: ((value: HealthSummary) => void)[] = [];
  mockIPC((command, args) => {
    if (command === "connection") return active ? ready(active) : { status: "no_device", devices: [] };
    if (command !== "health_summary") return {};
    reads.push((args as { serial: string }).serial);
    return new Promise<HealthSummary>(resolve => { replies.push(resolve); });
  });
  async function switchTo(serial: string) {
    active = serial;
    await act(() => vi.advanceTimersByTimeAsync(3000));
  }
  await act(async () => { render(<App />); });
  await switchTo("SECOND");
  await act(async () => replies[0](sample("FIRST")));
  expect(screen.queryByText("Good")).toBeNull();
  await switchTo("");
  expect(screen.queryByText("Health")).toBeNull();
  await switchTo("SECOND");
  await act(async () => replies[1](sample("SECOND")));
  expect(screen.queryByText("Good")).toBeNull();
  await act(async () => replies[2](sample("FIRST")));
  expect(screen.getByText(/Read failed/)).toBeTruthy();
  expect(reads).toEqual(["FIRST", "SECOND", "SECOND"]);
});

test("a missing capacity cannot hide other indicators or show an invented zero", async () => {
  const connection = ready("FIRST");
  mockIPC(command => command === "connection" ?
    { ...connection, phone: { ...connection.phone, free: null, total: null } } : sample("FIRST"));
  render(<App />);
  expect(await screen.findByText("Good")).toBeTruthy();
  expect(screen.queryByRole("progressbar")).toBeNull();
  expect(screen.queryByText("0 B")).toBeNull();
});
