// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import { Storage } from "../src/Storage";
import type { FileSelection } from "../src/useSelection";

afterEach(() => {
  cleanup();
  clearMocks();
});

async function temporaryFiles(count: number, outcome: "missing" | "complete" | "partial" | "disconnected", pause = false) {
  const serial = "FAKE123";
  const calls: string[] = [];
  let proceed: () => void;
  let channel: Channel<unknown>;
  function send(done: number, plan: string | null) {
    act(() => channel.onmessage({ serial, done, count, plan, phase: plan ? "remove" : "source" }));
  }
  let files = Array.from({ length: count }, (_, n) => ({
    id: String(n), path: "/sdcard/Cache/" + n + ".tmp", size: 4, modified: 123, category: "Other",
  }));
  function group() {
    return { id: "temp-files", title: "Temporary files", action: "delete-files", handling: "review",
      contains_media: false, coverage: "complete", count: files.length, bytes: files.length * 4 };
  }
  mockIPC(async (command, data) => {
    calls.push(command);
    const payload = data as { limit: number; edit: { action: string; files: typeof files };
      selection: FileSelection; mode: string; confirm: boolean; events: Channel<unknown> };
    if (pause && (command === "delete_plan" || command === "delete_run")) {
      channel = payload.events;
      await new Promise<void>(resolve => { proceed = resolve; });
    }
    if (command === "storage_report") return null;
    if (command === "cleanup_plan") {
      if (outcome === "disconnected" && calls.includes("delete_run")) throw new Error("offline");
      return { serial, groups: [group()], plan_id: "plan-" + files.length,
        measured_at: "2026-02-02T03:04:05Z", coverage: "complete" };
    }
    if (command === "cleanup_group") return { serial, group: group(), items: files.slice(0, payload.limit) };
    if (command === "edit_selection") {
      const selected = payload.edit.action === "clear" ? [] : payload.edit.files;
      return { serial, files: selected, count: selected.length, bytes: selected.length * 4, excluded: [] };
    }
    if (command === "transfer_destination") return { serial, destination: null, free_bytes: null };
    if (command === "delete_plan") {
      const items = payload.selection.files.map(file => ({ ...file, outcome: outcome === "missing" ? "missing" : "ready" }));
      if (outcome === "missing") files = files.slice(items.length);
      return { ...payload.selection, plan: "test", mode: payload.mode, status: "preview",
        destination: payload.mode === "trash" ? "/Trash" : null, free_bytes: 4096, items };
    }
    if (command === "delete_run" && payload.confirm) {
      const removed = outcome === "partial" ? 1 : files.length;
      const items = files.map((file, i) => ({ ...file, outcome: i < removed ? "removed" : "refused" }));
      files = files.slice(removed);
      return { serial, mode: payload.mode, plan: "test", status: files.length ? "partial" : "complete",
        count: items.length, removed, outstanding: files.length, items };
    }
    throw new Error(command);
  });
  const user = userEvent.setup();
  render(<Storage serial={serial} language="en" />);
  await screen.findByText(/Connect this phone/);
  const click = async (label: string) => user.click(await screen.findByText(label));
  await click("Cleanup");
  await click("Temporary files");
  await screen.findByText("Select " + Math.min(count, 50) + " loaded files");
  async function review() {
    await click("Delete permanently…");
    expect(screen.queryByText("Review deletion")).toBeNull();
    expect(screen.queryByText(/including media/)).toBeNull();
    expect(calls).not.toContain("delete_run");
  }
  return { calls, user, click, review, send, proceed: async () => act(async () => proceed()) };
}

test("loading 222 paths selects none and 100 missing paths can only be refreshed", async () => {
  const { calls, click, review } = await temporaryFiles(222, "missing");
  await click("Choose individual files");
  await click("Show more");
  await click("Select 100 loaded files");
  await click("Selected files by folder · 1");
  expect(screen.getByText("/sdcard/Cache/")).toBeTruthy();
  await click("Load all 222 files");
  await screen.findByText("Add 122 files");
  expect(document.querySelectorAll(".cleanup-list :checked")).toHaveLength(100);
  await review();
  await screen.findByText("Nothing was deleted");
  expect(screen.getByText(/Not found on the phone · 100 \/ 100/)).toBeTruthy();
  expect(screen.queryByText(/cannot be undone/)).toBeNull();
  expect(screen.queryByText(/Delete permanently/)).toBeNull();
  await click("Refresh list");
  await click("Temporary files");
  await screen.findByText(/50 of 122 files loaded/);
  expect(document.querySelector(".cleanup-list :checked")).toBeNull();
  expect(calls).not.toContain("delete_run");
});

test.each(["partial", "complete", "disconnected"] as const)("clear marks and remeasure after deletion (%s)", async outcome => {
  const { calls, click, review } = await temporaryFiles(2, outcome);
  await click("Choose individual files");
  await click("Select 2 loaded files");
  await click("Clear selection");
  expect(screen.queryByText("Delete")).toBeNull();
  await click("Select 2 loaded files");
  await review();
  await click("Delete permanently · 2 files");
  await screen.findByText("Permanently deleted · " + (outcome === "partial" ? 1 : 2) + " / 2");
  expect(calls.filter(c => c === "delete_run")).toHaveLength(1);
  expect(calls.filter(c => c === "cleanup_plan")).toHaveLength(2);
  if (outcome === "disconnected") {
    await screen.findByText(/Unable to read cleanup results/);
    expect(screen.queryByText("Temporary files")).toBeNull();
  } else if (outcome === "partial") {
    await click("Temporary files");
    await click("Choose individual files");
    const kept = await screen.findByRole<HTMLInputElement>("checkbox", { name: "/sdcard/Cache/1.tmp" });
    expect(kept.checked).toBe(false);
    expect(screen.getByText(/1 of 1 file loaded/)).toBeTruthy();
  } else {
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "Temporary files" }).disabled).toBe(true);
  }
  expect(screen.queryByText("Delete")).toBeNull();
  await click("Done");
  expect(screen.queryByText("/sdcard/Cache/0.tmp")).toBeNull();
  await click("Storage report");
  await waitFor(() => expect(calls.filter(c => c === "storage_report")).toHaveLength(2));
});

test("one choice and one confirmation for all temporary files with real progress in both stages", async () => {
  const { calls, click, review, send, proceed } = await temporaryFiles(222, "complete", true);
  await review();
  await screen.findByText("Checking files…");
  expect(screen.getByText("0/222")).toBeTruthy();
  send(14, null);
  send(99, "another-plan");
  send(12, null);
  expect(screen.getByText("14/222")).toBeTruthy();
  expect(screen.queryByText("Delete permanently · 222 files")).toBeNull();
  await proceed();
  expect(screen.getByText(/This cannot be undone/)).toBeTruthy();
  expect(screen.queryByRole("checkbox")).toBeNull();
  expect(calls).not.toContain("delete_run");
  await click("Delete permanently · 222 files");
  expect(screen.getByText("Deleting files…")).toBeTruthy();
  expect(screen.queryByText("Delete permanently · 222 files")).toBeNull();
  send(123, "test");
  expect(screen.getByText("123/222")).toBeTruthy();
  expect(screen.getByRole<HTMLProgressElement>("progressbar").value).toBe(123);
  await proceed();
  await screen.findByText("Permanently deleted · 222 / 222");
  expect(calls.filter(c => c === "delete_run")).toHaveLength(1);
});

test("cancel a temporary file check and ignore its late result", async () => {
  const { click, calls, review, proceed } = await temporaryFiles(5, "complete", true);
  await review();
  await click("Cancel");
  await proceed();
  expect(screen.queryByText(/cannot be undone/)).toBeNull();
  expect(screen.getByText("Local trash…")).toBeTruthy();
  expect(calls).not.toContain("delete_run");
});

test("trash remains available as a single confirmed, recoverable operation", async () => {
  const { click, calls } = await temporaryFiles(2, "complete");
  await click("Local trash…");
  await screen.findByText(/Each original is removed/);
  expect(screen.getByText("Change trash folder")).toBeTruthy();
  expect(screen.queryByRole("checkbox")).toBeNull();
  expect(calls).not.toContain("delete_run");
  await click("Move to local trash · 2 files");
  await screen.findByText("Moved to local trash · 2 / 2");
});
