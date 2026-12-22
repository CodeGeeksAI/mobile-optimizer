// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { StorageCapacity } from "../src/StorageCapacity";
import type { StorageReport } from "../src/storageReport";

const reference: StorageReport = {
  serial: "TEST123", measured_at: "2026-01-02T03:04:05Z", root: "/sdcard/", top: 20,
  total_bytes: 241377162035, used_bytes: 109306917683, free_bytes: 132070244352,
  files: { status: "partial", count: 10000, bytes: 28024661606, categories: [], folders: [], largest: [] },
  android_categories: { status: "cached", rows: [{ name: "Photos", bytes: 132070244352 }] },
};

afterEach(cleanup);

function legend() {
  return screen.getAllByRole("term").map(term => {
    const value = term.nextElementSibling?.textContent?.replace(/\s+/g, " ");
    return [term.textContent, value];
  });
}

test("localizes the reference percentage and each capacity reading", () => {
  const { container, rerender } = render(<StorageCapacity report={reference} language="en" />);
  expect(screen.getAllByText("45.3%")).toHaveLength(1);
  expect(screen.getByText("45.3%").parentElement?.textContent).toBe("45.3% Used");
  expect(legend()).toEqual([["Free", "123.0 GB"], ["Used", "101.8 GB"], ["Total", "224.8 GB"]]);
  expect(Array.from(container.querySelectorAll("svg")).every(svg => svg.getAttribute("aria-hidden") === "true")).toBe(true);

  rerender(<StorageCapacity report={reference} language="it" />);
  expect(screen.getByText("45,3%").parentElement?.textContent).toBe("45,3% In uso");
  expect(legend()).toEqual([["Liberi", "123,0 GB"], ["In uso", "101,8 GB"], ["Totale", "224,8 GB"]]);
});

test("derives ring geometry and percentage from byte capacity alone", () => {
  const { container, rerender } = render(<StorageCapacity report={reference} language="en" />);
  const graphic = () => container.querySelector(".storage-capacity-gauge svg")?.innerHTML;
  const before = graphic();
  rerender(<StorageCapacity language="en" report={{
    ...reference,
    files: { ...reference.files, status: "unavailable", count: null, bytes: null },
    android_categories: { status: "unavailable", rows: [] },
  }} />);
  expect(graphic()).toBe(before);
  expect(screen.getByText("45.3%")).toBeTruthy();

  rerender(<StorageCapacity language="en" report={{ ...reference, used_bytes: 1500, total_bytes: 2048, free_bytes: 548 }} />);
  expect(screen.getByText("73.2%")).toBeTruthy();
  expect(legend()).toEqual([["Free", "548 B"], ["Used", "1.5 KB"], ["Total", "2.0 KB"]]);
  const dash = container.querySelector("circle.storage-capacity-used")?.getAttribute("stroke-dasharray");
  expect(Number(dash?.split(" ")[0])).toBe(1500 / 2048 * 100);
});

test.each([[0, "0.0%", "free"], [4096, "100.0%", "used"]])(
  "displays a continuous ring at %i used bytes",
  (used, percent, color) => {
    const { container } = render(<StorageCapacity language="en" report={{
      ...reference, total_bytes: 4096, used_bytes: used, free_bytes: 4096 - used,
    }} />);
    expect(screen.getByText(percent)).toBeTruthy();
    const circles = container.querySelectorAll("circle");
    expect(circles).toHaveLength(1);
    expect(circles[0].classList.contains(`storage-capacity-${color}`)).toBe(true);
    expect(circles[0].hasAttribute("stroke-dasharray")).toBe(false);
  },
);

test("retains a tiny used arc even when the percentage rounds to zero", () => {
  const { container } = render(<StorageCapacity language="en" report={{
    ...reference, used_bytes: 1, total_bytes: 10000, free_bytes: 9999,
  }} />);
  expect(screen.getByText("0.0%")).toBeTruthy();
  const dash = container.querySelector("circle.storage-capacity-used")?.getAttribute("stroke-dasharray");
  expect(Number(dash?.split(" ")[0])).toBe(0.01);
});

test.each([0, 100, Infinity])("keeps valid byte readings with an unavailable ratio (total %s)", total => {
  const { container } = render(<StorageCapacity language="it" report={{
    ...reference, used_bytes: 1500, total_bytes: total, free_bytes: 548,
  }} />);
  expect(container.querySelector(".storage-capacity-reading")?.textContent).toBe("Non disponibile");
  expect(container.querySelectorAll("circle.storage-capacity-neutral")).toHaveLength(1);
  expect(legend().slice(0, 2)).toEqual([["Liberi", "548 B"], ["In uso", "1,5 KB"]]);
});
