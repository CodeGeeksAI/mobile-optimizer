// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { OptimizationProvider } from "../src/Optimization";
import { Performance } from "../src/Performance";
import { Storage } from "../src/Storage";
import { usePerformance } from "../src/usePerformance";
import type { Language } from "../src/i18n";

const scope = { serial: "FIRST", action: "trim-caches", review: "b".repeat(64) };
const preview = { ...scope, status: "preview", estimate_bytes: null };
const plan = {
  serial: "FIRST", plan_id: "one", measured_at: "2026-03-05T00:00:00Z", coverage: "complete",
  groups: [{ id: "app-caches", title: "App caches", note: "Apps may start slowly.",
    action: "trim-caches", handling: "regenerable", count: null, bytes: null, coverage: "unavailable" }],
};
const changed = vi.fn();

function Workspace({ serial, storage, language }: { serial: string; storage: boolean; language: Language }) {
  const performance = usePerformance(serial);
  return <OptimizationProvider serial={serial} phoneName="Test phone" changed={changed}>
    {storage ? <Storage serial={serial} language={language} /> :
      <Performance state={performance} language={language} />}
  </OptimizationProvider>;
}

afterEach(() => {
  cleanup();
  clearMocks();
  changed.mockClear();
  delete document.documentElement.dataset.theme;
});

test.each([
  ["en", true, "Cleanup", "App caches", "Review app caches", "Clear caches across all apps", "Cancel", "Android refused", "refused"],
  ["it", false, "Pulizia", "Cache delle app", "Esamina cache delle app", "Svuota la cache di tutte le app", "Annulla", "Android ha completato", "complete"],
] as const)("one cache operation across views in %s", async (language, storage, cleanupName, group, open, confirm, cancel, message, status) => {
  document.documentElement.dataset.theme = storage ? "light" : "dark";
  const user = userEvent.setup();
  const calls: unknown[] = [];
  let finish!: () => void;
  mockIPC((command, parameters) => {
    if (command === "storage_report") return null;
    if (command === "cleanup_plan") return plan;
    calls.push([command, parameters]);
    if (command === "review_optimization") return preview;
    if (command === "apply_optimization") return new Promise(resolve => {
      finish = () => resolve({
        ...scope, status, before: { free_bytes: 4096 }, after: { free_bytes: 4096 }, measured_change_bytes: 0,
      });
    });
    throw new Error(command);
  });
  const workspace = (serial: string, storage: boolean) =>
    <Workspace key={serial} {...{ serial, storage, language }} />;
  const view = render(workspace("FIRST", storage));
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  async function enterCleanup() {
    await screen.findByText(/Connect this phone|Collega questo telefono/);
    await click(cleanupName);
    await click(group);
  }
  if (storage) await enterCleanup();
  await click(open);
  await click(cancel);
  await click(open);
  expect(screen.getByText(/Android estimate · Unavailable|Stima di Android · Non disponibile/)).toBeTruthy();
  expect(screen.getByText(/Test phone/)).toBeTruthy();
  const button = await screen.findByRole("button", { name: confirm });
  await user.dblClick(button);
  view.rerender(workspace("FIRST", !storage));
  if (!storage) await enterCleanup();
  expect((screen.getByRole("button", { name: open }) as HTMLButtonElement).disabled).toBe(true);
  await act(async () => finish());
  expect(await screen.findByText(new RegExp(message))).toBeTruthy();
  expect(screen.getByText(/4[.,]0 KB → 4[.,]0 KB.* 0 B/)).toBeTruthy();
  expect(changed).toHaveBeenCalledTimes(1);
  const review = ["review_optimization", { serial: "FIRST", action: "trim-caches" }];
  expect(calls).toEqual([review, review, ["apply_optimization", scope]]);
  await click(open);
  view.rerender(workspace("SECOND", false));
  expect(screen.queryByRole("button", { name: confirm })).toBeNull();
  expect(screen.queryByText(new RegExp(message))).toBeNull();
  await click(open);
  expect(screen.getByRole("alert")).toBeTruthy();
  expect(screen.queryByRole("button", { name: confirm })).toBeNull();
});
