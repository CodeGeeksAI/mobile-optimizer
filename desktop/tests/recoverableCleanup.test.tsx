// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Cleanup } from "../src/Cleanup";
import type { CleanupGroup, CleanupPlan } from "../src/cleanupReport";
import type { FileSelection } from "../src/useSelection";

const serial = "FAKE123";
const group: CleanupGroup = {
  id: "whatsapp-sent", title: "Sent media", note: "Copies of sent files", action: "delete-files",
  handling: "personal", contains_media: true, coverage: "complete", count: 2, bytes: 8,
};
const plan: CleanupPlan = {
  serial, groups: [group], plan_id: "example-plan", measured_at: "2026-02-02T03:04:05Z", coverage: "complete",
};
const items = ["only", "keep"].map(id => ({
  id, path: "/sdcard/WhatsApp/Media/Images/Sent/" + id + ".jpg", category: "Images", size: 4, modified: 123,
}));
const state = { plan, status: "idle" as const, measure: async () => {}, invalidate: () => {} };

afterEach(() => {
  cleanup();
  clearMocks();
});

function bridge(free: number | null = 1024) {
  const planned: FileSelection[] = [];
  const applied: string[] = [];
  const previews: string[] = [];
  mockIPC((command, data) => {
    const payload = data as {
      edit: { action: string; id: string; selection?: FileSelection };
      mode: string; selection: FileSelection; plan: string; confirm: boolean; allowMedia: boolean;
      request: { file: { id: string } };
    };
    if (command === "cleanup_group") return { serial, group, items };
    if (command === "start_preview") {
      previews.push(payload.request.file.id);
      return 1;
    }
    if (command === "cancel_preview") return;
    if (command === "edit_selection") {
      const { selection, action, id } = payload.edit;
      const previous = selection?.files ?? [];
      const files = action === "mark" ? previous.concat(items.filter(item => item.id === id)) : previous.filter(item => item.id !== id);
      return { serial, count: files.length, files, bytes: files.length * 4, excluded: action === "unmark" ? [id] : [] };
    }
    if (command === "choose_folder") return "/Volumes/Archive";
    if (command === "transfer_destination") return { serial, destination: null, free_bytes: null };
    if (command === "transfer_plan" || command === "delete_plan") {
      const { mode, selection } = payload;
      planned.push(selection);
      return {
        ...selection, mode, plan: mode + "-plan", status: "preview", free_bytes: free,
        destination: mode === "trash" ? "/Volumes/Trash" : "/Volumes/Archive",
        items: selection.files.map(file => ({ ...file, target: "photo.jpg", outcome: "ready" })),
      };
    }
    if (command === "delete_run" && payload.allowMedia && payload.confirm) {
      applied.push(payload.plan);
      return { serial, mode: payload.mode, plan: payload.plan, status: "complete", count: 1, removed: 1, outstanding: 0,
        items: [{ ...items[0], outcome: "trashed" }] };
    }
    throw new Error(command);
  });
  return { planned, applied, previews };
}

test("inspect without selecting and reapprove only the remaining sent photo", async () => {
  const { planned, applied, previews } = bridge();
  const user = userEvent.setup();
  render(<Cleanup state={state} language="en" back={() => {}} />);
  await user.click(screen.getByText("Sent media"));
  const [photo, keep] = await screen.findAllByRole<HTMLInputElement>("checkbox");
  expect(photo.checked || keep.checked).toBe(false);
  await user.click(screen.getAllByText("Inspect")[0]);
  expect(previews).toEqual(["only"]);
  expect(screen.queryByText("Delete")).toBeNull();
  await user.click(photo);
  await user.click(keep);
  await user.click(await screen.findByText("Delete"));
  expect(screen.getByRole<HTMLInputElement>("radio", { name: "Local trash" }).checked).toBe(true);
  await user.click(screen.getByText("Review deletion"));
  await user.click(await screen.findByRole("checkbox", { name: /including media/ }));
  await user.click(keep);
  await screen.findByText("Review deletion");
  await user.click(screen.getByText("Sent media"));
  await user.click(screen.getByText("Sent media"));
  expect(screen.getByRole<HTMLInputElement>("checkbox", { name: items[1].path }).checked).toBe(false);
  await user.click(screen.getByText("Delete"));
  await user.click(await screen.findByText("Review deletion"));
  const confirm = await screen.findByRole<HTMLButtonElement>("button", { name: "Move to local trash · 1 file" });
  expect(confirm.disabled).toBe(true);
  expect(planned[1].files).toEqual([items[0]]);
  expect(planned[1].excluded).toEqual(["keep"]);
  await user.click(screen.getByRole("checkbox", { name: /including media/ }));
  await user.click(confirm);
  await screen.findByText("Moved to local trash · 1 / 1");
  expect(applied).toEqual(["trash-plan"]);
});

test("disconnected trash preserves the unchecked photo and disables approval", async () => {
  const { applied } = bridge(null);
  const user = userEvent.setup();
  render(<Cleanup state={state} language="it" back={() => {}} />);
  await user.click(screen.getByText("File inviati con WhatsApp"));
  const [photo, keep] = await screen.findAllByRole<HTMLInputElement>("checkbox");
  await user.click(photo);
  await user.click(await screen.findByText("Elimina"));
  await user.click(screen.getByText("Rivedi eliminazione"));
  await screen.findByText(/Controlla il telefono e il disco del cestino/);
  expect(keep.checked).toBe(false);
  expect(screen.queryByText(/^Sposta nel cestino locale/)).toBeNull();
  expect(applied).toEqual([]);
});

test("a move to an archive requires explicit media approval for that review", async () => {
  const { planned, applied } = bridge();
  const user = userEvent.setup();
  render(<Cleanup state={state} language="en" back={() => {}} />);
  await user.click(screen.getByText("Sent media"));
  await user.click(await screen.findByRole("checkbox", { name: items[0].path }));
  await user.click(await screen.findByText("Move"));
  await user.click(await screen.findByText("Choose folder"));
  await user.click(screen.getByText("Review move"));
  const move = await screen.findByRole<HTMLButtonElement>("button", { name: "Move 1 file" });
  expect(move.disabled).toBe(true);
  expect(planned[0].files).toEqual([items[0]]);
  await user.click(screen.getByRole("checkbox", { name: /including media/ }));
  expect(move.disabled).toBe(false);
  expect(applied).toEqual([]);
});
