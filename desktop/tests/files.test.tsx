// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { delimiter, resolve } from "node:path";
import { afterEach, expect, test } from "vitest";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import { Files } from "../src/Files";
import type { ScanEvent } from "../src/useFileScan";

afterEach(() => {
  cleanup();
  clearMocks();
});

function fakeBridge(onEdit?: (edit: unknown) => unknown, operation?: (command: string, data: unknown) => unknown) {
  const channels: Channel<ScanEvent>[] = [];
  const cancelled: number[] = [];
  mockIPC((command, args) => {
    const payload = args as { events: Channel<ScanEvent>; id: number; serial: string; edit: unknown };
    if (command === "scan_files") {
      expect(payload.serial).toBe("FAKE123");
      return channels.push(payload.events);
    }
    if (command === "cancel_scan") return cancelled.push(payload.id);
    if (command === "edit_selection" && onEdit) return onEdit(payload.edit);
    if (command === "filter_files") return pluginSnapshot("filter", payload);
    if (operation) return operation(command, args);
    throw new Error(command);
  });
  return { channels, cancelled };
}

function pluginStream(mode = "large"): ScanEvent[] {
  const plugin = resolve("../plugins/mobile-optimizer");
  const stream = execFileSync("python3",
    [resolve(plugin, "scripts/mobile_optimizer.py"), "--serial=FAKE123", "--json", "files", "scan", "--stream"],
    {
      encoding: "utf8", maxBuffer: 8 * 1024 ** 2,
      env: {
        ...process.env, FAKE_ADB_STATE: "device", FAKE_SCAN: mode,
        PATH: resolve(plugin, "tests/fixtures/bridge") + delimiter + process.env.PATH,
      },
    });
  return stream.trimEnd().split("\n").map(line => JSON.parse(line));
}

test("browse an early batch and keep focus and gaps through the 20,000 file CLI stream", async () => {
  const { channels } = fakeBridge();
  const user = userEvent.setup();
  const stream = pluginStream();
  const first = stream[0];
  if (first.event !== "batch") throw new Error("progress expected");
  const item = first.data.files[1];
  render(<Files language="en" serial="FAKE123" />);
  act(() => channels[0].onmessage(first));
  expect(screen.getByText("Scanning · partial totals")).toBeTruthy();
  expect(screen.getByText("200 files · 2.0 KB")).toBeTruthy();
  await user.click(screen.getByTitle(item.path));
  await user.click(screen.getByLabelText("Grid"));
  expect(within(screen.getByRole("complementary")).getByText(item.path)).toBeTruthy();
  act(() => stream.slice(1).forEach(message => channels[0].onmessage(message)));
  expect(screen.getByText("20,000 files · 195.3 KB")).toBeTruthy();
  const coverage = screen.getByText("Accessible folders only");
  expect(coverage.closest("details")?.open).toBe(false);
  await user.click(coverage);
  expect(screen.getByText(/You can browse these files/)).toBeTruthy();
  expect(screen.getByText(/Restricted/)).toBeTruthy();
  expect(screen.getByTitle(item.path).getAttribute("data-file-id")).toBe(item.id);
  expect(screen.getByTitle(item.path).getAttribute("aria-current")).toBe("true");
  expect(document.querySelectorAll("[data-file-id]")).toHaveLength(60);
  await user.click(screen.getByLabelText("Next page"));
  expect(screen.getByTitle(first.data.files[60].path)).toBeTruthy();
});

test("cancel, refresh, ignore stale messages and distinguish failure from empty in Italian", async () => {
  const { channels, cancelled } = fakeBridge();
  const user = userEvent.setup();
  render(<Files serial="FAKE123" language="it" />);
  await user.click(screen.getByText("Annulla scansione"));
  expect(cancelled).toEqual([1]);
  expect(screen.getByText(/Scansione annullata/)).toBeTruthy();
  await user.click(screen.getByText("Ripeti scansione"));
  const empty: ScanEvent = {
    event: "final",
    data: { serial: "FAKE123", status: "complete", count: 0, bytes: 0, sources: ["/sdcard/"], gaps: [] },
  };
  act(() => channels[0].onmessage(empty));
  expect(screen.getByText("Scansione · totali parziali")).toBeTruthy();
  act(() => channels[1].onmessage({ event: "failure" }));
  expect(screen.getByText(/Scansione interrotta/)).toBeTruthy();
  expect(screen.queryByText("Nessun file trovato")).toBeNull();
  await user.click(screen.getByText("Ripeti scansione"));
  act(() => channels[2].onmessage(empty));
  expect(screen.getByText("Nessun file trovato")).toBeTruthy();
});

function pluginSelection(edit: unknown) { return pluginSnapshot("select", edit); }

function pluginSnapshot(action: string, input: unknown) {
  const script = resolve("../plugins/mobile-optimizer/scripts/mobile_optimizer.py");
  const output = execFileSync("python3", [script, "--json", "--serial=FAKE123", "files", action], {
    encoding: "utf8", input: JSON.stringify(input),
    // Selection must work with no device, using only the already reviewed scan evidence.
    env: { ...process.env, FAKE_ADB_STATE: "absent" },
  });
  return JSON.parse(output).data;
}

test("preview, mark, deselect and undo without selecting late scan entries", async () => {
  const { channels } = fakeBridge(pluginSelection);
  const user = userEvent.setup();
  const [first] = pluginStream();
  if (first.event !== "batch") throw new Error("progress expected");
  const [a, b, late] = first.data.files;
  render(<Files language="it" serial="FAKE123" />);
  act(() => channels[0].onmessage({ event: "batch", data: { ...first.data, files: [a, b], count: 2, bytes: 20 } }));
  const firstCheck = () => screen.getByRole<HTMLInputElement>("checkbox", { name: "Seleziona IMG_0.jpg" });
  const secondCheck = () => screen.getByRole<HTMLInputElement>("checkbox", { name: "Seleziona IMG_1.jpg" });
  const selectedSummary = within(screen.getByRole("region", { name: "Selezione" }));
  await user.click(screen.getByTitle(b.path));
  expect(secondCheck().checked).toBe(false);
  await user.click(secondCheck());
  expect(firstCheck().checked).toBe(false);
  expect(secondCheck().checked).toBe(true);
  expect(within(selectedSummary.getByRole("status")).getByText("10 B")).toBeTruthy();
  await user.click(screen.getByText("Seleziona corrispondenze"));
  expect(firstCheck().checked).toBe(true);
  expect(selectedSummary.getByText("20 B")).toBeTruthy();
  expect(selectedSummary.getByText(/corrispondenze disponibili \(2\)/)).toBeTruthy();
  await user.click(firstCheck());
  expect(firstCheck().checked).toBe(false);
  act(() => channels[0].onmessage({ event: "batch", data: { ...first.data, files: [late], count: 3, bytes: 30 } }));
  const lateCheck = screen.getByRole<HTMLInputElement>("checkbox", { name: "Seleziona IMG_2.jpg" });
  expect(lateCheck.checked).toBe(false);
  await user.click(screen.getByText("Annulla modifica alla selezione"));
  expect(firstCheck().checked).toBe(true);
  expect(secondCheck().checked).toBe(true);
  expect(lateCheck.checked).toBe(false);
  await user.click(screen.getByLabelText("Griglia"));
  expect(secondCheck().checked).toBe(true);
  expect(screen.getByTitle(b.path).getAttribute("aria-current")).toBe("true");
  await user.click(selectedSummary.getByText("Rivedi i file selezionati"));
  expect(selectedSummary.getAllByRole("listitem").map(item => item.firstChild?.textContent)).toEqual([a.path, b.path]);
  await user.click(screen.getByText("Svuota selezione"));
  expect(screen.getAllByRole<HTMLInputElement>("checkbox").every(check => !check.checked)).toBe(true);
});

// This interaction runs a real CLI scan and repeated filter and selection commands.
test("shared filters preserve exclusions and separate uncertain candidates across narrowing and undo", async () => {
  const { channels } = fakeBridge(pluginSelection);
  const user = userEvent.setup();
  const stream = pluginStream("filters");
  const [first] = stream;
  if (first.event !== "batch") throw new Error("progress expected");
  const [original, removable, business] = first.data.files;
  const screenshot = first.data.files[6];
  const uncertain = first.data.files[7];
  render(<Files language="en" serial="FAKE123" />);
  act(() => stream.forEach(message => channels[0].onmessage(message)));
  const summary = within(screen.getByRole("region", { name: "Selection" }));
  const selection = () => summary.getByRole("status");
  const marked = (file: (typeof first.data.files)[number]) =>
    (screen.getByTitle(file.path).previousElementSibling as HTMLInputElement).checked;
  await user.click(screen.getByText("Filters"));
  await user.selectOptions(screen.getByLabelText("Source"), "whatsapp");
  await user.selectOptions(screen.getByLabelText("Category"), "video");
  await user.click(screen.getByRole("button", { name: "File name" }));
  await user.type(screen.getByLabelText("File name"), "mArE");
  await user.click(screen.getByLabelText("Exact name"));
  await user.click(screen.getByRole("button", { name: "File size" }));
  await user.selectOptions(screen.getByLabelText("Size unit"), "B");
  await user.type(screen.getByLabelText("Min. size"), "100");
  await user.type(screen.getByLabelText("Max. size"), "110");
  await user.click(screen.getByText("Apply filters"));
  expect(await screen.findByText("2 files · 210 B")).toBeTruthy();
  expect(screen.queryByTitle(business.path)).toBeNull();
  await user.click(screen.getByText("Select matching"));
  expect(marked(original)).toBe(true);
  expect(marked(removable)).toBe(true);
  await user.click(screen.getByTitle(removable.path).previousElementSibling as HTMLInputElement);
  expect(marked(removable)).toBe(false);
  await user.click(screen.getByText("Clear filters"));
  expect(marked(original)).toBe(true);
  expect(marked(removable)).toBe(false);
  await user.click(screen.getByText("Filters"));
  await user.selectOptions(screen.getByLabelText("Category"), "screenshot");
  await user.click(screen.getByText("Apply filters"));
  expect(await screen.findByText("1 file · 60 B")).toBeTruthy();
  expect(screen.getByText("Uncertain classification (1)")).toBeTruthy();
  expect(screen.queryByTitle(uncertain.path)).toBeNull();
  expect(within(selection()).getByText("100 B")).toBeTruthy();
  await user.click(screen.getByTitle(screenshot.path).previousElementSibling as HTMLInputElement);
  await user.click(screen.getByText("Keep matching only"));
  expect(within(selection()).getByText("60 B")).toBeTruthy();
  await user.click(screen.getByText("Undo selection edit"));
  expect(within(selection()).getByText("160 B")).toBeTruthy();
  await user.click(screen.getByText("Clear filters"));
  expect(marked(original)).toBe(true);
  expect(marked(removable)).toBe(false);
  expect(marked(uncertain)).toBe(false);
  expect(marked(screenshot)).toBe(true);
  await user.click(screen.getByText("Filters"));
  await user.click(screen.getByRole("button", { name: "File name" }));
  await user.type(screen.getByLabelText("File name"), "no matches");
  await user.click(screen.getByText("Apply filters"));
  await waitFor(() => expect(screen.getByText("No files found")).toBeTruthy());
  expect(within(selection()).getByText("160 B")).toBeTruthy();
}, 12000);

test("Italian date controls use plugin evidence and keep uncertain dates out of bulk selection", async () => {
  const { channels } = fakeBridge(pluginSelection);
  const user = userEvent.setup();
  const stream = pluginStream("dates");
  render(<Files language="it" serial="FAKE123" />);
  act(() => stream.forEach(message => channels[0].onmessage(message)));
  await user.click(screen.getByText("Filtri"));
  await user.click(screen.getByRole("button", { name: "Date" }));
  await user.type(screen.getByLabelText("Dal giorno"), "2024-06-01");
  await user.type(screen.getByLabelText("Al giorno"), "2024-08-31");
  await user.click(screen.getByText("Applica filtri"));
  expect(await screen.findByText("4 file · 40 B")).toBeTruthy();
  expect(screen.getByText("Date o classificazione incerte (2)")).toBeTruthy();
  expect(screen.getByText("Data")).toBeTruthy();
  expect(screen.getByTitle("/sdcard/DCIM/Camera/IMG_20240530.jpg").textContent).toContain("1 giu 2024");
  expect(screen.getByText("2024-06-01 · Metadati dello scatto o della ripresa")).toBeTruthy();
  expect(screen.getByText(/non prova quando è arrivato/)).toBeTruthy();
  await user.click(screen.getByText("Seleziona corrispondenze"));
  expect(within(screen.getByRole("region", { name: "Selezione" })).getByText("40 B")).toBeTruthy();
  await user.click(screen.getByText("Filtri"));
  await user.click(screen.getByRole("button", { name: "Date" }));
  await user.selectOptions(screen.getByLabelText("Criterio data"), "modified");
  await user.click(screen.getByText("Applica filtri"));
  expect(await screen.findByText("Nessun file trovato")).toBeTruthy();
});

test("keyboard navigation keeps long names available across grid pages without marking", async () => {
  const { channels } = fakeBridge();
  const user = userEvent.setup();
  const files = Array.from({ length: 61 }, (_, index) => ({
    id: String(index), path: "/sdcard/" + "Example".repeat(30) + index + ".pdf",
    size: 10, modified: 1700000000, category: "Documents",
  }));
  render(<Files language="it" serial="FAKE123" />);
  act(() => channels[0].onmessage({ event: "batch", data: {
    serial: "FAKE123", status: "scanning", count: files.length, files, bytes: 610, sources: [], gaps: [],
  } }));
  await user.click(screen.getByLabelText("Griglia"));
  await user.click(screen.getByTitle(files[59].path));
  await user.keyboard("{ArrowRight}");
  expect(document.activeElement).toBe(screen.getByTitle(files[60].path));
  expect(within(screen.getByRole("complementary")).getByText(files[60].path)).toBeTruthy();
  await user.keyboard("{Home}");
  expect(document.activeElement).toBe(screen.getByTitle(files[0].path));
  expect(document.querySelector(".file-mark:checked")).toBeNull();
});

test("same names on different pages identify the folder in the checkbox and grid", async () => {
  const { channels } = fakeBridge();
  const user = userEvent.setup();
  const [first] = pluginStream();
  if (first.event !== "batch") throw new Error("progress expected");
  const files = first.data.files.slice(0, 61);
  files[0] = { ...files[0], path: "/sdcard/Download/Trip.jpg" };
  files[60] = { ...files[60], path: "/sdcard/Pictures/trip.jpg" };
  render(<Files language="en" serial="FAKE123" />);
  act(() => channels[0].onmessage({ event: "batch", data: { ...first.data, files, count: 61 } }));
  expect(screen.getByLabelText("Select Trip.jpg · /sdcard/Download")).toBeTruthy();
  expect(within(screen.getByTitle(files[0].path)).getByText("/sdcard/Download")).toBeTruthy();
  await user.click(screen.getByLabelText("Grid"));
  screen.getByTitle(files[0].path).focus();
  await user.keyboard("{End}");
  expect(screen.getByLabelText("Select trip.jpg · /sdcard/Pictures")).toBeTruthy();
  expect(within(screen.getByTitle(files[60].path)).getByText("/sdcard/Pictures")).toBeTruthy();
});

test("deletion in Files replaces the scan and clears the old selection while keeping the result", async () => {
  const [first] = pluginStream();
  if (first.event !== "batch") throw new Error("progress expected");
  const [file] = first.data.files;
  const { channels } = fakeBridge(pluginSelection, (command, data) => {
    const { serial, mode } = data as { serial: string; mode: string };
    if (command === "transfer_destination") return { serial, destination: null, free_bytes: null };
    const plan = { serial, mode, plan: "test", count: 1, bytes: file.size, destination: null };
    if (command === "delete_plan") return { ...plan, status: "preview", items: [{ ...file, outcome: "ready" }] };
    if (command === "delete_run") return { ...plan, status: "complete", removed: 1, outstanding: 0,
      items: [{ ...file, outcome: "removed" }] };
    throw new Error(command);
  });
  const user = userEvent.setup();
  render(<Files language="en" serial="FAKE123" />);
  act(() => channels[0].onmessage(first));
  await user.click(screen.getByRole("checkbox", { name: /IMG_0.jpg/ }));
  await user.click(await screen.findByText("Delete"));
  await user.click(screen.getByText("Permanent deletion"));
  await user.click(screen.getByText("Review deletion"));
  await user.click(await screen.findByRole("checkbox", { name: /including media/ }));
  await user.click(screen.getByText("Delete permanently · 1 file"));
  await screen.findByText("Permanently deleted · 1 / 1");
  expect(channels).toHaveLength(2);
  expect(screen.queryByTitle(file.path)).toBeNull();
  expect(screen.queryByText("Delete")).toBeNull();
  act(() => channels[0].onmessage(first));
  expect(screen.queryByTitle(file.path)).toBeNull();
});
