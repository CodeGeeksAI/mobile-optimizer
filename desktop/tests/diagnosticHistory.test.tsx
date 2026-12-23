// @vitest-environment jsdom
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";
import { DiagnosticHistory } from "../src/DiagnosticHistory";

const before = {
  source: "compile", pair: 1, phase: "before", status: "partial", measured_at: "2026-03-07T12:05:10.000000+00:00",
  temperature_c: 30.5, free_bytes: 4096, available_ram_bytes: 1024, cpu_percent: 28, cores: 4, sample_seconds: 2, comparable_cpu: false,
};
const report = {
  date_from: "2026-03-01", date_to: "2026-03-30", retention_days: 90,
  samples: [before, { ...before, phase: "after", measured_at: "2026-03-07T12:15:11.000000+00:00",
    free_bytes: 0, cpu_percent: 40, cores: 8, temperature_c: null }],
};

afterEach(() => {
  cleanup();
  clearMocks();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test.each([
  ["en", "light", "Choose phone", "Diagnostics", "History", "After", "From date", "Through date", "Show readings", "7 days"],
  ["it", "dark", "Scegli telefono", "Diagnostica", "Storico", "Dopo", "Dal giorno", "Al giorno", "Mostra letture", "7 giorni"],
])("offline Diagnostics shows only measured data for one profile in %s", async (language, theme, choose, section, title, phase, start, end, show, preset) => {
  vi.stubGlobal("localStorage", { getItem: (key: string) => key === "theme" ? theme : null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  vi.spyOn(navigator, "language", "get").mockReturnValue(language);
  const calls: unknown[] = [];
  mockIPC((command, args) => {
    if (command === "connection") return { status: "no_device", devices: [], profiles: [{ serial: "A", last_seen: before.measured_at }] };
    if (command === "codex_status") return { status: "disconnected" };
    if (command === "saved_storage_report") return null;
    calls.push([command, args]);
    return calls.length === 1 ? report : { ...report, samples: [] };
  });
  const user = userEvent.setup();
  render(<App />);
  await user.selectOptions(await screen.findByLabelText(choose), "A");
  (await screen.findByRole("button", { name: section })).focus();
  await user.keyboard("{Enter}");
  expect(await screen.findByRole("heading", { name: title })).toBeTruthy();
  expect(document.documentElement.dataset.theme).toBe(theme);
  const table = within(await screen.findByRole("table"));
  expect(table.getByText(new Date(before.measured_at).toLocaleString(language))).toBeTruthy();
  expect(table.getByText("0 B")).toBeTruthy();
  expect(table.getByText("—")).toBeTruthy();
  expect(table.getByText(new RegExp(phase))).toBeTruthy();
  expect(screen.getByText(/A dash|Il trattino/)).toBeTruthy();
  expect(screen.getAllByText(/Free space|Spazio libero/)).toHaveLength(1);
  expect(screen.getByText(/CPU comparison unavailable|Confronto CPU non disponibile/)).toBeTruthy();
  await user.click(screen.getByText(preset));
  expect(await screen.findByText(/No readings|Nessuna lettura/)).toBeTruthy();
  fireEvent.change(screen.getByLabelText(start), {target:{value:"2026-03-04"}});
  fireEvent.change(screen.getByLabelText(end), {target:{value:"2026-03-01"}});
  expect(screen.getByRole("alert")).toBeTruthy();
  fireEvent.change(screen.getByLabelText(end), {target:{value:"2026-03-06"}});
  await user.click(screen.getByText(show));
  expect(calls).toEqual([
    ["diagnostic_history", {serial:"A",days:30}], ["diagnostic_history", {serial:"A",days:7}],
    ["diagnostic_history", {serial:"A",dateFrom:"2026-03-04",dateTo:"2026-03-06"}],
  ]);
});

test("readings a second apart stay distinct in a 30-day history", async () => {
  const reading = { ...before, source: "performance", phase: "reading", pair: null, status: null, comparable_cpu: null };
  const next = { ...reading, measured_at: "2026-03-07T12:05:11.000000+00:00", cpu_percent: 31 };
  mockIPC(() => ({ ...report, samples: [reading, next] }));
  render(<DiagnosticHistory serial="A" language="en" />);
  const table = within(await screen.findByRole("table"));
  const rows = table.getAllByRole("row").slice(1);
  expect(rows).toHaveLength(2);
  for (const [index, sample] of [reading, next].entries()) {
    const row = within(rows[index]);
    expect(row.getByText(new Date(sample.measured_at).toLocaleString("en"))).toBeTruthy();
    expect(row.getByText(sample.cpu_percent + "%")).toBeTruthy();
  }
  expect(screen.queryByText(/A dash|A change between readings/)).toBeNull();
});

test("late result is discarded and only an explicit save changes retention", async () => {
  let reply!: (result: typeof report) => void;
  let keep = 90;
  mockIPC((cmd, args) => {
    const {serial, days} = args as {serial:string; days:number};
    if (serial === "A") return new Promise<typeof report>(resolve => { reply = resolve; });
    if (cmd === "set_diagnostic_retention") keep = days;
    return { ...report, samples: [], retention_days: keep };
  });
  const user = userEvent.setup();
  const view = (serial: string) => <DiagnosticHistory language="en" key={serial} serial={serial} />;
  const {rerender} = render(view("A"));
  rerender(view("B"));
  await act(async () => reply(report));
  expect(screen.queryByRole("table")).toBeNull();
  await user.click(await screen.findByText(/retention · 90 days/));
  const field = screen.getByRole("spinbutton");
  await user.clear(field);
  await user.type(field, "10");
  expect(keep).toBe(90);
  await user.click(screen.getByText("Save retention"));
  expect(await screen.findByText(/retention · 10 days/)).toBeTruthy();
});

test("a typed offline history range opens the manual dates without a storage snapshot or provider", async () => {
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  vi.spyOn(navigator, "language", "get").mockReturnValue("en");
  const calls: unknown[] = [];
  mockIPC((command, args) => {
    if (command === "connection") return { status: "no_device", devices: [], profiles: [{ serial: "A", last_seen: before.measured_at }] };
    if (command === "codex_status") return { status: "disconnected" };
    if (command === "saved_storage_report") return null;
    calls.push([command, args]);
    if (command === "ask_history") return {
      status: "maintenance", proposal: { action: "diagnostics", date_from: "2026-03-07", date_to: "2026-03-07" },
      answer: "Last saved reading · 2026-03-07T12:15:11Z · CPU 40%",
    };
    return report;
  });
  const user = userEvent.setup();
  render(<App />);
  await user.selectOptions(await screen.findByLabelText("Choose phone"), "A");
  const question = "What was CPU usage on 2026-03-07?";
  await user.type(screen.getByRole("textbox", { name: /Show files/ }), question + "{Enter}");
  expect(await screen.findByText(/Last saved reading/)).toBeTruthy();
  expect(screen.getAllByDisplayValue("2026-03-07")).toHaveLength(2);
  expect(calls).toEqual([
    ["ask_history", expect.objectContaining({ serial: "A", connected: false, question })],
    ["diagnostic_history", { serial: "A", dateFrom: "2026-03-07", dateTo: "2026-03-07" }],
  ]);
});

test("a measurement that finishes with History open refreshes the selected period", async () => {
  const request = vi.fn().mockResolvedValueOnce({ ...report, samples: [] }).mockResolvedValue(report);
  mockIPC(request);
  const view = (latestMeasurement?: string) => <DiagnosticHistory serial="A" language="it"
    initialRange={{ days: 7 }} latestMeasurement={latestMeasurement} />;
  const { rerender } = render(view());
  await screen.findByText(/Nessuna lettura/);
  rerender(view(before.measured_at));
  await screen.findByRole("table");
  expect(request).toHaveBeenLastCalledWith("diagnostic_history", { serial: "A", days: 7 });
});
