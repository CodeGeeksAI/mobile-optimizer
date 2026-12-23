// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Settings } from "../src/Settings";
import { TransferActions } from "../src/Transfer";
import type { Transfer } from "../src/transferBridge";
import type { FileSelection } from "../src/useSelection";

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

const serial = "FAKE123", destination = "/Volumes/Example", binding = "a".repeat(64);

test.each(["light", "dark"])("personal default and saved folders stay in sync in %s", async theme => {
  document.documentElement.dataset.theme = theme;
  const user = userEvent.setup();
  const calls: unknown[] = [];
  mockIPC((command, data) => {
    if (command === "transfer_duplicate_search") return false;
    if (command === "named_destinations") return { serial, aliases: [
      { id: "local", name: "NAS", destination, binding, layout: "year-month", inherited: true,
        status: "ready", capacity_bytes: 4096, free_bytes: 2048 },
    ] };
    if (command !== "transfer_default_layout") throw Error(command);
    calls.push(data);
    const { layout } = data as { layout?: string };
    return layout === "flat" ? "invalid" : layout ?? "year-month";
  });
  render(<Settings language="it" serial={serial} locale="it" theme={theme} setLocale={() => {}} setTheme={() => {}} />);
  const select = await screen.findByLabelText<HTMLSelectElement>("Organizzazione predefinita delle cartelle");
  expect(select.value).toBe("year-month");
  await user.click(screen.getByText("Destinazioni"));
  await user.click(await screen.findByText("Modifica NAS"));
  const local = screen.getByLabelText<HTMLSelectElement>("Organizzazione delle cartelle");
  expect(local.value).toBe("");
  await user.selectOptions(select, "original");
  await waitFor(() => expect(select.value).toBe("original"));
  expect(local.selectedOptions[0].textContent).toBe("Usa predefinita (Mantieni le cartelle originali)");
  expect(screen.getByText("Mantieni le cartelle originali", { selector: "small" })).toBeTruthy();
  expect(calls).toEqual([{ layout: null }, { layout: "original" }]);
  await user.selectOptions(select, "flat");
  await screen.findByRole("alert");
  expect(select.value).toBe("original");
  expect(select.disabled).toBe(true);
});

const files = ["DCIM/Camera", "Pictures"].map((dir, index) => ({
  id: String(index), path: "/sdcard/" + dir + "/example.jpg", size: 12, modified: 600,
}));
const selection: FileSelection = { serial, count: 2, bytes: 24, files, previous: null, excluded: [], scope: null };
const preview: Transfer = {
  serial, count: 2, bytes: 24, destination, alias: "NAS", layout: "original", mode: "copy", plan: "before",
  status: "preview", capacity_bytes: 4096, free_bytes: 2048, estimate: 0,
  phone_free_before: null, phone_free_after: null, measured_change_bytes: null,
  items: files.map(file => ({ ...file, outcome: "ready", target: file.path.slice(8) })),
};

test("a named typed review edits one transfer, replaces approval and exposes flat collisions", async () => {
  const user = userEvent.setup();
  const calls: unknown[] = [];
  mockIPC((command, data) => {
    calls.push(command);
    expect(data).toMatchObject({ serial, mode: "copy", alias: "NAS", layout: "flat", selection });
    return { ...preview, layout: "flat", plan: "after",
      items: files.map(file => ({ ...file, outcome: "collision", target: "example.jpg" })) };
  });
  render(<TransferActions language="en" selection={selection} editing={false}
    initialReview={preview} suggestion={{ operation: "copy", destination_alias: "NAS" }} />);
  expect(screen.queryByRole("combobox")).toBeNull();
  expect(screen.getByText("Copy 2 files")).toBeTruthy();
  await user.click(screen.getByText("Edit"));
  expect(screen.queryByText("Copy 2 files")).toBeNull();
  const select = screen.getByRole<HTMLSelectElement>("combobox", { name: "Folders for this transfer only" });
  expect(select.value).toBe("original");
  await user.selectOptions(select, "flat");
  expect(calls).toEqual([]);
  await user.click(screen.getByText("Review copy"));
  await screen.findByText("No eligible files.");
  expect(screen.getAllByRole("alert").some(row => row.textContent?.includes("Name taken"))).toBe(true);
  expect(screen.queryByText("Copy 2 files")).toBeNull();
  expect(calls).toEqual(["transfer_plan"]);
});

test("manual Edit requests a new plan and only approves the selected override", async () => {
  const user = userEvent.setup();
  const calls: unknown[] = [];
  const unique = files.map((file, i) => ({ ...file, path: file.path.replace("example", "photo" + i) }));
  const first = { ...preview, alias: undefined,
    items: unique.map(file => ({ ...file, target: file.path.slice(8), outcome: "ready" })) };
  const updated = { ...first, layout: "flat", plan: "chosen",
    items: unique.map((file, i) => ({ ...file, target: "photo" + i + ".jpg", outcome: "ready" })) };
  mockIPC((command, data) => {
    const input = data as { layout?: string; plan?: string };
    if (command === "transfer_destination") return { serial, destination, free_bytes: 4096 };
    calls.push([command, input.layout, input.plan]);
    if (command === "transfer_plan") {
      return input.layout ? updated : first;
    }
    if (command === "transfer_run") return { ...updated, status: "complete",
      items: updated.items.map(file => ({ ...file, target: destination + "/" + file.target, outcome: "copied" })) };
    throw Error(command);
  });
  render(<TransferActions language="it" selection={{ ...selection, files: unique }} editing={false} />);
  await user.click(screen.getByText("Copia"));
  await screen.findByText(destination);
  await user.click(screen.getByText("Rivedi copia"));
  await user.click(await screen.findByText("Modifica"));
  await user.selectOptions(screen.getByRole("combobox"), "flat");
  await user.click(screen.getByText("Rivedi copia"));
  await screen.findByText("→ " + destination + "/photo0.jpg");
  await user.click(screen.getByText("Copia 2 file"));
  await screen.findByText("Esito del trasferimento");
  expect(calls).toEqual([
    ["transfer_plan", undefined, undefined], ["transfer_plan", "flat", undefined], ["transfer_run", undefined, "chosen"],
  ]);
});
