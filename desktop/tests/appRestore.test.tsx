// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { afterEach, expect, test } from "vitest";
import { Activity } from "../src/Activity";
import type { Language } from "../src/i18n";
import { useApps } from "../src/useApps";

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

const serial = "FAKE";
const target = { package: "com.example.clock", record: "b".repeat(64) };
const review = "c".repeat(64);

function Viewer({ language, offline, requested }: { language: Language; offline?: boolean; requested?: boolean }) {
  const apps = useApps(offline ? undefined : serial);
  return <Activity serial={serial} language={language} apps={apps} phoneName="Test phone"
    restoreRecord={requested ? target.record : undefined} />;
}

function simulate(outcome = "preview") {
  const calls: string[] = [];
  let installed = false;
  mockIPC((command, args) => {
    calls.push(command);
    if (command === "phone_activity") return {
      serial, date_from: null, date_to: null,
      summary: { records: 1, complete: 1, partial: 0, failed: 0, unknown: 0,
        selected_bytes: null, measured_change_bytes: null, selected_bytes_records: 0, measured_change_bytes_records: 0 },
      entries: [{ time: "2025-01-03 04:05:06", action: installed ? "restore-access" : "uninstall-profile",
        detail: target.package, status: "complete", outcome: installed ? "restored" : "removed",
        removal: null, recovery: !installed, app_restore: installed ? null : target,
        selected_bytes: null, measured_change_bytes: null }],
    };
    if (command === "app_inventory") return { serial, measured_at: "2026-02-01T10:00:00Z", apps: [] };
    const report = { serial, ...target, user: 0, action: "restore-access", preinstalled: true,
      name: "Clock", version_code: "41", review };
    if (command === "review_app_restore") {
      expect(args).toEqual({ serial, record: target.record });
      return { ...report, outcome, review: outcome === "preview" ? review : null };
    }
    expect(command).toBe("confirm_app_restore");
    expect(args).toEqual({ serial, record: target.record, review });
    installed = true;
    return { ...report, outcome: "restored" };
  });
  return calls;
}

test.each([
  ["en", "light", "Review app access restoration", "Restore app access", "Cancel", "App access verified", "Deleted data stays lost"],
  ["it", "dark", "Esamina ripristino accesso all’app", "Ripristina accesso all’app", "Annulla", "Accesso all’app verificato", "I dati eliminati restano persi"],
] as const)("review and confirm access only in %s", async (language, theme, open, confirm, cancel, done, warning) => {
  document.documentElement.dataset.theme = theme;
  const calls = simulate();
  const user = userEvent.setup();
  render(<Viewer language={language} />);
  const button = await screen.findByRole("button", { name: open });
  button.focus();
  await user.keyboard("{Enter}");
  expect(await screen.findByText(/Test phone.*0/)).toBeTruthy();
  expect(screen.getByText("Clock")).toBeTruthy();
  expect(screen.getAllByText(new RegExp(warning)).length).toBeGreaterThan(0);
  await user.click(screen.getByRole("button", { name: cancel }));
  expect(screen.queryByRole("button", { name: confirm })).toBeNull();
  await user.click(button);
  const approve = await screen.findByRole("button", { name: confirm });
  expect(calls).toEqual(["phone_activity", "review_app_restore", "review_app_restore"]);
  approve.focus();
  await user.keyboard("{Enter}");
  expect(await screen.findByText(new RegExp(done))).toBeTruthy();
  await waitFor(() => expect(screen.queryByRole("button", { name: open })).toBeNull());
  expect(calls.slice(3)).toEqual(["confirm_app_restore", "app_inventory", "phone_activity"]);
});

test("a requested review checks availability and cannot repeat an installation", async () => {
  const calls = simulate("available");
  render(<Viewer language="en" requested />);
  expect(await screen.findByText(/App already available/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Restore app access" })).toBeNull();
  expect(calls).toEqual(["phone_activity", "review_app_restore", "app_inventory"]);
});

test("offline activity never starts app recovery", async () => {
  const calls = simulate();
  render(<Viewer language="en" offline requested />);
  expect(await screen.findByText(target.package)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Review app access/ })).toBeNull();
  expect(calls).toEqual(["phone_activity"]);
});
