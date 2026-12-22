// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { OptimizationProvider } from "../src/Optimization";
import { Activity } from "../src/Activity";
import { Performance } from "../src/Performance";
import { usePerformance } from "../src/usePerformance";
import type { Language } from "../src/i18n";

const serial = "PHONE";
const record = "a".repeat(64);
const review = "b".repeat(64);
const previous = { window_animation_scale: "1.5", transition_animation_scale: "null", animator_duration_scale: "0.5" };
const off = { window_animation_scale: "0", transition_animation_scale: "0", animator_duration_scale: "0" };
const changed = vi.fn();
function Workspace({ language, activity, initial }: { language: Language; activity?: boolean; initial?: boolean }) {
  const state = usePerformance(serial);
  return <OptimizationProvider serial={serial} phoneName="Test phone" language={language} changed={changed}>
    {activity ? <Activity serial={serial} language={language} /> :
      <Performance state={state} language={language} initial={initial ? { action: "animations", scale: "0" } : undefined} />}
  </OptimizationProvider>;
}

afterEach(() => {
  cleanup();
  clearMocks();
  changed.mockClear();
});

test.each(["en", "it"] as const)("animation preview, edit and partial outcome in %s", async language => {
  const user = userEvent.setup();
  const calls: unknown[] = [];
  const scope = { serial, action: "animations", scale: "0" };
  const reviewed = { ...scope, review, current: previous, target: off };
  mockIPC((command, parameters) => {
    calls.push([command, parameters]);
    if (command === "review_optimization") return { ...reviewed, status: "preview" };
    if (command !== "apply_optimization") throw new Error(command);
    return { ...reviewed, status: "partial", before: { animations: previous },
      after: { animations: { ...previous, window_animation_scale: "0" } } };
  });
  render(<Workspace language={language} initial={language === "it"} />);
  const button = (name: RegExp) => screen.findByRole("button", { name });
  if (language === "en") {
    expect(screen.getAllByRole("option").map(el => el.getAttribute("value"))).toEqual(["0", "0.5", "1.0"]);
    await user.selectOptions(screen.getByRole("combobox"), "0");
    await user.click(await button(/Review animation duration/));
  }
  expect(await screen.findByText(/Processor speed|velocità del processore/)).toBeTruthy();
  await user.click(screen.getByText(/Details|Dettagli/));
  expect(screen.getByText("1.5× → 0×")).toBeTruthy();
  expect(screen.getByText(/unset|non impostato/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Review app compilation|Esamina compilazione/ })).toBeNull();
  await user.click(await button(/Edit|Modifica/));
  await user.click(await button(/Review animation duration|Esamina durata animazioni/));
  await user.click(await button(/Set animation duration · Off|Imposta durata animazioni · Disattivate/));
  expect(await screen.findByText(/Only some animation|solo alcune impostazioni/)).toBeTruthy();
  expect(changed).toHaveBeenCalledExactlyOnceWith("animations");
  expect(calls).toEqual([["review_optimization", scope], ["review_optimization", scope],
    ["apply_optimization", { ...scope, review }]]);
});

test.each([true, false])("restoration from the Activity record only, current settings match = %s", async matches => {
  const user = userEvent.setup();
  const scope = { serial, action: "restore-animations", record };
  const calls: unknown[] = [];
  let restored = false;
  mockIPC((command, parameters) => {
    if (command === "phone_activity") {
      const row = { action: restored ? "restore-animations" : "animations", status: "complete", outcome: "complete",
        current: restored ? off : previous, observed: restored ? previous : off, selected_bytes: null, measured_change_bytes: null,
        recovery: !restored, animation_restore: restored ? null : record };
      return { serial, date_from: null, date_to: null, entries: [row],
        summary: { records: 1, complete: 1, selected_bytes: null, measured_change_bytes: null } };
    }
    calls.push([command, parameters]);
    if (!matches) throw new Error("changed");
    if (command === "review_optimization") return { ...scope, review, current: off, target: previous, status: "preview" };
    restored = true;
    return { ...scope, review, status: "complete", before: { animations: off }, after: { animations: previous } };
  });
  render(<Workspace language="en" activity />);
  await user.click(await screen.findByRole("button", { name: /Review animation restoration/ }));
  if (!matches) {
    expect((await screen.findByRole("alert")).textContent).toMatch(/Check the phone for changes/);
    expect(screen.queryByRole("button", { name: /Restore previous animations/ })).toBeNull();
    expect(calls).toEqual([["review_optimization", scope]]);
    return;
  }
  expect(await screen.findByText("0× → 1.5×")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Restore previous animations" }));
  expect(await screen.findByText(/settings restored and verified/)).toBeTruthy();
  expect(await screen.findByRole("heading", { name: "Restore animations" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Review animation restoration/ })).toBeNull();
  expect(calls).toEqual([["review_optimization", scope], ["apply_optimization", { ...scope, review }]]);
});

test("equivalent animation durations are already active and cannot be submitted", async () => {
  const request = vi.fn(() => ({ serial, action: "animations", scale: "0", status: "preview",
    review, current: { ...off, window_animation_scale: "0.0" }, target: off }));
  mockIPC(request);
  const user = userEvent.setup();
  render(<Workspace language="it" initial />);
  await screen.findByText(/già attiva/);
  expect(screen.queryByRole("button", { name: /Imposta durata/ })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Indietro" }));
  expect(screen.getByRole("button", { name: "Esamina durata animazioni" })).toBeTruthy();
  expect(request).toHaveBeenCalledTimes(1);
  expect(changed).not.toHaveBeenCalled();
});
