// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Diagnostics } from "../src/Diagnostics";
import { usePerformance, type PerformanceReport } from "../src/usePerformance";
import type { Language } from "../src/i18n";

const sample: PerformanceReport = {
  serial: "FIRST", top: 2, measured_at: "2026-01-03T02:03:04Z", cores: 8,
  cpu_percent: 10, sample_seconds: 2, load: [1.2, 0.9, 0.7],
  available_ram_bytes: 2 ** 31, total_ram_bytes: 2 ** 33, temperature_c: null,
  swap_total_bytes: 2048, swap_free_bytes: 0, total_bytes: 10000, free_bytes: 500,
  hot: false, low_storage: true,
  animations: { window_animation_scale: "0.5", transition_animation_scale: "1.0", animator_duration_scale: null },
  by_memory: [
    { name: "com.example.chat", pss_bytes: 293 * 1024 ** 2 },
    { name: "com.example.long.running.background.process", pss_bytes: 281.8 * 1024 ** 2 },
  ],
  by_cpu: [{ name: "com.example.video", core_percent: 145, resident_bytes: 2048 }],
};

function Workspace({ language, serial }: { language: Language; serial: string }) {
  const performance = usePerformance(serial);
  return <Diagnostics serial={serial} language={language} health={{}} performance={performance} />;
}

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

test.each([
  ["en", "light", "Performance", "Measure performance", "Repeat measurement", "Unavailable", "Technical details", "Overall CPU"],
  ["it", "dark", "Prestazioni", "Misura prestazioni", "Ripeti misurazione", "Non disponibile", "Dettagli tecnici", "CPU complessiva"],
] as const)("reads only on request, keeps denominators and missing sources distinct in %s", async (language, theme, title, action, repeat, missing, details, cpu) => {
  document.documentElement.dataset.theme = theme;
  const calls: unknown[] = [];
  mockIPC((command, args) => {
    calls.push([command, args]);
    return calls.length === 1 ? sample : { ...sample, cpu_percent: null, cores: null, by_cpu: null, by_memory: null };
  });
  const user = userEvent.setup();
  render(<Workspace language={language} serial="FIRST" />);
  screen.getByRole("button", { name: title }).focus();
  await user.keyboard("{Enter}");
  const count = screen.getByRole("spinbutton") as HTMLInputElement;
  expect(count.value).toBe("5");
  await user.clear(count);
  await user.type(count, "101");
  expect(screen.getByRole("alert").textContent).toContain(language === "it" ? "da 1 a 100" : "from 1 to 100");
  expect(screen.getByRole("button", { name: action }).hasAttribute("disabled")).toBe(true);
  await user.clear(count);
  await user.type(count, "0");
  await user.click(screen.getByRole("button", { name: action }));
  expect(calls).toEqual([]);
  await user.clear(count);
  await user.type(count, "2{Enter}");
  expect(await screen.findByText("com.example.video")).toBeTruthy();
  const rows = document.querySelectorAll(".performance-ranks li");
  expect(Array.from(rows, row => [row.querySelector("span")?.textContent, row.querySelector("strong")?.textContent])).toEqual([
    ["com.example.chat", language === "it" ? "293,0 MB" : "293.0 MB"],
    ["com.example.long.running.background.process", language === "it" ? "281,8 MB" : "281.8 MB"],
    ["com.example.video", "145%"],
  ]);
  expect(screen.getByRole("progressbar", { name: cpu }).getAttribute("value")).toBe("10");
  expect(screen.getByText(/100%/)).toBeTruthy();
  expect(screen.getByText(/^0 B /)).toBeTruthy();
  expect(screen.getAllByText(missing)).toHaveLength(2);
  await user.click(screen.getByText(new RegExp(details)));
  expect(screen.getByText("0.5×")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: repeat }));
  expect(screen.queryByText("145%")).toBeNull();
  expect(screen.queryByRole("progressbar", { name: cpu })).toBeNull();
  expect(screen.getAllByText(missing)).toHaveLength(5);
  expect(calls).toEqual(Array(2).fill(["performance_report", { serial: "FIRST", top: 2 }]));
});

test("rejects late and mismatched readings across workspaces", async () => {
  let reply!: (result: PerformanceReport) => void;
  mockIPC(() => new Promise<PerformanceReport>(resolve => { reply = resolve; }));
  const user = userEvent.setup();
  const workspace = (serial: string) => <Workspace language="en" key={serial} serial={serial} />;
  const { rerender } = render(workspace("FIRST"));
  const open = () => user.click(screen.getByRole("button", { name: "Performance" }));
  const measure = () => user.click(screen.getByRole("button", { name: "Measure performance" }));
  await open();
  await measure();
  rerender(workspace("SECOND"));
  await open();
  await act(async () => reply({ ...sample, top: 5 }));
  expect(screen.queryByText("com.example.video")).toBeNull();
  await measure();
  await act(async () => reply({ ...sample, top: 5 }));
  expect(screen.getByRole("alert")).toBeTruthy();
  expect(screen.queryByText("com.example.video")).toBeNull();
});
