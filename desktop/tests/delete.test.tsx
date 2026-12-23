// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { TransferActions } from "../src/Transfer";
import { DeletionSummary } from "../src/DeleteActions";
import type { FileSelection } from "../src/useSelection";

afterEach(() => {
  cleanup();
  clearMocks();
});

const serial = "FAKE123";
const file = { id: "fake", path: "/sdcard/Pictures/Screenshots/Example.png", size: 7, modified: 100 };
const selected: FileSelection = {
  files: [file], previous: null, excluded: [], serial, count: 1, bytes: 7, scope: null,
};
const trash = "/Volumes/Example/Mobile Optimizer Trash";

function deletion(free: number | null = 1024) {
  const applied: string[] = [];
  mockIPC((command, data) => {
    const payload = data as { serial: string; mode: string; plan: string; confirm: boolean; allowMedia: boolean };
    if (command === "choose_folder") return "/Volumes/Example";
    const preview = { serial, mode: payload.mode, plan: payload.mode + "-example", status: "preview",
      count: 1, bytes: 7, retention_days: payload.mode === "trash" ? "30" : null, destination: payload.mode === "trash" ? trash : null, free_bytes: payload.mode === "trash" ? free : null,
      items: [{ ...file, outcome: "ready" }] };
    if (command === "delete_plan") return preview;
    if (command === "delete_run") {
      expect(payload.serial).toBe(serial);
      expect(payload.confirm && payload.allowMedia).toBe(true);
      applied.push(payload.plan);
      return { ...preview, status: "complete", removed: 1, outstanding: 0,
        items: [{ ...file, outcome: payload.mode === "trash" ? "trashed" : "removed", removal: "removed" }] };
    }
    throw new Error(command);
  });
  return applied;
}

test("a missing original stays visible next to a verified trash copy", () => {
  render(<DeletionSummary language="it" report={{
    serial, mode: "trash", plan: "test", status: "partial", bytes: 7, count: 1, removed: 0, outstanding: 1,
    destination: trash, retention_days: null, free_bytes: 4000, phone_free_before: 1024, phone_free_after: 1024,
    measured_change_bytes: 0, items: [{ ...file, removal: "missing", outcome: "copied" }],
  }} />);
  expect(screen.getByText("Eliminazione incompleta")).toBeTruthy();
  expect(screen.getByText("Assente")).toBeTruthy();
  expect(screen.getByText("Variazione misurata dello spazio libero · 0 B")).toBeTruthy();
});

test("delete defaults to local trash and needs explicit media approval and confirmation", async () => {
  const applied = deletion();
  const user = userEvent.setup();
  render(<TransferActions selection={selected} phoneName="Test phone" language="en" editing={false} />);
  await user.click(screen.getByText("Delete"));
  expect(screen.getByText("Local trash")).toBeTruthy();
  await user.click(screen.getByText("Change trash folder"));
  await user.click(screen.getByText("Review deletion"));
  const primary = await screen.findByRole("button", { name: "Move to local trash · 1 file" });
  const panel = primary.closest(".change-review")!;
  expect(panel.querySelector(".review-route")!.textContent).toContain("Test phone · " + file.path);
  expect(panel.querySelector(".review-route")!.textContent).toContain(trash);
  expect(screen.getByText("Retention · 30 days")).toBeTruthy();
  expect(screen.queryByRole("radio")).toBeNull();
  expect(panel.querySelectorAll(".primary")).toHaveLength(1);
  const details = screen.getByText("Details").closest("details")!;
  expect(details.open).toBe(false);
  await user.tab();
  expect(document.activeElement).toBe(details.querySelector("summary"));
  await user.click(screen.getByText("Details"));
  expect(details.open).toBe(true);
  expect(screen.getByText("FAKE123 · 7 B")).toBeTruthy();
  expect(screen.getByText("Free on computer · 1.0 KB")).toBeTruthy();
  expect(screen.getByText(file.path)).toBeTruthy();
  await user.click(primary);
  expect(applied).toEqual([]);
  await user.click(screen.getByRole("checkbox", { name: /including media/ }));
  expect(applied).toEqual([]);
  await user.click(primary);
  expect(await screen.findByText("Removed · 1 / Outstanding · 0")).toBeTruthy();
  expect(applied).toEqual(["trash-example"]);
});

test.each([0, null])("unavailable trash cannot authorize a different operation (%s)", async free => {
  const applied = deletion(free);
  const user = userEvent.setup();
  render(<TransferActions selection={selected} language="it" editing={false} suggestion={{ operation: "delete" }} />);
  await user.click(await screen.findByText("Rivedi eliminazione"));
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.queryByText(/^Sposta nel cestino locale/)).toBeNull();
  expect(applied).toEqual([]);
});

test("requesting deletion opens trash, switching to permanent deletion clears all approvals", async () => {
  const applied = deletion();
  const user = userEvent.setup();
  render(<TransferActions selection={selected} language="it" editing={false} suggestion={{ operation: "delete" }} />);
  expect((await screen.findByRole<HTMLInputElement>("radio", { name: "Cestino locale" })).checked).toBe(true);
  await user.click(screen.getByText("Rivedi eliminazione"));
  await user.click(await screen.findByRole("checkbox"));
  await user.click(screen.getByText("Modifica"));
  await user.click(screen.getByRole("radio", { name: "Eliminazione definitiva" }));
  expect(screen.queryByRole("checkbox")).toBeNull();
  expect(screen.getByText(/irreversibile/)).toBeTruthy();
  await user.click(screen.getByText("Rivedi eliminazione"));
  expect((await screen.findByRole<HTMLInputElement>("checkbox")).checked).toBe(false);
  await user.click(screen.getByText("Elimina definitivamente · 1 file"));
  expect(applied).toEqual([]);
  await user.click(screen.getByRole("checkbox"));
  await user.click(screen.getByText("Elimina definitivamente · 1 file"));
  expect(await screen.findByText("Rimossi · 1 / Da completare · 0")).toBeTruthy();
  expect(applied).toEqual(["permanent-example"]);
});

test("cancel or edit a permanent deletion without executing", async () => {
  const applied = deletion();
  const user = userEvent.setup();
  const { rerender } = render(<TransferActions selection={selected} language="en" editing={false} />);
  await user.click(screen.getByText("Delete"));
  await user.click(screen.getByRole("radio", { name: "Permanent deletion" }));
  await user.click(screen.getByText("Review deletion"));
  await user.click(await screen.findByRole("checkbox"));
  rerender(<TransferActions selection={{ ...selected }} language="en" editing={false} />);
  expect(screen.queryByText(/^Delete permanently/)).toBeNull();
  await user.click(screen.getByText("Cancel"));
  expect(applied).toEqual([]);
});

test("a changed file stays in Details but is never counted in the deletion action", async () => {
  const changed = { ...file, path: "/sdcard/Download/other.jpg", id: "other" };
  const selection = { ...selected, files: [file, changed], count: 2, bytes: 14 };
  mockIPC(command => {
    expect(command).toBe("delete_plan");
    return { ...selection, plan: "example", mode: "trash", destination: trash, free_bytes: 4096,
      status: "preview", items: [{ ...file, outcome: "ready" }, { ...changed, outcome: "changed" }] };
  });
  const user = userEvent.setup();
  render(<TransferActions selection={selection} language="en" editing={false} />);
  await user.click(screen.getByText("Delete"));
  await user.click(screen.getByText("Review deletion"));
  const confirm = await screen.findByRole("button", { name: "Move to local trash · 1 file" });
  expect(confirm.closest(".change-review")!.querySelector(".review-route")!.textContent).toContain(file.path);
  expect(screen.getByRole("alert").textContent).toContain("Changed");
  await user.click(screen.getByText("Details"));
  expect(screen.getByText(changed.path)).toBeTruthy();
});
