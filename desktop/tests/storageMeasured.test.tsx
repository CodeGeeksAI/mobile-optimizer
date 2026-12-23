// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StorageMeasured } from "../src/StorageMeasured";
import type { StorageReport } from "../src/storageReport";

const report: StorageReport = {
  serial: "FAKE123",
  measured_at: "2026-01-02T03:04:05+00:00",
  root: "/sdcard/Android/media/example.media/Movies/IndependentFilmArchive", top: 20,
  total_bytes: 241377162035,
  used_bytes: 109306917683,
  free_bytes: 132070244352,
  android_categories: { status: "unavailable", rows: [] },
  files: { status: "complete", count: 10000, bytes: 28024661606, categories: [], folders: [], largest: [] },
};

afterEach(cleanup);

test.each([
  { language: "en", title: "Accessible files", count: "10,000", fourDigits: "7,093", size: "26.1 GB" },
  { language: "it", title: "File accessibili", count: "10.000", fourDigits: "7.093", size: "26,1 GB" },
] as const)("shows the full root and localized measurements in $language", ({
  language, title, count, fourDigits, size,
}) => {
  const { rerender } = render(<StorageMeasured report={report} language={language} />);
  const measured = within(screen.getByRole("region", { name: title }));
  expect(measured.getByText(report.root)).toBeTruthy();
  expect(measured.getAllByRole("definition").map(value => value.textContent)).toEqual([count, size]);
  rerender(<StorageMeasured report={{ ...report, files: { ...report.files, count: 7093 } }} language={language} />);
  expect(measured.getByText(fourDigits)).toBeTruthy();
});

test("shows explicit zero values on a complete empty scan", () => {
  const empty = { ...report, files: { ...report.files, count: 0, bytes: 0 } };
  render(<StorageMeasured report={empty} language="en" />);
  expect(screen.getAllByRole("definition").map(value => value.textContent)).toEqual(["0", "0 B"]);
  expect(screen.getByText("No files found.")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});

test.each([
  { count: 10000, bytes: 28024661606, expected: ["10.000", "26,1 GB"] },
  { count: 0, bytes: 0, expected: ["0", "0 B"] },
])("explains partial coverage even when it found $count files", async ({ count, bytes, expected }) => {
  const partial = { ...report, files: { ...report.files, status: "partial" as const, count, bytes } };
  render(<StorageMeasured report={partial} language="it" />);
  expect(screen.getAllByRole("definition").map(value => value.textContent)).toEqual(expected);
  expect(screen.getByText(/Scansione parziale/)).toBeTruthy();
  const user = userEvent.setup();
  const info = screen.getByRole("button", { name: "Quali file sono inclusi?" });
  expect(screen.queryByRole("tooltip")).toBeNull();
  await user.tab();
  expect(screen.getByRole("tooltip").id).toBe(info.getAttribute("aria-describedby"));
  expect(screen.getByRole("tooltip").textContent).toContain("solo i file accessibili");
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("tooltip")).toBeNull();
  expect(document.activeElement).toBe(info);
  await user.keyboard("{Enter}");
  expect(screen.getByRole("tooltip")).toBeTruthy();
  await user.tab();
  expect(screen.queryByRole("tooltip")).toBeNull();
  expect(screen.queryByText("Nessun file trovato.")).toBeNull();
});

test.each([
  { count: null, bytes: null, expected: ["Unavailable", "Unavailable"] },
  { count: 10000, bytes: null, expected: ["10,000", "Unavailable"] },
  { count: null, bytes: 28024661606, expected: ["Unavailable", "26.1 GB"] },
])("preserves independent values when Android cannot list the folder", ({ count, bytes, expected }) => {
  const missing = { ...report, files: { ...report.files, status: "unavailable" as const, count, bytes } };
  render(<StorageMeasured report={missing} language="en" />);
  expect(screen.getAllByRole("definition").map(value => value.textContent)).toEqual(expected);
  expect(screen.getByText("Android could not list files in this folder.")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByText("No files found.")).toBeNull();
});
