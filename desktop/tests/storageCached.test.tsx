// @vitest-environment jsdom
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Storage } from "../src/Storage";
import type { StorageReport } from "../src/storageReport";

const gigabyte = 1024 ** 3;
const report: StorageReport = {
  serial: "FAKE123",
  measured_at: "2026-01-02T03:04:05+00:00",
  root: "/sdcard/", top: 20,
  total_bytes: 64 * gigabyte,
  used_bytes: 32 * gigabyte,
  free_bytes: 32 * gigabyte,
  android_categories: {
    status: "cached",
    rows: [
      { name: "Videos", bytes: 48 * gigabyte },
      { name: "Downloads", bytes: 0 },
      { name: "Vendor media", bytes: 4096 },
    ],
  },
  files: { status: "complete", count: 10, bytes: 4 * gigabyte, categories: [], folders: [], largest: [] },
};

const cases = [
  {
    connected: true, language: "en", command: "storage_report",
    title: "Cached Android categories", measured: "Accessible files", used: "Used",
    names: ["Videos", "Downloads", "Vendor media"], sizes: ["48.0 GB", "0 B", "4.0 KB"],
    age: "Android updates these estimates for the entire device about once a day. Some categories may be missing.",
    missing: "Android did not provide readable cached category estimates.",
    usedBytes: "32.0 GB", measuredBytes: "4.0 GB",
  },
  {
    connected: false, language: "it", command: "saved_storage_report",
    title: "Categorie memorizzate da Android", measured: "File accessibili", used: "In uso",
    names: ["Video", "Download", "Vendor media"], sizes: ["48,0 GB", "0 B", "4,0 KB"],
    age: "Android aggiorna queste stime per l’intero dispositivo circa una volta al giorno. Alcune categorie potrebbero mancare.",
    missing: "Android non ha fornito stime leggibili per le categorie.",
    usedBytes: "32,0 GB", measuredBytes: "4,0 GB",
  },
] as const;

afterEach(() => {
  cleanup();
  clearMocks();
});

test.each(cases)("shows only supplied estimates from $command", async ({
  connected, language, command, title, measured, used, names, sizes, age, usedBytes, measuredBytes,
}) => {
  const request = vi.fn(() => report);
  mockIPC(request);

  const { container } = render(<Storage serial={report.serial} language={language} connected={connected} />);
  const region = await screen.findByRole("region", { name: title });
  const cache = within(region);
  expect(cache.getByText(age)).toBeTruthy();
  expect(cache.getAllByRole("term").map(term => term.textContent)).toEqual(names);
  expect(cache.getAllByRole("definition").map(value => value.textContent)).toEqual(sizes);
  expect([...region.querySelectorAll("svg")].map(icon => icon.getAttribute("aria-hidden")))
    .toEqual(["true", "true", "true"]);
  expect(region.querySelector("time")).toBeNull();
  expect(container.querySelector("time")?.dateTime).toBe(report.measured_at);
  expect(screen.getByText(used, { selector: "dt" }).nextElementSibling?.textContent).toBe(usedBytes);
  expect(within(screen.getByRole("region", { name: measured })).getAllByRole("definition")
    .map(value => value.textContent)).toEqual(["10", measuredBytes]);
  expect(request.mock.calls).toEqual([[command, connected
    ? { serial: report.serial, root: report.root, top: report.top } : { serial: report.serial }]]);
});

test.each(cases)("shows missing cache independently of sizes from $command", async ({
  connected, language, command, title, measured, used, missing, usedBytes, measuredBytes,
}) => {
  const unavailable: StorageReport = { ...report, android_categories: { status: "unavailable", rows: [] } };
  const request = vi.fn(() => unavailable);
  mockIPC(request);
  render(<Storage serial={report.serial} language={language} connected={connected} />);

  const cache = within(await screen.findByRole("region", { name: title }));
  expect(cache.getByText(missing)).toBeTruthy();
  expect(cache.queryAllByRole("definition")).toHaveLength(0);
  expect(screen.getByText(used, { selector: "dt" }).nextElementSibling?.textContent).toBe(usedBytes);
  expect(within(screen.getByRole("region", { name: measured })).getAllByRole("definition")
    .map(value => value.textContent)).toEqual(["10", measuredBytes]);
  expect(request.mock.calls).toEqual([[command, connected
    ? { serial: report.serial, root: report.root, top: report.top } : { serial: report.serial }]]);
});

test("shows cached estimates even when Android cannot list files", async () => {
  const unavailable: StorageReport = {
    ...report, files: { ...report.files, status: "unavailable", count: null, bytes: null },
  };
  mockIPC(() => unavailable);
  render(<Storage serial={report.serial} language="en" />);

  const cache = within(await screen.findByRole("region", { name: "Cached Android categories" }));
  expect(cache.getByText("48.0 GB")).toBeTruthy();
  expect(screen.getByText("Android could not list files in this folder.")).toBeTruthy();
});
