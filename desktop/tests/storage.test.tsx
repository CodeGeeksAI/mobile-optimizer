// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import type { ScanEvent } from "../src/useFileScan";
import { Storage } from "../src/Storage";
import App from "../src/App";
import type { StorageReport } from "../src/storageReport";

const captured: StorageReport = {
  serial: "FAKE123", measured_at: "2026-01-02T03:04:05+00:00", root: "/sdcard/", top: 20,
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
  vi.restoreAllMocks();
});

function capacity(label: string) {
  return screen.getByText(label, { selector: "dt" }).nextElementSibling?.textContent;
}

test("displays captured CLI numbers, order, coverage and cached estimates", async () => {
  mockIPC((command, parameters) => {
    expect(command).toBe("storage_report");
    expect(parameters).toEqual({ serial: "FAKE123", root: "/sdcard/", top: 20 });
    return captured;
  });
  render(<Storage serial="FAKE123" language="en" />);
  const time = await screen.findByText("Measured " + new Date(captured.measured_at).toLocaleString("en"));
  expect(time.closest("time")?.dateTime).toBe(captured.measured_at);
  expect(capacity("Free")).toBe("123.4 GB");
  expect(capacity("Used")).toBe("101.4 GB");
  expect(capacity("Total")).toBe("224.8 GB");
  expect(screen.getAllByRole("heading").map(heading => heading.textContent)).toEqual([
    "Internal storage", "Entire device", "Accessible files", "Files by type", "Heaviest folders", "Cached Android categories", "Largest files",
  ]);
  expect(screen.getByText(/Partial scan/)).toBeTruthy();
  const info = screen.getByRole("button", { name: "Which files are included?" });
  expect(screen.queryByRole("tooltip")).toBeNull();
  const user = userEvent.setup();
  await user.hover(info);
  expect(screen.getByRole("tooltip").textContent).toContain("only the files Android could list");
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("tooltip")).toBeNull();
  await user.unhover(info);
  await user.hover(info);
  expect(screen.getByRole("tooltip")).toBeTruthy();
  await user.unhover(info);
  expect(screen.queryByRole("tooltip")).toBeNull();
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
  const publish = vi.fn();
  render(<Storage serial="FAKE123" language="it" onReport={publish} />);
  await screen.findByText("Misurato " + new Date(captured.measured_at).toLocaleString("it"));
  expect(capacity("Liberi")).toBe("123,4 GB");
  const refresh = screen.getByRole<HTMLButtonElement>("button", { name: "Aggiorna" });
  await user.tab();
  expect(document.activeElement).toBe(refresh);
  await user.keyboard("{Enter}");
  expect(screen.getByRole("status").textContent).toContain("Misurazione");
  expect(screen.queryByText("Liberi")).toBeNull();
  expect(screen.queryByText(/Misurato /)).toBeNull();
  expect(publish.mock.calls).toEqual([[captured], []]);
  expect(refresh.disabled).toBe(true);
  await user.click(refresh);
  expect(calls).toBe(2);
  await act(async () => rejectRefresh(new Error("disconnected")));
  expect(screen.getByRole("alert").textContent).toContain("Controlla la connessione");
  await user.click(screen.getByRole("button", { name: "Aggiorna" }));
  expect(await screen.findByText("Misurato " + new Date(empty.measured_at).toLocaleString("it"))).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(publish.mock.calls.filter(([report]) => report)).toEqual([[captured], [empty]]);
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
  const publish = vi.fn();
  const { rerender } = render(<Storage serial="FAKE123" language="en" onReport={publish} />);
  rerender(<Storage serial="FAKE456" language="en" onReport={publish} />);
  await screen.findByText("Free");
  await act(async () => finishFirst(captured));
  expect(capacity("Free")).toBe("4.0 KB");
  expect(publish.mock.calls).toEqual([[{ ...empty, serial: "FAKE456", free_bytes: 4096 }]]);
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
  await screen.findByText("Measured " + new Date(captured.measured_at).toLocaleString("en"));
  first.unmount();
  render(<App />);
  const chooser = () => screen.findByLabelText("Choose phone");
  await user.selectOptions(await chooser(), "FAKE123");
  expect(await screen.findByText("Phone disconnected · Saved storage report")).toBeTruthy();
  await screen.findByText("Measured " + new Date(captured.measured_at).toLocaleString("en"));
  expect(capacity("Free")).toBe("123.4 GB");
  expect(screen.queryByRole("button", { name: "Refresh" })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Computer trash" }));
  expect(await screen.findByText(/Volume unavailable/)).toBeTruthy();
  await user.selectOptions(await chooser(), "FAKE456");
  expect(await screen.findByText(/save its first measurement/)).toBeTruthy();
  expect(screen.queryByText("Free", { selector: "dt" })).toBeNull();
  expect(calls).not.toContain("storage_report");
  expect(calls).not.toContain("assistant_request");
  attached = "FAKE123";
  await user.selectOptions(await chooser(), "FAKE123");
  await user.click(await screen.findByRole("button", { name: "View storage" }));
  expect(await screen.findByText("Measured " + new Date(empty.measured_at).toLocaleString("en"))).toBeTruthy();
  expect(screen.queryByText("Phone disconnected · Saved storage report")).toBeNull();
});

test("a disconnect ignores the pending scan and distinguishes an unreadable saved report", async () => {
  let finish: (report: StorageReport) => void = () => { throw new Error("scan missing"); };
  const publish = vi.fn();
  mockIPC(command => {
    if (command === "storage_report") return new Promise<StorageReport>(resolve => { finish = resolve; });
    return Promise.reject(new Error("invalid_report"));
  });
  const { rerender } = render(<Storage serial="FAKE123" language="en" onReport={publish} />);
  rerender(<Storage serial="FAKE123" language="en" connected={false} onReport={publish} />);
  await screen.findByRole("alert");
  await act(async () => finish(captured));
  expect(screen.getByRole("alert").textContent).toContain("Could not open the saved report");
  expect(screen.queryByText(/first measurement/)).toBeNull();
  expect(screen.queryByText("Free")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  expect(publish).not.toHaveBeenCalled();
});

test("reconnecting the same phone replaces its saved snapshot with a fresh measurement", async () => {
  let finish: (report: StorageReport) => void = () => { throw new Error("scan missing"); };
  mockIPC(command => command === "saved_storage_report" ? captured :
    new Promise<StorageReport>(resolve => { finish = resolve; }));
  const { rerender } = render(<Storage serial="FAKE123" language="en" connected={false} />);
  await screen.findByText("Measured " + new Date(captured.measured_at).toLocaleString("en"));
  rerender(<Storage serial="FAKE123" language="en" />);
  expect(screen.getByRole("status").textContent).toContain("Measuring");
  expect(screen.queryByText("Free")).toBeNull();
  await act(async () => finish(empty));
  expect(screen.getByText("Measured " + new Date(empty.measured_at).toLocaleString("en"))).toBeTruthy();
  expect(screen.queryByText(/Phone disconnected/)).toBeNull();
});

test("opening, resizing, changing preferences and refreshing preserve the current file selection", async () => {
  const language = vi.spyOn(navigator, "language", "get").mockReturnValue("en");
  const dark = Object.assign(new EventTarget(), { matches: false });
  vi.stubGlobal("matchMedia", () => dark);
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  const serial = captured.serial;
  const file = { id: "one", path: "/sdcard/test.txt", size: 40, modified: 0, category: "Documents" };
  const calls: string[] = [];
  mockIPC((command, parameters) => {
    if (command === "connection") return {
      status: "ready", devices: [{ serial, state: "device" }],
      phone: { serial, model: "Camera", android: "15", battery: 95, free: 500, total: 1000 },
    };
    calls.push(command);
    if (command === "scan_files") {
      const { events } = parameters as { events: Channel<ScanEvent> };
      const data = { serial, count: 1, bytes: 40, sources: ["/sdcard/"], gaps: [] };
      events.onmessage({ event: "batch", data: { ...data, status: "scanning", files: [file] } });
      events.onmessage({ event: "final", data: { ...data, status: "complete" } });
      return 1;
    }
    if (command === "edit_selection") return {
      serial, count: 1, bytes: 40, files: [file], scope: null, excluded: [], previous: null,
    };
    if (command === "storage_report") return calls.length === 1 ? captured : empty;
    throw new Error(command);
  });
  const user = userEvent.setup();
  render(<App />);
  await screen.findByText("View storage");
  await user.click(screen.getByRole("button", { name: "Files" }));
  const mark = await screen.findByRole<HTMLInputElement>("checkbox", { name: "Select test.txt" });
  await user.click(mark);
  expect(mark.checked).toBe(true);
  calls.length = 0;
  await user.click(screen.getByRole("button", { name: "Storage" }));
  await screen.findByText("Measured " + new Date(captured.measured_at).toLocaleString("en"));
  act(() => {
    vi.stubGlobal("innerWidth", 900);
    window.dispatchEvent(new Event("resize"));
    dark.matches = true;
    dark.dispatchEvent(new Event("change"));
    language.mockReturnValue("it");
    window.dispatchEvent(new Event("languagechange"));
  });
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(screen.getByText("Misurato " + new Date(captured.measured_at).toLocaleString("it"))).toBeTruthy();
  expect(capacity("Liberi")).toBe("123,4 GB");
  expect(calls).toEqual(["storage_report"]);
  await user.click(screen.getByRole("button", { name: "Aggiorna" }));
  await screen.findByText("Misurato " + new Date(empty.measured_at).toLocaleString("it"));
  await user.click(screen.getByRole("button", { name: "File" }));
  expect(screen.getByRole<HTMLInputElement>("checkbox", { name: "Seleziona test.txt" }).checked).toBe(true);
  expect(calls).toEqual(["storage_report", "storage_report"]);
});

test("validates the draft without relabeling the measured files or sending a scan", async () => {
  const request = vi.fn().mockResolvedValueOnce(captured).mockResolvedValueOnce({
    ...empty, root: "/sdcard/Trip photos/", top: 0,
  });
  mockIPC(request);
  const user = userEvent.setup();
  render(<Storage serial={captured.serial} language="en" />);
  await screen.findByText(/Ranking limit 20/);
  await user.selectOptions(screen.getByLabelText("Files to measure"), "custom");
  const root = screen.getByRole<HTMLInputElement>("textbox", { name: "Folder path" });
  const top = screen.getByRole<HTMLInputElement>("spinbutton", { name: "Largest files to show" });
  const refresh = screen.getByRole<HTMLButtonElement>("button", { name: "Refresh" });
  expect([root.value, top.value]).toEqual(["/sdcard/", "20"]);
  await user.type(root, "../other");
  expect(screen.getByRole("alert").textContent).toContain("/storage/");
  expect(refresh.disabled).toBe(true);
  await user.clear(root);
  await user.type(root, "/sdcard/Trip photos");
  await user.clear(top);
  await user.type(top, "-1");
  expect(screen.getByRole("alert").textContent).toContain("whole number");
  expect(refresh.disabled).toBe(true);
  await user.clear(top);
  await user.type(top, "0");
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("/sdcard/")).toBeTruthy();
  expect(screen.getByText(/Ranking limit 20/)).toBeTruthy();
  expect(request).toHaveBeenCalledTimes(1);
  await user.keyboard("{Enter}");
  await screen.findByText("No files found.");
  expect(request).toHaveBeenLastCalledWith("storage_report", {
    serial: captured.serial, root: "/sdcard/Trip photos", top: 0,
  });
  expect(screen.getByText("/sdcard/Trip photos/")).toBeTruthy();
  expect(screen.getByText(/Ranking limit 0/)).toBeTruthy();
  expect(screen.queryByText("/sdcard/")).toBeNull();
});

test("a late scoped refresh cannot change a different saved folder on disconnect", async () => {
  const saved = { ...captured, root: "/sdcard/Movies/", top: 7 };
  let finish!: (report: StorageReport) => void;
  const delayed = new Promise<StorageReport>(resolve => { finish = resolve; });
  const request = vi.fn().mockResolvedValueOnce(captured).mockReturnValueOnce(delayed).mockResolvedValueOnce(saved);
  mockIPC(request);
  const user = userEvent.setup();
  const publish = vi.fn();
  const { rerender } = render(<Storage serial={captured.serial} language="it" onReport={publish} />);
  await screen.findByText(/Limite classifica 20/);
  await user.selectOptions(screen.getByLabelText("File da misurare"), "/sdcard/Android/media/");
  expect(request).toHaveBeenLastCalledWith("storage_report", {
    serial: captured.serial, root: "/sdcard/Android/media/", top: 20,
  });
  expect(screen.queryByText("/sdcard/")).toBeNull();
  expect(screen.getByRole("status").textContent).toContain("Misurazione");
  rerender(<Storage serial={captured.serial} language="it" connected={false} onReport={publish} />);
  await screen.findByText(/Limite classifica 7/);
  await act(async () => finish({ ...empty, root: "/sdcard/Android/media/" }));
  expect(screen.getByText("/sdcard/Movies/")).toBeTruthy();
  expect(screen.getByText(/Scansione parziale/)).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("spinbutton")).toBeNull();
  expect(request).toHaveBeenLastCalledWith("saved_storage_report", { serial: captured.serial });
  expect(publish.mock.calls).toEqual([[captured], [], [saved]]);
});

test("selecting a folder updates its totals and separates whole-device charts", async () => {
  const request = vi.fn().mockResolvedValueOnce(captured).mockResolvedValueOnce({
    ...empty, root: "/sdcard/Android/media/",
  }).mockResolvedValueOnce(captured);
  mockIPC(request);
  const user = userEvent.setup();
  render(<Storage serial={captured.serial} language="en" />);
  await screen.findByText("/sdcard/");
  const selector = screen.getByLabelText("Files to measure");
  expect(screen.queryByRole("textbox")).toBeNull();
  await user.selectOptions(selector, "/sdcard/Android/media/");
  await screen.findByText("/sdcard/Android/media/");
  expect(screen.getByText("No files found.")).toBeTruthy();
  expect(screen.queryByText("Heaviest folders")).toBeNull();
  const device = screen.getByText("Entire device", { selector: "summary" });
  expect(screen.getByText("Free").closest("details")?.open).toBe(false);
  await user.click(device);
  expect(screen.getByText("Free").closest("details")?.open).toBe(true);
  await user.selectOptions(selector, "/sdcard/");
  await screen.findByText("/sdcard/");
  expect(screen.getByText("Heaviest folders")).toBeTruthy();
  expect(request).toHaveBeenCalledTimes(3);
});
