// @vitest-environment jsdom
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";
import { Activity } from "../src/Activity";

afterEach(() => {
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function result(serial: string, from = null, to = null) {
  return {
    serial, date_from: from, date_to: to,
    summary: { records: 1, complete: 0, partial: 1, failed: 0, unknown: 0, selected_bytes: 4096,
      selected_bytes_records: 1, measured_change_bytes: -42, measured_change_bytes_records: 1 },
    entries: [{ time: "2024-06-11 20:30:15", action: "move", status: "partial", outcome: "copied",
      detail: serial + " file", selected_bytes: 4096, measured_change_bytes: -42, removal: "refused", recovery: null }],
  };
}

test("uncertain trash records distinguish a verified copy, recovery and observed space", async () => {
  const report = result("FIRST");
  mockIPC(() => ({ ...report, entries: [{ ...report.entries[0], action: "trash", removal: "uncertain", recovery: true }] }));
  render(<Activity serial="FIRST" language="en" />);
  expect(await screen.findByText("Partial · Copied")).toBeTruthy();
  expect(screen.getByText("Original · Uncertain")).toBeTruthy();
  expect(screen.getByText("Recoverable now · Yes")).toBeTruthy();
  expect(screen.getByText("Selected · 4.0 KB")).toBeTruthy();
  expect(screen.getByText("Measured change in free space · -42 B")).toBeTruthy();
});

test.each([
  ["en", "Activity", "Choose phone", "From date", "Show activity", "Measured change in free space"],
  ["it", "Attività", "Scegli telefono", "Dal giorno", "Mostra attività", "Variazione misurata dello spazio libero"],
])("activity is bound to the selected phone, including offline in %s", async (locale, title, chooser, from, submit, change) => {
  vi.spyOn(navigator, "language", "get").mockReturnValue(locale);
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const profiles = ["FIRST", "SECOND"].map(serial => ({ serial, name: "Camera", last_seen: "2026-03-05T12:00+00:00" }));
  let finish!: (value: ReturnType<typeof result>) => void;
  const late = new Promise(resolve => { finish = resolve; });
  const calls: string[] = [];
  mockIPC((command, args) => {
    const { serial, dateFrom, dateTo } = args as { serial: string; dateFrom: null; dateTo: null };
    if (command === "connection") {
      const devices = [{ serial: "FIRST", state: "device" }];
      return serial === "SECOND" ? { status: "no_device", devices, profiles } : {
        status: "ready", devices, profiles,
        phone: { serial: "FIRST", android: "15", battery: 45, model: "Sample", total: 99999, free: 5000 },
      };
    }
    expect(command).toBe("phone_activity");
    calls.push(serial + "/" + dateFrom);
    if (serial === "FIRST") return late;
    return result(serial, dateFrom, dateTo);
  });
  const user = userEvent.setup();
  render(<App />);
  const open = async () => user.click(await screen.findByRole("button", { name: title }));
  await open();
  await user.selectOptions(screen.getByLabelText(chooser), "SECOND");
  await open();
  expect(await screen.findByText("SECOND file")).toBeTruthy();
  await act(async () => { finish(result("FIRST")); });
  expect(screen.queryByText("FIRST file")).toBeNull();
  expect(screen.getByText(change + " · -42 B")).toBeTruthy();
  await user.type(screen.getByLabelText(from), "2024-06-01");
  await user.click(screen.getByText(submit));
  expect(calls).toEqual(["FIRST/null", "SECOND/null", "SECOND/2024-06-01"]);
  expect(screen.queryByRole("button", { name: /undo|restore|annulla|ripristina/i })).toBeNull();
});
