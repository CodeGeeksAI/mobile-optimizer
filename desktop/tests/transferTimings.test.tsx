// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { afterEach, expect, test } from "vitest";
import { Activity } from "../src/Activity";

afterEach(() => {
  cleanup();
  clearMocks();
  document.documentElement.removeAttribute("data-theme");
});

test.each([
  ["en", "light"], ["en", "dark"], ["it", "light"], ["it", "dark"],
] as const)("one expandable transfer summary in %s, %s", async (language, theme) => {
  document.documentElement.dataset.theme = theme;
  const entry = {
    action: "copy", status: "complete", outcome: "copied", time: "2026-03-01 11:15:12",
    selected_bytes: 4096, measured_change_bytes: null, recovery: null, removal: "retained",
  };
  mockIPC(() => ({
    serial: "FIRST", date_from: null, date_to: null,
    summary: { records: 3, complete: 3, partial: 0, failed: 0, unknown: 0, selected_bytes: 12288,
      selected_bytes_records: 3, measured_change_bytes: null, measured_change_bytes_records: 0 },
    entries: [
      { ...entry, detail: "file B", timings: { preview_us: { source: 2_000_000 },
        execution_us: { copy: 4_000_000, verify: 1_000_000 } } },
      { ...entry, detail: "file A", timings: null },
      { ...entry, action: "offload", detail: "historical", timings: { preview_us: {}, execution_us: {} } },
    ],
  }));
  const user = userEvent.setup();
  const { container } = render(<Activity serial="FIRST" language={language} />);
  const it = language === "it";
  const toggle = await screen.findByText(it ? "Tempo attivo totale · 7 s" : "Total active time · 7 s");
  expect(screen.getByText("file B")).toBeTruthy();
  expect(screen.getByText("file A")).toBeTruthy();
  expect(screen.getByText(it ? "Tempi di trasferimento non disponibili" : "Transfer time unavailable")).toBeTruthy();
  expect(container.querySelector("details")?.open).toBe(false);
  toggle.focus();
  expect(document.activeElement).toBe(toggle);
  await user.click(toggle);
  expect(container.querySelector("details")?.open).toBe(true);
  expect(screen.getByText(it ? "Anteprima · 2 s" : "Preview · 2 s")).toBeTruthy();
  expect(screen.getByText(it ? "Trasferimento confermato · 5 s" : "Confirmed transfer · 5 s")).toBeTruthy();
  expect(screen.getByText(it ? "Trasferimento e scrittura a destinazione" : "Transfer including destination write")).toBeTruthy();
  expect(screen.queryByText(/Duplicate search|Ricerca duplicati/)).toBeNull();
  const bars = Array.from(container.querySelectorAll("dd i"), bar => (bar as HTMLElement).style.width);
  expect(bars).toEqual(["50%", "100%", "25%"]);
});
