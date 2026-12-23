// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { SpacePlanner, SpaceProvider } from "../src/SpacePlan";

const file = { id: "a".repeat(64), path: "/sdcard/Download/one.pdf", size: 400, modified: 123 };
const row = { id: file.id, kind: "file", file, actions: ["trash"], estimated_bytes: file.size };
const phone = { serial: "FAKE123", plan_id: "plan" };
const measurement = { ...phone, target_bytes: 10 * 1024 ** 3, exclude_photos: false, excluded: [],
  coverage: { files: "complete", cleanup: "complete", apps: "complete" }, source: "all", page: 0, pages: 1,
  measured_at: "2026-01-02T03:04:05Z", estimated_bytes: 0, shortfall_bytes: 10 * 1024 ** 3, outcomes: [] };

afterEach(() => {
  cleanup();
  clearMocks();
});

test("one trash approval, no media checkbox for a document, then observed progress only", async () => {
  const calls: string[] = [];
  const changed = vi.fn();
  const user = userEvent.setup();
  mockIPC((command, params) => {
    calls.push(command);
    if (command === "space_plan") {
      const { edit } = params as { edit: { selected: object[] } };
      return edit.selected.length ? { ...measurement, next_action: "trash", candidates: [], selected: [{ ...row, action: "trash" }] }
        : { ...measurement, candidates: [row], selected: [] };
    }
    if (command === "review_space_step") return {
      ...phone, review: "one", requires_media: false, action: "trash", ready: true,
      detail: { ...phone, mode: "trash", status: "preview", bytes: 400, destination: "/local/trash",
        retention_days: "manual", free_bytes: 10000, items: [{ ...file, outcome: "ready" }] },
    };
    expect(command).toBe("apply_space_step");
    expect(params).toMatchObject({ review: "one", allowMedia: false });
    return { ...measurement, selected: [], candidates: [], outcomes: [
      { id: file.id, action: "trash", status: "trashed", target: file.path, removal: "removed" }],
      observed_gap_bytes: 9 * 1024 ** 3, measured_change_bytes: 1024 ** 3,
      phone_free_before: 1024 ** 3, phone_free_after: 2 * 1024 ** 3 };
  });
  render(<SpaceProvider serial={phone.serial} changed={changed}><SpacePlanner language="en" /></SpaceProvider>);
  await user.click(screen.getByText("Measure options"));
  await user.selectOptions(await screen.findByLabelText(file.path), "trash");
  await user.click(await screen.findByText(/Review next step/));
  await screen.findByText(/Move to local trash/);
  expect(screen.queryByText(/I approve removal/)).toBeNull();
  await user.click(screen.getByText("Cancel"));
  expect(calls).not.toContain("apply_space_step");
  await user.click(screen.getByText(/Review next step/));
  await user.click(await screen.findByText(/Move to local trash/));
  await screen.findByText(/Remaining goal.*9\.0 GB/);
  expect(screen.queryByText(/Review next step/)).toBeNull();
  expect(changed).toHaveBeenCalledOnce();
});

test("Italian cache review cannot survive a changed exclusion", async () => {
  const user = userEvent.setup();
  const calls: string[] = [];
  mockIPC((command, params) => {
    calls.push(command);
    if (command === "space_plan") return { ...measurement, ...(params as {edit: object}).edit, ...phone,
      selected: [{ id: "trim-caches", action: "trim-caches", actions: ["trim-caches"], kind: "cache", estimated_bytes: null }],
      next_action: "trim-caches", candidates: [] };
    return { ...phone, review: "one", action: "trim-caches", ready: true,
      detail: { ...phone, action: "trim-caches", status: "preview", estimate_bytes: 500 } };
  });
  render(<SpaceProvider serial={phone.serial}><SpacePlanner language="it" /></SpaceProvider>);
  await user.click(screen.getByText("Misura le opzioni"));
  await user.click(await screen.findByText(/Esamina il prossimo/));
  await screen.findByText("Svuota la cache di tutte le app");
  await user.click(screen.getByLabelText("Conserva le foto"));
  expect(screen.queryByText("Svuota la cache di tutte le app")).toBeNull();
  expect(calls).not.toContain("apply_space_step");
});
