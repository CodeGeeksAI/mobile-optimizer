// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import { PendingTransfers, TransferActions } from "../src/Transfer";
import type { Progress, Transfer } from "../src/transferBridge";
import type { FileSelection } from "../src/useSelection";

afterEach(() => {
  cleanup();
  clearMocks();
});

const serial = "FAKE123";
const folder = "/Volumes/Example/Archive";
const file = { id: "fake", path: "/sdcard/DCIM/IMG_20220704.jpg", size: 7, modified: 100 };
const selected: FileSelection = {
  files: [file], previous: null, excluded: [], serial, count: 1, bytes: 7, scope: null,
};
const preview: Transfer = {
  serial, mode: "copy", destination: folder, plan: "example-plan", status: "preview",
  phone_free_before: null, phone_free_after: null, measured_change_bytes: null,
  count: 1, bytes: 7, estimate: 0, free_bytes: 4096,
  items: [{ ...file, outcome: "ready", target: "2022/07/IMG_20220704.jpg" }],
};

function bridge() {
  let saved: string | null = null;
  const applied: string[] = [];
  mockIPC((command, data) => {
    const payload = data as { serial: string; remember?: string; forget: boolean; selection: FileSelection;
      mode: "copy" | "move"; plan: string; confirm: boolean; events: Channel<Progress> };
    if (command === "choose_folder") return folder;
    expect(payload.serial).toBe(serial);
    if (command === "transfer_destination") {
      if (payload.forget) saved = null;
      if (payload.remember) saved = payload.remember;
      return { serial, destination: saved, free_bytes: saved ? 4096 : null };
    }
    if (command === "transfer_plan") {
      expect(payload.selection.files).toEqual([file]);
      return { ...preview, mode: payload.mode, plan: payload.mode === "copy" ? preview.plan : "move-plan" };
    }
    if (command === "transfer_run") {
      expect(payload.confirm).toBe(true);
      applied.push(payload.plan);
      const item = { ...preview.items[0], outcome: "copied" as const };
      payload.events.onmessage({ serial, plan: payload.plan, done: 1, count: 1, item });
      return { ...preview, plan: payload.plan, mode: payload.mode, status: "complete",
        items: [{ ...item, removal: payload.mode === "move" ? "removed" : "retained" }], measured_change_bytes: 0 };
    }
    throw new Error(command);
  });
  return applied;
}

test("review the exact copy, remember the chosen folder only on request, and confirm once", async () => {
  const applied = bridge();
  const user = userEvent.setup();
  render(<TransferActions selection={selected} language="en" editing={false} />);
  await user.click(screen.getByText("Copy"));
  await user.click(await screen.findByText("Choose folder"));
  expect(await screen.findByText("Only this time")).toBeTruthy();
  await user.click(screen.getByText("Remember for this phone"));
  expect(await screen.findByText("Saved on this computer")).toBeTruthy();
  await user.click(screen.getByText("Review copy"));
  expect(await screen.findByText(file.path)).toBeTruthy();
  expect(screen.getByText(/Copy frees 0 B/)).toBeTruthy();
  expect(screen.getByText("Phone · FAKE123 → " + folder)).toBeTruthy();
  expect(applied).toEqual([]);
  await user.click(screen.getByText("Confirm copy"));
  expect(await screen.findByText("Copied and verified")).toBeTruthy();
  expect(applied).toEqual([preview.plan]);
  expect(screen.queryByText("Confirm copy")).toBeNull();
});

test("Italian copy approval disappears after a selection edit", async () => {
  const applied = bridge();
  const user = userEvent.setup();
  const { rerender } = render(<TransferActions selection={selected} language="it" editing={false} />);
  await user.click(screen.getByText("Copia"));
  await user.click(await screen.findByText("Scegli cartella"));
  await user.click(await screen.findByText("Rivedi copia"));
  expect(await screen.findByText("Conferma copia")).toBeTruthy();
  rerender(<TransferActions selection={{ ...selected, files: [{ ...file, path: "/sdcard/Other.jpg" }] }}
    language="it" editing={false} />);
  expect(screen.queryByText("Conferma copia")).toBeNull();
  expect(applied).toEqual([]);
});

test("switching to move requires a new plan and explicitly warns about identical copies", async () => {
  const applied = bridge();
  const user = userEvent.setup();
  render(<TransferActions selection={selected} language="it" editing={false} />);
  await user.click(screen.getByText("Copia"));
  await user.click(await screen.findByText("Scegli cartella"));
  await user.click(await screen.findByText("Rivedi copia"));
  await screen.findByText("Conferma copia");
  await user.click(screen.getByText("Sposta"));
  expect(screen.queryByText("Conferma copia")).toBeNull();
  expect(screen.queryByText("Conferma spostamento")).toBeNull();
  expect(screen.getByText(/una copia identica era già presente/)).toBeTruthy();
  await user.click(screen.getByText("Rivedi spostamento"));
  expect(applied).toEqual([]);
  await user.click(await screen.findByText("Conferma spostamento"));
  expect(await screen.findByText("Rimosso dal telefono")).toBeTruthy();
  expect(screen.getByText("Variazione misurata · 0 B")).toBeTruthy();
  expect(applied).toEqual(["move-plan"]);
});

test("reopen a paused transfer, reconnect the disk, review before resuming the same job", async () => {
  const user = userEvent.setup();
  let connected = false;
  let completed = false;
  mockIPC((command, data) => {
    const payload = data as { plan: string; serial: string; resume: boolean; confirm: boolean };
    expect(payload.serial).toBe(serial);
    if (command === "transfer_pending") return {
      serial, jobs: completed ? [] : [{ ...preview, available: connected, done: 0 }],
    };
    expect(payload.plan).toBe(preview.plan);
    if (command === "review_resume") return { ...preview, status: "dry_run" };
    if (command === "transfer_run") {
      expect(payload.resume && payload.confirm).toBe(true);
      completed = true;
      return { ...preview, status: "complete", items: [{ ...preview.items[0], outcome: "copied" }] };
    }
    throw new Error(command);
  });
  const first = render(<PendingTransfers serial={serial} language="it" />);
  expect(await screen.findByText(/Ricollega il disco/)).toBeTruthy();
  expect(screen.queryByText("Riprendi")).toBeNull();
  first.unmount();
  connected = true;
  render(<PendingTransfers serial={serial} language="en" />);
  await user.click(await screen.findByText("Resume"));
  expect(await screen.findByText(file.path)).toBeTruthy();
  expect(completed).toBe(false);
  await user.click(screen.getByText("Confirm resume"));
  expect(await screen.findByText("Copied and verified")).toBeTruthy();
  expect(completed).toBe(true);
});
