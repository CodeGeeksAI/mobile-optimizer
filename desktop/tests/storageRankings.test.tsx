// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { LargestFiles, StorageRankings } from "../src/StorageRankings";
import type { StorageReport } from "../src/storageReport";

const gb = 1024 ** 3;
const longFolder = "/sdcard/Movies/2026/" + "a-long-unbroken-folder-name".repeat(4);
const longFile = longFolder + "/recording.bin";
const report: StorageReport = {
  serial: "FAKE", measured_at: "2026-01-02T03:04:05+00:00", root: "/sdcard/", top: 20,
  total_bytes: 64 * gb, used_bytes: 36 * gb, free_bytes: 28 * gb,
  android_categories: { status: "unavailable", rows: [] },
  files: {
    status: "partial", count: 10000, bytes: 26 * gb,
    categories: [
      { name: "Images", count: 7093, bytes: 6 * gb },
      { name: "Videos", count: 2905, bytes: 20 * gb },
      { name: "Custom media", count: 1, bytes: 1 },
      { name: "Other", count: 1, bytes: 0 },
    ],
    folders: [
      { path: longFolder, count: 2415, bytes: 6 * gb },
      { path: "/sdcard/Download", count: 2540, bytes: 12 * gb },
      { path: "/sdcard/Pictures", count: 3, bytes: 1024 ** 2 },
      { path: "/sdcard/Empty files", count: 1, bytes: 0 },
    ],
    largest: [
      { path: longFile, category: "Custom media", modified: "2026-01-01", bytes: 100 },
      { path: "/sdcard/Download/example.pdf", category: "Documents", modified: "2025-12-31", bytes: 2048 },
    ],
  },
};

afterEach(cleanup);

test.each([
  {
    language: "en", titles: ["Files by type", "Heaviest folders", "Largest files"],
    typeHeaders: ["Type", "Files", "Size"], folderHeaders: ["Folder", "Files", "Size"],
    largestHeaders: ["File", "Type", "Modified (UTC)", "Size"],
    image: ["Images", "7,093", "6.0 GB"], pathCount: "2,415", tinySize: "1.0 MB",
    document: ["Documents", "2.0 KB"], other: "Other",
  },
  {
    language: "it", titles: ["File per tipo", "Cartelle più pesanti", "File più grandi"],
    typeHeaders: ["Tipo", "File", "Dimensione"], folderHeaders: ["Cartella", "File", "Dimensione"],
    largestHeaders: ["File", "Tipo", "Modifica (UTC)", "Dimensione"],
    image: ["Immagini", "7.093", "6,0 GB"], pathCount: "2.415", tinySize: "1,0 MB",
    document: ["Documenti", "2,0 KB"], other: "Altro",
  },
] as const)("preserves the full read-only rankings in $language", ({
  language, titles, typeHeaders, folderHeaders, largestHeaders, image, pathCount, tinySize, document, other,
}) => {
  const { container } = render(<>
    <StorageRankings report={report} language={language} />
    <LargestFiles report={report} language={language} />
  </>);
  const [types, folders, largest] = titles.map(name => within(screen.getByRole("table", { name })));
  const headers = (table: typeof types) => table.getAllByRole("columnheader").map(cell => cell.textContent);
  const rows = (table: typeof types) => table.getAllByRole("row").slice(1).map(row =>
    within(row).getAllByRole("cell").map(cell => cell.textContent)
  );

  expect(headers(types)).toEqual(typeHeaders);
  expect(headers(folders)).toEqual(folderHeaders);
  expect(headers(largest)).toEqual(largestHeaders);
  expect(rows(types).map(row => row[0])).toEqual([image[0], "Video" + (language === "en" ? "s" : ""), "Custom media", other]);
  expect(rows(types)[0]).toEqual(image);
  expect(rows(types)[2]).toEqual(["Custom media", "1", "1 B"]);
  expect(rows(types)[3]).toEqual([other, "1", "0 B"]);
  expect(rows(folders).map(row => row[0])).toEqual(report.files.folders.map(row => row.path));
  expect(rows(folders)[0]).toEqual([longFolder, pathCount, image[2]]);
  expect(rows(folders)[2][2]).toBe(tinySize);
  expect(rows(largest)).toEqual([
    [longFile, "Custom media", "2026-01-01", "100 B"],
    ["/sdcard/Download/example.pdf", document[0], "2025-12-31", document[1]],
  ]);
  expect(largest.getByText("2026-01-01").getAttribute("datetime")).toBe("2026-01-01");
  expect(container.querySelectorAll("svg").length).toBe(8);
  expect(container.querySelector("svg:not([aria-hidden=true] *)")).toBeNull();
  expect(container.querySelector(".storage-ranking-bar:not([aria-hidden=true])")).toBeNull();
  expect(container.querySelector("[title], [tabindex], [aria-selected], button, input, a")).toBeNull();
});

test("scales types and folders independently, including zero and tiny rows", () => {
  const { rerender } = render(<StorageRankings report={report} language="en" />);
  const fill = (table: string, label: string) => within(screen.getByRole("table", { name: table }))
    .getByText(label).closest("tr")?.querySelector<HTMLElement>(".storage-ranking-bar > span");

  expect(fill("Files by type", "Images")?.style.width).toBe("30%");
  expect(fill("Heaviest folders", longFolder)?.style.width).toBe("50%");
  expect(fill("Files by type", "Videos")?.style.width).toBe("100%");
  expect(Number.parseFloat(fill("Files by type", "Custom media")?.style.width ?? "")).toBeGreaterThan(0);
  expect(fill("Files by type", "Other")).toBeNull();

  const resized = { ...report, files: {
    ...report.files, folders: report.files.folders.map(row =>
      row.path === "/sdcard/Download" ? { ...row, bytes: 24 * gb } : row),
  } };
  rerender(<StorageRankings report={resized} language="en" />);
  expect(fill("Files by type", "Images")?.style.width).toBe("30%");
  expect(fill("Heaviest folders", longFolder)?.style.width).toBe("25%");

  const zero = { ...report, files: {
    ...report.files, categories: report.files.categories.map(row => ({ ...row, bytes: 0 })),
  } };
  rerender(<StorageRankings report={zero} language="en" />);
  for (const { name } of zero.files.categories) expect(fill("Files by type", name)).toBeNull();
});

test("omits each empty ranking independently", () => {
  const empty = { ...report, files: { ...report.files, categories: [], folders: [], largest: [] } };
  const { rerender } = render(<>
    <StorageRankings report={empty} language="en" />
    <LargestFiles report={report} language="en" />
  </>);
  expect(screen.getAllByRole("table")).toEqual([screen.getByRole("table", { name: "Largest files" })]);

  rerender(<>
    <StorageRankings report={report} language="en" />
    <LargestFiles report={empty} language="en" />
  </>);
  expect(screen.getAllByRole("table")).toHaveLength(2);
  expect(screen.queryByRole("table", { name: "Largest files" })).toBeNull();
});
