// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { OptimizationProvider } from "../src/Optimization";
import { Performance } from "../src/Performance";
import { usePerformance } from "../src/usePerformance";
import type { Language } from "../src/i18n";

const changed = vi.fn();
function Workspace({ language, visible }: { language: Language; visible: boolean }) {
  const state = usePerformance("FIRST");
  return <OptimizationProvider serial="FIRST" phoneName="Test phone" language={language} changed={changed}>
    {visible && <Performance state={state} language={language} />}
  </OptimizationProvider>;
}

afterEach(() => {
  cleanup();
  clearMocks();
  changed.mockClear();
});

test.each([
  ["en", "compile", "Review app compilation", "Recompile apps", "Cancel",
    /many minutes and warm/, "partial", /compilation failures/],
  ["it", "kill-background", "Esamina app in background", "Chiudi le app in cache in background", "Annulla",
    /memoria eventualmente liberata è temporanea/, "complete", /completato la richiesta/],
] as const)("one reviewed %s operation with automatic comparisons", async (language, action, open, confirm, cancel, cost, status, message) => {
  const user = userEvent.setup();
  const scope = { serial: "FIRST", action, review: "a".repeat(64) };
  const calls: unknown[] = [];
  let finish!: () => void;
  mockIPC((command, parameters) => {
    calls.push([command, parameters]);
    if (command === "review_optimization") return { ...scope, status: "preview" };
    if (command !== "apply_optimization") throw new Error(command);
    const before = {
      measured_at: "2026-03-05T00:00:00Z", available_ram_bytes: 4096,
      free_bytes: 1024, cpu_percent: 8, cores: 4, temperature_c: 30,
    };
    return new Promise(resolve => {
      finish = () => resolve({
        ...scope, status, before,
        after: { ...before, measured_at: "2026-03-05T00:01:00Z", available_ram_bytes: 2048, temperature_c: null },
      });
    });
  });
  const workspace = (visible: boolean) => <Workspace language={language} visible={visible} />;
  const view = render(workspace(true));
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  await click(open);
  expect(await screen.findByText(cost)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Review app caches|Esamina cache delle app/ })).toBeNull();
  await click(cancel);
  expect(calls).toHaveLength(1);
  await click(open);
  await user.dblClick(await screen.findByRole("button", { name: confirm }));
  if (action === "compile") {
    view.rerender(workspace(false));
    expect(screen.getByRole("progressbar", { name: confirm }).hasAttribute("value")).toBe(false);
    view.rerender(workspace(true));
  }
  expect((screen.getByRole("button", { name: open }) as HTMLButtonElement).disabled).toBe(true);
  await act(async () => finish());
  expect(await screen.findByText(message)).toBeTruthy();
  expect(screen.queryByRole("progressbar")).toBeNull();
  const toggle = screen.getByText(/Compare readings|Confronta misurazioni/);
  expect(toggle.closest("details")?.open).toBe(false);
  await user.click(toggle);
  expect(screen.getByRole("table")).toBeTruthy();
  expect(screen.getByText(/4[.,]0 KB/)).toBeTruthy();
  expect(screen.getByText(/2[.,]0 KB/)).toBeTruthy();
  expect(screen.getByText(/Unavailable|Non disponibile/)).toBeTruthy();
  expect(screen.getAllByText(/8%/)).toHaveLength(2);
  expect(changed).toHaveBeenCalledExactlyOnceWith(action);
  const review = ["review_optimization", { serial: "FIRST", action }];
  expect(calls).toEqual([review, review, ["apply_optimization", scope]]);
});

test("a lost compile reply remains unconfirmed and is never retried", async () => {
  const user = userEvent.setup();
  let attempts = 0;
  mockIPC(command => {
    if (command === "review_optimization") return { serial: "FIRST", action: "compile", review: "a".repeat(64), status: "preview" };
    attempts++;
    throw new Error("timeout");
  });
  render(<Workspace language="en" visible />);
  await user.click(screen.getByRole("button", { name: "Review app compilation" }));
  await user.click(await screen.findByRole("button", { name: /Recompile apps/ }));
  expect((await screen.findByRole("alert")).textContent).toMatch(/unconfirmed/);
  expect(attempts).toBe(1);
});

test("only the latest outcome is visible and a new preview stands alone", async () => {
  const user = userEvent.setup();
  mockIPC((command, parameters) => {
    const scope = { ...parameters, review: "a".repeat(64) };
    if (command === "review_optimization") return { ...scope, status: "preview" };
    return { ...scope, status: "complete", before: {}, after: {} };
  });
  render(<Workspace language="en" visible />);
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  await click("Review app compilation");
  await click("Recompile apps");
  expect(await screen.findByText(/may have skipped some apps/)).toBeTruthy();
  await click("Review background apps");
  await screen.findByRole("button", { name: "Cancel" });
  expect(screen.queryByText(/may have skipped some apps/)).toBeNull();
  await click("Close cached background apps");
  expect(await screen.findByText(/completed the background app request/)).toBeTruthy();
  expect(screen.queryByText(/may have skipped some apps/)).toBeNull();
});
