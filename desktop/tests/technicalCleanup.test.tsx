// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Storage } from "../src/Storage";
import type { CleanupGroup, CleanupPlan } from "../src/cleanupReport";

const thumbnails: CleanupGroup = {
  id: "thumbnail-cache", title: "Thumbnail caches", note: "The gallery rebuilds previews.",
  contains_media: false, handling: "regenerable", action: "delete-files", coverage: "complete",
  bytes: 42, count: 2,
};
const folders: CleanupGroup = {
  ...thumbnails, id: "empty-folders", title: "Empty folders", note: "No space gain.",
  handling: "folders", action: "remove-folders", bytes: 0,
};
const plan: CleanupPlan = {
  serial: "FAKE123", plan_id: "example-plan", measured_at: "2026-01-02T03:04:05+00:00",
  coverage: "complete", groups: [thumbnails, folders],
};

function mocks(group: CleanupGroup, stale = false) {
  const calls: string[] = [];
  const paths = group === thumbnails
    ? ["/sdcard/DCIM/.thumbnails/12.jpg", "/sdcard/DCIM/.thumbnails/13.jpg"]
    : ["/sdcard/Empty", "/sdcard/Old"];
  const preview = {
    serial: stale ? "FAKE456" : plan.serial, plan_id: plan.plan_id, group: group.id,
    count: 2, bytes: group.bytes, paths, review: "a".repeat(64), status: "preview",
  };
  mockIPC((command, parameters) => {
    calls.push(command);
    if (command === "storage_report") return null;
    if (command === "cleanup_plan") return plan;
    if (command === "cleanup_group") return {
      serial: plan.serial, group, items: paths.map(path => ({ path, size: 0, modified: null })),
    };
    const scope = { serial: plan.serial, group: group.id, planId: plan.plan_id };
    if (command === "review_technical_cleanup") {
      expect(parameters).toEqual(scope);
      return preview;
    }
    if (command === "apply_technical_cleanup") {
      expect(parameters).toEqual({ ...scope, review: preview.review });
      return {
        ...preview, status: "partial", removed: 1, remaining: 1, uncertain: 0,
        phone_free_before: 1024, phone_free_after: 1024, measured_change_bytes: 0,
      };
    }
    throw new Error(command);
  });
  return calls;
}

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

test.each(["light", "dark"])("review only the chosen group and show actual counts (%s)", async theme => {
  document.documentElement.dataset.theme = theme;
  const calls = mocks(thumbnails);
  const user = userEvent.setup();
  render(<Storage serial={plan.serial} phoneName="Studio phone" language="en" />);
  await screen.findByText(/Connect this phone/);
  await user.click(screen.getByRole("button", { name: "Cleanup" }));
  await user.click(await screen.findByRole("button", { name: thumbnails.title }));
  await user.click(screen.getByRole("button", { name: "Review removal" }));
  await screen.findByText(/Permanent removal. No recovery copy/);
  expect(screen.getByText(/Studio phone/)).toBeTruthy();
  expect(screen.queryByText(/FAKE123/)).toBeNull();
  expect(calls).not.toContain("apply_technical_cleanup");
  await user.click(screen.getByText("Details"));
  expect(screen.getByText("/sdcard/DCIM/.thumbnails/13.jpg")).toBeTruthy();
  await user.tab();
  expect(document.activeElement).toBe(screen.getByRole("button", { name: "Remove 2 thumbnails" }));
  await user.keyboard("{Enter}");
  const result = await screen.findByRole("alert");
  expect(result.textContent).toContain("Removed · 1 / 2 · Remaining · 1");
  expect(result.textContent).toContain("1.0 KB → 1.0 KB");
  expect(calls.filter(command => command === "apply_technical_cleanup")).toHaveLength(1);
  expect(screen.queryByRole("button", { name: "Review removal" })).toBeNull();
});

test.each([true, false])("discard stale or cancelled folder review (%s)", async stale => {
  const calls = mocks(folders, stale);
  const user = userEvent.setup();
  const view = render(<Storage serial={plan.serial} language="it" />);
  await screen.findByText(/Collega questo telefono/);
  await user.click(screen.getByRole("button", { name: "Pulizia" }));
  await user.click(await screen.findByRole("button", { name: "Cartelle vuote" }));
  await user.click(screen.getByRole("button", { name: "Rivedi rimozione" }));
  if (stale) {
    await screen.findByRole("alert");
    expect(screen.queryByRole("button", { name: /^Rimuovi/ })).toBeNull();
  } else {
    await screen.findByText(/non libera spazio.*senza copia di recupero/);
    await user.click(screen.getByRole("button", { name: "Annulla" }));
    await user.click(screen.getByRole("button", { name: "Cartelle vuote" }));
    await user.click(screen.getByRole("button", { name: "Rivedi rimozione" }));
    await screen.findByRole("button", { name: "Rimuovi 2 cartelle vuote" });
    view.rerender(<Storage serial="FAKE456" language="it" />);
    await screen.findByText(/Collega questo telefono/);
    expect(screen.queryByRole("button", { name: /^Rimuovi/ })).toBeNull();
  }
  expect(calls).not.toContain("apply_technical_cleanup");
});
