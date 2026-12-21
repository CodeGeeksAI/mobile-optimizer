// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Storage } from "../src/Storage";
import App from "../src/App";
import type { StorageReport } from "../src/storageReport";

const captured: StorageReport = {
  serial: "FAKE123", measured_at: "2026-01-02T03:04:05+00:00", root: "/sdcard/",
  total_bytes: 235730924 * 1024, free_bytes: 129391136 * 1024, used_bytes: 106339788 * 1024,
  android_categories: {
    status: "cached",
    rows: [
      { name: "Videos", bytes: 51563585536 },
      { name: "Downloads", bytes: 0 },
    ],
  },
  files: {
    status: "partial", count: 2, bytes: 3328,
    categories: [
      { name: "Videos", count: 1, bytes: 2048 },
      { name: "Images", count: 1, bytes: 1280 },
    ],
    folders: [
      { path: "/sdcard/Movies", count: 1, bytes: 2048 },
      { path: "/sdcard/DCIM/Camera", count: 1, bytes: 1280 },
    ],
    largest: [
      { path: "/sdcard/Movies/test.mp4", category: "Videos", bytes: 2048, modified: "2023-11-14" },
      { path: "/sdcard/DCIM/Camera/test.jpg", category: "Images", bytes: 1280, modified: "2023-11-14" },
    ],
  },
};

const empty: StorageReport = {
  ...captured, measured_at: "2026-01-02T03:10:05+00:00",
  android_categories: { status: "unavailable", rows: [] },
  files: { status: "complete", count: 0, bytes: 0, categories: [], folders: [], largest: [] },
};

afterEach(() => {
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
});

test("displays captured CLI numbers, order, coverage and cached estimates", async () => {
  mockIPC((command, parameters) => {
    expect(command).toBe("storage_report");
    expect(parameters).toEqual({ serial: "FAKE123" });
    return captured;
  });
  render(<Storage serial="FAKE123" language="en" />);
  expect(await screen.findByText("123.4 GB")).toBeTruthy();
  expect(screen.getByText("101.4 GB")).toBeTruthy();
  expect(screen.getByText("224.8 GB")).toBeTruthy();
  expect(screen.getByText("Measured 2026-01-02 03:04:05 UTC")).toBeTruthy();
  expect(screen.getByText(/Partial scan/)).toBeTruthy();
  expect(screen.getByText(/Android updates these estimates/)).toBeTruthy();
  expect(screen.getByText("48.0 GB")).toBeTruthy();
  expect(screen.getByText("0 B")).toBeTruthy();
  const ranking = within(screen.getByRole("table", { name: "Largest files" }));
  expect(ranking.getAllByRole("row")[1].textContent).toContain("/sdcard/Movies/test.mp4");
  expect(ranking.getAllByRole("row")[2].textContent).toContain("/sdcard/DCIM/Camera/test.jpg");
  expect(ranking.getByText("1.2 KB")).toBeTruthy();
});

test("refresh clears the old measurement and distinguishes failure, empty files and missing cache", async () => {
  let calls = 0;
  let rejectRefresh: (reason: Error) => void = () => { throw new Error("refresh missing"); };
  mockIPC(() => {
    calls += 1;
    if (calls === 1) return captured;
    if (calls === 2) return new Promise((_, reject) => { rejectRefresh = reject; });
    return empty;
  });
  const user = userEvent.setup();
  render(<Storage serial="FAKE123" language="it" />);
  await screen.findByText("123,4 GB");
  await user.click(screen.getByRole("button", { name: "Aggiorna" }));
  expect(screen.getByRole("status").textContent).toContain("Misurazione");
  expect(screen.queryByText("123,4 GB")).toBeNull();
  await act(async () => rejectRefresh(new Error("disconnected")));
  expect(screen.getByRole("alert").textContent).toContain("Controlla la connessione");
  await user.click(screen.getByRole("button", { name: "Aggiorna" }));
  expect(await screen.findByText("Misurato 2026-01-02 03:10:05 UTC")).toBeTruthy();
  expect(screen.getByText("Nessun file trovato.")).toBeTruthy();
  expect(screen.getByText(/non ha fornito stime leggibili/)).toBeTruthy();
  expect(screen.queryByRole("table", { name: "File più grandi" })).toBeNull();
});

test("a delayed scan cannot replace the new phone’s report", async () => {
  let finishFirst: (report: StorageReport) => void = () => { throw new Error("scan missing"); };
  mockIPC((_, parameters) => {
    if (parameters && "serial" in parameters && parameters.serial === "FAKE123") {
      return new Promise<StorageReport>(resolve => { finishFirst = resolve; });
    }
    return { ...empty, serial: "FAKE456", free_bytes: 4096 };
  });
  const { rerender } = render(<Storage key="FAKE123" serial="FAKE123" language="en" />);
  rerender(<Storage key="FAKE456" serial="FAKE456" language="en" />);
  await screen.findByText("4.0 KB");
  await act(async () => finishFirst(captured));
  expect(screen.queryByText("123.4 GB")).toBeNull();
  expect(screen.getByText("4.0 KB")).toBeTruthy();
});

test("reopens a disconnected profile after restart, independently of its external trash", async () => {
  vi.stubGlobal("localStorage", { getItem: () => "en", setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const profiles = ["FAKE123", "FAKE456"].map(serial => ({ serial, name: "Camera", last_seen: captured.measured_at }));
  let attached: string | undefined;
  const calls: string[] = [];
  mockIPC((command, parameters) => {
    calls.push(command);
    const serial = (parameters as { serial?: string }).serial;
    if (command === "connection") {
      const devices = attached ? [{ serial: attached, state: "device" }] : [];
      if (attached && (!serial || serial === attached)) return {
        status: "ready", devices, profiles,
        phone: { serial: attached, model: "Camera", android: "15", battery: 95, free: 500, total: 1000 },
      };
      return { status: "no_device", devices, profiles };
    }
    if (command === "saved_storage_report") return serial === "FAKE123" ? captured : null;
    if (command === "storage_report" && serial === attached) return empty;
    if (command === "list_trash") return { serial, volumes: [{
      id: "external", path: "/Volumes/Example", available: false, days: "30", items: [],
      free_bytes: null, used_bytes: null, recoverable: null,
    }] };
    throw new Error(command);
  });
  const user = userEvent.setup();
  const first = render(<App />);
  await user.selectOptions(await screen.findByLabelText("Choose phone"), "FAKE123");
  await screen.findByText("Measured 2026-01-02 03:04:05 UTC");
  first.unmount();
  render(<App />);
  const chooser = () => screen.findByLabelText("Choose phone");
  await user.selectOptions(await chooser(), "FAKE123");
  expect(await screen.findByText("Phone disconnected · Saved storage report")).toBeTruthy();
  expect(await screen.findByText("123.4 GB")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Refresh" })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Computer trash" }));
  expect(await screen.findByText(/Volume unavailable/)).toBeTruthy();
  await user.selectOptions(await chooser(), "FAKE456");
  expect(await screen.findByText(/save its first measurement/)).toBeTruthy();
  expect(screen.queryByText("123.4 GB")).toBeNull();
  expect(calls).not.toContain("storage_report");
  expect(calls).not.toContain("assistant_request");
  attached = "FAKE123";
  await user.selectOptions(await chooser(), "FAKE123");
  await user.click(await screen.findByRole("button", { name: "View storage" }));
  expect(await screen.findByText("Measured 2026-01-02 03:10:05 UTC")).toBeTruthy();
  expect(screen.queryByText("Phone disconnected · Saved storage report")).toBeNull();
});
