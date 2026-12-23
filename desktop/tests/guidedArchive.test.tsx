// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test } from "vitest";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import { Files } from "../src/Files";
import type { ScanEvent } from "../src/useFileScan";
import type { FileSelection } from "../src/useSelection";

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

const serial = "FAKE123";
const destination = "/Example";
const photo = "/sdcard/DCIM/Camera/IMG_20200630.jpg";
const video = "/sdcard/Movies/clip.mp4";
const drawing = "/sdcard/Pictures/sketch.png";
const paths = [photo, video, "/sdcard/DCIM/Camera/20240101.mp4", "/sdcard/Telegram/Chat.jpg", drawing];
const files = paths.map((path, i) => ({
  path, size: i === 1 ? 5 : 3, modified: 1700000000, category: path.endsWith("mp4") ? "Videos" : "Images",
  id: createHash("sha256").update(serial + "\0" + path).digest("hex"),
}));

function setup(language: "it" | "en") {
  let scan!: Channel<ScanEvent>;
  let selected!: FileSelection;
  const applied: string[] = [];
  const script = resolve("../plugins/mobile-optimizer/scripts/mobile_optimizer.py");
  mockIPC((command, data) => {
    const payload = data as { events: Channel<ScanEvent>; request: unknown; selection: FileSelection; edit: unknown; plan: string };
    if (command === "scan_files") { scan = payload.events; return 1; }
    if (command === "transfer_pending") return { serial, jobs: [] };
    if (command === "archive_by_year" || command === "edit_selection") {
      const action = command === "archive_by_year" ? "archive" : "select";
      const output = execFileSync("python3", [script, "--serial", serial, "--json", "files", action],
        { input: JSON.stringify(payload.request ?? payload.edit), encoding: "utf8" });
      return JSON.parse(output).data;
    }
    if (command === "transfer_destination") return { serial, destination, free_bytes: 4096 };
    if (command === "transfer_plan" || command === "transfer_run") {
      const execute = command === "transfer_run";
      if (execute) applied.push(payload.plan);
      else selected = payload.selection;
      return { serial, plan: "example", destination, mode: "copy", layout: "year-month", duplicate_search: true,
        count: selected.count, bytes: selected.bytes, free_bytes: 4096, phone_free_after: null, measured_change_bytes: null,
        status: execute ? "paused" : "preview", cause: execute ? "stopped" : null,
        items: selected.files.map((file, i) => ({ ...file,
          outcome: execute ? i ? "pending" : "archived" : "ready",
          target: i ? "2023/11/clip.mp4" : execute ? "/Example/renamed.jpg" : "2020/06/IMG_20200630.jpg" })) };
    }
    throw new Error(command);
  });
  const result = render(<Files language={language} serial={serial} />);
  const data = { serial, count: files.length, bytes: 17, sources: [], gaps: ["/sdcard/DCIM/Private"],
    gap_reasons: { "/sdcard/DCIM/Private": "permission" } };
  act(() => {
    scan.onmessage({ event: "batch", data: { ...data, status: "scanning", files } });
    scan.onmessage({ event: "final", data: { ...data, status: "partial" } });
  });
  return { ...result, applied, selection: () => selected };
}

test("archive only the reviewed years, invalidate stale paths and keep actual outcomes on pause", async () => {
  document.documentElement.dataset.theme = "dark";
  const user = userEvent.setup();
  const { applied, selection } = setup("en");
  const button = (name: string) => screen.getByRole("button", { name });
  await user.click(button("Archive by year"));
  const roots = screen.getByLabelText(/Source folders/) as HTMLTextAreaElement;
  expect(roots.value).toBe("/sdcard/DCIM/\n/sdcard/Pictures/\n/sdcard/Movies/");
  await user.clear(roots);
  await user.type(roots, "/sdcard/DCIM/\n/sdcard/DCIM/Camera/\n/sdcard/Movies/");
  const before = screen.getByLabelText(/Before year/);
  await user.type(before, "2024");
  button("Show yearly totals").focus();
  await user.keyboard("{Enter}");
  const panel = screen.getByRole("heading", { name: "Archive by year" }).closest("section")!;
  expect(within(panel).getByText(/permission denied/)).toBeTruthy();
  expect(within(panel).getByText("2020").parentElement?.textContent).toContain("1 file3 B");
  expect(within(panel).getByText("2023").parentElement?.textContent).toContain("1 file5 B");
  expect(Array.from(panel.querySelectorAll("meter"), bar => [bar.value, bar.max])).toEqual([[3, 5], [5, 5]]);
  expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
  await user.click(button("Copy"));
  await user.click(button("Review copy"));
  expect(selection().files.map(file => file.path)).toEqual([photo, video]);
  expect(screen.getByText("→ /Example/2020/06/IMG_20200630.jpg")).toBeTruthy();
  await user.clear(before);
  expect(screen.queryByRole("button", { name: "Copy 2 files" })).toBeNull();
  await user.type(before, "2024");
  await user.click(button("Show yearly totals"));
  await user.click(button("Copy"));
  await user.click(button("Review copy"));
  expect(applied).toEqual([]);
  await user.click(button("Copy 2 files"));
  expect(applied).toEqual(["example"]);
  expect(screen.getByText("→ /Example/renamed.jpg")).toBeTruthy();
  expect(screen.getByText("Pending")).toBeTruthy();
  expect((button("Back to Files") as HTMLButtonElement).disabled).toBe(true);
  await user.click(button("Done"));
  expect(button("Archive by year")).toBeTruthy();
});

test("in Italian, require an individual mark for an ambiguous image before moving", async () => {
  document.documentElement.dataset.theme = "light";
  const user = userEvent.setup();
  const { applied, rerender } = setup("it");
  await user.click(screen.getByRole("button", { name: "Archivia per anno" }));
  await user.selectOptions(screen.getByLabelText("Contenuti"), "image");
  await user.click(screen.getByRole("button", { name: "Mostra totali per anno" }));
  const move = () => screen.getByRole<HTMLButtonElement>("button", { name: "Sposta" });
  expect(move().disabled).toBe(true);
  await user.click(screen.getByRole("checkbox", { name: drawing }));
  expect(move().disabled).toBe(false);
  rerender(<Files serial="OTHER" language="it" />);
  expect(screen.queryByRole("button", { name: "Sposta" })).toBeNull();
  expect(applied).toEqual([]);
});
