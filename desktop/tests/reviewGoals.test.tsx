// @vitest-environment jsdom
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";
import { OperatorSession } from "../src/OperatorSession";
import type { MaintenanceProposal } from "../src/Maintenance";

const serial = "SIM-A";
const target = { package: "org.example.clock", record: "a".repeat(64) };
const goal = { action: "space", target_bytes: 10 * 1024 ** 3, exclude_photos: true } as const;

afterEach(() => {
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
});

async function setup(responses: MaintenanceProposal[], language = "en", wait?: Promise<void>) {
  vi.stubGlobal("localStorage", { getItem: (key: string) => key === "locale" ? language : null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: language === "it", addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const calls: string[] = [];
  const plans: unknown[] = [];
  const requests: unknown[] = [];
  mockIPC(async (command, args) => {
    calls.push(command);
    if (command === "operator_session") return (args as { action: string }).action === "startup" ? "personal" : "customer";
    if (command === "connection") return { status: "ready", devices: [],
      phone: { serial, model: serial, android: "15", battery: 95, free: null, total: null } };
    if (command === "codex_status") return { status: "connected" };
    if (command === "conversation") return { history: false, conversations: [], id: null, turns: [] };
    if (command === "ask_history") {
      const { question } = args as { question: string };
      if (question === "yes") return { status: "redirect", answer: "Confirm only in review." };
      if (question === "Why is my phone slow?") return { status: "unhandled", investigating: true };
      await wait;
      return { status: "maintenance", proposal: responses.shift() };
    }
    if (command === "assistant_request") {
      requests.push((args as { request: unknown }).request);
      return { status: "investigated", answer: "One sample cannot establish a cause.", budget: { calls: 0 },
        investigation: { kind: "slowness", checks: { storage: { status: "unavailable" } } } };
    }
    if (command === "space_plan") {
      const { edit } = args as { edit: { target_bytes: number } };
      plans.push(edit);
      return { ...edit, serial, plan_id: "plan", measured_at: "2026-01-03T02:03:04Z",
        estimated_bytes: 0, shortfall_bytes: edit.target_bytes, candidates: [], pages: 1,
        coverage: { files: "partial", cleanup: "complete", apps: "unavailable" } };
    }
    if (command === "analyze_phone") {
      const { events } = args as { events: Channel<unknown> };
      for (const event of ["health", "storage", "cleanup", "apps", "performance"]) events.onmessage({ event, data: null });
      events.onmessage({ event: "final", data: { serial, space: "plan", findings: [
        { kind: "heat", priority: "attention", check: "health", value: 44 },
      ] } });
      return 1;
    }
    if (command === "review_optimization") return { ...args, review: "preview", status: "preview", estimate_bytes: 42 };
    if (command === "phone_activity") return {
      serial, date_from: null, date_to: null,
      summary: { records: 1, complete: 1, partial: 0, failed: 0, unknown: 0,
        selected_bytes: null, measured_change_bytes: null, selected_bytes_records: 0, measured_change_bytes_records: 0 },
      entries: [{ time: "2025-01-03 04:05:06", action: "uninstall-profile",
        detail: target.package, status: "complete", outcome: "removed", removal: null,
        recovery: true, app_restore: target, selected_bytes: null, measured_change_bytes: null }],
    };
    if (command === "review_app_restore" || command === "review_app_reset") return {
      serial, ...target, user: 0, preinstalled: true, version_code: "41", outcome: "preview", review: "preview",
      action: command === "review_app_reset" ? "clear-data" : "restore-access",
    };
    return null;
  });
  const user = userEvent.setup();
  render(<OperatorSession><App /></OperatorSession>);
  await screen.findByText(language === "it" ? "Analizza il telefono" : "Analyze phone");
  async function ask(question: string) {
    const input = screen.getByRole("textbox", { name: /Show files|Mostra file/ });
    await user.clear(input);
    await user.type(input, question + "{Enter}");
  }
  return { ask, calls, requests, plans, user };
}

test("Italian dark mode with no capacity opens the editable plan, without a model", async () => {
  const { ask, user, plans, calls } = await setup([goal], "it");
  await ask("Liberami 10 GB senza toccare le foto");
  const input = await screen.findByLabelText("Obiettivo di spazio (GB)") as HTMLInputElement;
  expect(input.value).toBe("10");
  expect((screen.getByLabelText("Conserva le foto") as HTMLInputElement).checked).toBe(true);
  await screen.findByText(/File · Parziale/);
  await user.clear(input);
  await user.type(input, "8");
  expect(plans).toMatchObject([
    { target_bytes: goal.target_bytes, exclude_photos: true, selected: [] },
    { target_bytes: 8 * 1024 ** 3, exclude_photos: true, selected: [], plan_id: "plan" },
  ]);
  expect(calls).not.toContain("assistant_request");
  expect(calls).not.toContain("apply_space_step");
});

test("priorities and the editable plan reuse the current analysis", async () => {
  const { ask, calls, plans } = await setup([{ action: "analysis" }, goal, { action: "priorities" }]);
  await ask("Analyze my phone");
  await screen.findByText(/44 °C/);
  await ask("Free 10 GB without touching photos");
  await screen.findByText(/Files · Partial/);
  expect(plans).toMatchObject([{ plan_id: "plan" }]);
  await ask("What should I do first?");
  await screen.findByText(/44 °C/);
  expect(calls.filter(command => command === "analyze_phone")).toHaveLength(1);
});

test("no capacity does not block the bounded offline slowness investigation", async () => {
  const { ask, requests } = await setup([]);
  await ask("Why is my phone slow?");
  await screen.findByText("One sample cannot establish a cause.");
  expect(requests).toMatchObject([{ action: "propose", online: false, report: { serial } }]);
});

test("reset, eligible recovery and optimizations open manual reviews, never approvals", async () => {
  const { ask, calls } = await setup([
    { action: "clear-data", package: target.package }, { action: "restore-access", record: target.record },
    { action: "trim-caches" }, { action: "compile" },
  ]);
  await ask("Clear data for org.example.clock");
  await screen.findByRole("button", { name: "Reset app and delete all local data" });
  await ask("yes");
  await screen.findByText("Confirm only in review.");
  await ask("Restore access to org.example.clock");
  await screen.findByRole("button", { name: "Restore app access" });
  await ask("Clear app caches");
  await screen.findByRole("button", { name: "Clear caches across all apps" });
  await ask("Recompile apps");
  await screen.findByRole("button", { name: "Recompile apps" });
  expect(calls.filter(command => command.startsWith("review_"))).toEqual([
    "review_app_reset", "review_app_restore", "review_optimization", "review_optimization",
  ]);
  expect(calls.some(command => /^(apply_|confirm_|assistant_request)/.test(command))).toBe(false);
});

test.each(["edit", "customer"])("late plan cannot replace a manual %s", async change => {
  let release!: () => void;
  const wait = new Promise<void>(resolve => { release = resolve; });
  const { ask, calls, user } = await setup([goal], "en", wait);
  await ask("Free 10 GB without touching photos");
  if (change === "customer") {
    await user.click(screen.getByText("Settings"));
    await user.click(await screen.findByText("Start customer session"));
    await screen.findByText("End session");
  } else {
    await user.click(screen.getByRole("button", { name: "Plan to free space" }));
    const amount = screen.getByLabelText("Space target (GB)");
    await user.clear(amount);
    await user.type(amount, "4");
  }
  await act(async () => release());
  expect(calls).toContain("ask_history");
  expect(calls).not.toContain("space_plan");
  if (change === "edit") expect((screen.getByLabelText("Space target (GB)") as HTMLInputElement).value).toBe("4");
  else expect(screen.queryByLabelText("Space target (GB)")).toBeNull();
});
