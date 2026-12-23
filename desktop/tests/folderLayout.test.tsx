// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { NamedDestinations } from "../src/NamedDestinations";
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

test("a layout can be chosen before the folder and only saved with its verified identity", async () => {
  const user = userEvent.setup();
  const changes: unknown[] = [];
  let chosen: string | null = null;
  mockIPC((command, data) => {
    if (command === "choose_folder") return chosen;
    if (command === "transfer_layout") return { serial, destination, binding, inherited: true, layout: "year-month" };
    if (command !== "named_destinations") throw Error(command);
    const { change } = data as { change?: unknown };
    if (change) changes.push(change);
    return { serial, aliases: [] };
  });
  render(<NamedDestinations serial={serial} language="en" fallback="year-month" />);
  await user.click(screen.getByText("Destinations"));
  const layout = screen.getByLabelText<HTMLSelectElement>("Folder organization");
  expect(layout.selectedOptions[0].textContent).toBe("Use default (Year and month)");
  await user.selectOptions(layout, "flat");
  await user.type(screen.getByLabelText("Destination name"), "Family");
  const save = screen.getByRole<HTMLButtonElement>("button", { name: "Register destination" });
  const pick = screen.getByText("Choose mounted folder");
  await user.click(pick);
  expect(layout.value).toBe("flat");
  expect(save.disabled).toBe(true);
  chosen = destination;
  await user.click(pick);
  await screen.findByText(destination);
  expect(layout.value).toBe("flat");
  expect(changes).toEqual([]);
  await user.click(save);
  await waitFor(() => expect(layout.value).toBe(""));
  expect(changes).toEqual([{ action: "register", folder: destination, name: "Family", kind: "alias",
    organization: { binding, layout: "flat" } }]);
});

test("reselecting the same folder keeps the draft but switching folders clears it", async () => {
  const user = userEvent.setup();
  let selected = destination;
  mockIPC(command => {
    if (command === "named_destinations") return { serial, aliases: [] };
    if (command === "choose_folder") return selected;
    if (command === "transfer_layout") return { serial, destination: selected, binding: selected === destination ? binding : "b".repeat(64),
      inherited: true, layout: "original" };
    throw Error(command);
  });
  render(<NamedDestinations serial={serial} language="en" fallback="original" />);
  await user.click(screen.getByText("Destinations"));
  const layout = screen.getByLabelText<HTMLSelectElement>("Folder organization");
  const pick = screen.getByText("Choose mounted folder");
  await user.click(pick);
  await screen.findByText(destination);
  await user.selectOptions(layout, "flat");
  await user.click(pick);
  await waitFor(() => expect(layout.disabled).toBe(false));
  expect(layout.value).toBe("flat");
  selected = "/Volumes/Another";
  await user.click(pick);
  await screen.findByText(selected);
  expect(layout.selectedOptions[0].textContent).toBe("Use default (Keep original folders)");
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
