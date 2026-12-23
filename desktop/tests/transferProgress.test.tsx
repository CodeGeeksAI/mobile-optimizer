// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import { TransferActions } from "../src/Transfer";
import { TransferProgress } from "../src/TransferProgress";
import { confirmTransfer, reviewResume, type Progress, type Transfer } from "../src/transferBridge";

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

const serial = "FAKE123", plan = "test-plan", destination = "/Archive";
const file = { id: "fake", path: "/sdcard/Download/Notes.txt", size: 7, modified: 100 };
const selected = { files: [file], previous: null, excluded: [], serial, count: 1, bytes: 7, scope: null };
const preview: Transfer = {
  serial, plan, mode: "copy", destination, status: "preview",
  phone_free_before: null, phone_free_after: null, measured_change_bytes: null,
  count: 1, bytes: 7, estimate: 0, free_bytes: 4096,
  items: [{ ...file, outcome: "ready", target: "Notes.txt" }],
};
const first = { serial, plan, done: 0, count: 1 };

test.each(["light", "dark"])("slow preview, verification and keyboard Stop in %s mode", async theme => {
  document.documentElement.dataset.theme = theme;
  const user = userEvent.setup();
  let planning!: Channel<Progress>, running!: Channel<Progress>;
  let resolvePlan!: (value: Transfer) => void, finish!: (value: Transfer) => void;
  mockIPC((command, data) => {
    const { events } = data as { events: Channel<Progress> };
    if (command === "transfer_destination") return { serial, destination, free_bytes: 4096 };
    if (command === "transfer_plan") {
      planning = events;
      return new Promise<Transfer>(resolve => { resolvePlan = resolve; });
    }
    if (command === "transfer_run") {
      running = events;
      return new Promise<Transfer>(resolve => { finish = resolve; });
    }
    if (command === "transfer_stop") {
      finish({ ...preview, status: "paused", cause: "stopped" });
      return;
    }
    throw new Error(command);
  });
  render(<TransferActions selection={selected} language="en" editing={false} />);
  await user.click(screen.getByText("Copy"));
  await user.click(await screen.findByText("Review copy"));
  expect(screen.getByRole("progressbar", { name: "Checking destination" }).getAttribute("value")).toBe("0");
  act(() => planning.onmessage({ ...first, plan: null, phase: "search" }));
  expect(screen.getByText("Searching for duplicates")).toBeTruthy();
  await act(async () => resolvePlan(preview));
  await user.click(await screen.findByText("Copy 1 file"));
  act(() => {
    running.onmessage({ ...first, phase: "verify" });
    planning.onmessage({ ...first, plan: null, phase: "source" });
    running.onmessage({ ...first, serial: "OTHER", phase: "copy" });
    running.onmessage({ ...first, plan: "other-plan", phase: "copy" });
  });
  expect(screen.getByText("Verifying copy")).toBeTruthy();
  expect(screen.getByText("0/1")).toBeTruthy();
  expect(screen.getByRole("progressbar").getAttribute("value")).toBe("0");
  screen.getByRole("button", { name: "Stop transfer" }).focus();
  await user.keyboard("{Enter}");
  expect(await screen.findByText("Transfer paused")).toBeTruthy();
  act(() => running.onmessage({ ...first, phase: "copy" }));
  expect(screen.queryByRole("progressbar")).toBeNull();
});

test("old channels cannot change a resumed transfer, even on the same plan", async () => {
  const channels: Channel<Progress>[] = [];
  let finish!: (value: Transfer) => void;
  mockIPC((command, data) => {
    channels.push((data as { events: Channel<Progress> }).events);
    if (command === "review_resume") return { ...preview, status: "dry_run" };
    if (channels.length === 1) return { ...preview, status: "paused", cause: "stopped" };
    return new Promise<Transfer>(resolve => { finish = resolve; });
  });
  const notify = vi.fn();
  const stopped = await confirmTransfer(preview, notify);
  const review = await reviewResume(serial, stopped, notify);
  const result = confirmTransfer(review, notify);
  notify.mockClear();
  channels[0].onmessage({ ...first, phase: "copy" });
  channels[1].onmessage({ ...first, phase: "verify" });
  expect(notify).not.toHaveBeenCalled();
  channels[2].onmessage({ ...first, phase: "verify" });
  expect(notify).toHaveBeenLastCalledWith({ phase: "verify", count: 1, done: 0 });
  channels[2].onmessage({ ...first, done: 1, item: { ...preview.items[0], outcome: "archived" } });
  expect(notify).toHaveBeenLastCalledWith({ phase: "verify", count: 1, done: 1 });
  finish({ ...preview, status: "complete" });
  await result;
});

test("unknown work is indeterminate and localizes the current phase", () => {
  const view = render(<TransferProgress language="it" progress={{ phase: "destination" }} />);
  expect(screen.getByRole("progressbar", { name: "Controllo destinazione" }).hasAttribute("value")).toBe(false);
  view.rerender(<TransferProgress language="it" progress={{ phase: "remove", done: 3, count: 4 }} />);
  expect(screen.getByRole("progressbar", { name: "Rimozione originale" }).getAttribute("value")).toBe("3");
  expect(screen.getByText("3/4")).toBeTruthy();
});
