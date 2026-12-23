// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import { PendingTransfers, TransferActions } from "../src/Transfer";
import { reviewPhoneName } from "../src/ReviewRoute";
import type { Progress, Transfer } from "../src/transferBridge";
import type { FileSelection } from "../src/useSelection";

afterEach(() => {
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
});

const serial = "FAKE123";
const folder = "/Volumes/Example/Archive";
const file = { id: "fake", path: "/sdcard/DCIM/IMG_20220704.jpg", size: 7, modified: 100 };
const selected: FileSelection = {
  files: [file], previous: null, excluded: [], serial, count: 1, bytes: 7, scope: null,
};
const preview: Transfer = {
  serial, mode: "copy", destination: folder, plan: "example-plan", status: "preview",
  phone_free_before: null, phone_free_after: null, measured_change_bytes: null,
  count: 1, bytes: 7, estimate: 0, free_bytes: 4096,
  items: [{ ...file, outcome: "ready", target: "2022/07/IMG_20220704.jpg" }],
};

function bridge() {
  let saved: string | null = null;
  const applied: string[] = [];
  mockIPC((command, data) => {
    const payload = data as { serial: string; remember?: string; forget: boolean; selection: FileSelection;
      mode: "copy" | "move"; plan: string; confirm: boolean; events: Channel<Progress> };
    if (command === "choose_folder") return folder;
    expect(payload.serial).toBe(serial);
    if (command === "transfer_destination") {
      if (payload.forget) saved = null;
      if (payload.remember) saved = payload.remember;
      return { serial, destination: saved, free_bytes: saved ? 4096 : null };
    }
    if (command === "transfer_plan") {
      expect(payload.selection.files).toEqual([file]);
      return { ...preview, mode: payload.mode, plan: payload.mode === "copy" ? preview.plan : "move-plan" };
    }
    if (command === "transfer_run") {
      expect(payload.confirm).toBe(true);
      applied.push(payload.plan);
      const item = { ...preview.items[0], outcome: "copied" as const };
      payload.events.onmessage({ serial, plan: payload.plan, done: 1, count: 1, item });
      return { ...preview, plan: payload.plan, mode: payload.mode, status: "complete",
        items: [{ ...item, removal: payload.mode === "move" ? "removed" : "retained" }], measured_change_bytes: 0 };
    }
    throw new Error(command);
  });
  return applied;
}

test("review the exact copy, remember the chosen folder only on request, and confirm once", async () => {
  const applied = bridge();
  const user = userEvent.setup();
  render(<TransferActions selection={selected} language="en" editing={false} />);
  await user.click(screen.getByText("Copy"));
  await user.click(await screen.findByText("Choose folder"));
  expect(await screen.findByText("Only this time")).toBeTruthy();
  await user.click(screen.getByText("Remember for this phone"));
  expect(await screen.findByText("Saved on this computer")).toBeTruthy();
  await user.click(screen.getByText("Review copy"));
  expect(await screen.findByText(file.path)).toBeTruthy();
  expect(screen.getByText(/original stays on the phone/)).toBeTruthy();
  expect(screen.getByText("Phone · " + file.path)).toBeTruthy();
  expect(screen.getByText(folder + "/2022/07/")).toBeTruthy();
  const details = screen.getByText("Details").closest("details")!;
  expect(details.open).toBe(false);
  expect(details.textContent).toContain(serial);
  expect(details.textContent).toContain("4.0 KB available");
  expect(details.textContent).toContain("7 B");
  expect(details.textContent).toContain(folder + "/" + preview.items[0].target);
  expect(screen.queryByText("Review copy")).toBeNull();
  expect(applied).toEqual([]);
  await user.click(screen.getByText("Copy 1 file"));
  expect(await screen.findByText("Copied and verified")).toBeTruthy();
  expect(applied).toEqual([preview.plan]);
  expect(screen.queryByText("Copy 1 file")).toBeNull();
});

test("Italian copy approval disappears after a selection edit", async () => {
  const applied = bridge();
  const user = userEvent.setup();
  const { rerender } = render(<TransferActions selection={selected} language="it" editing={false} />);
  await user.click(screen.getByText("Copia"));
  await user.click(await screen.findByText("Scegli cartella"));
  await user.click(await screen.findByText("Rivedi copia"));
  expect(await screen.findByText("Copia 1 file")).toBeTruthy();
  rerender(<TransferActions selection={{ ...selected, files: [{ ...file, path: "/sdcard/Other.jpg" }] }}
    language="it" editing={false} />);
  expect(screen.queryByText("Copia 1 file")).toBeNull();
  expect(applied).toEqual([]);
});

test("switching to move requires a new plan and explicitly warns about identical copies", async () => {
  const applied = bridge();
  const user = userEvent.setup();
  render(<TransferActions selection={selected} language="it" editing={false} />);
  await user.click(screen.getByText("Copia"));
  await user.click(await screen.findByText("Scegli cartella"));
  await user.click(await screen.findByText("Rivedi copia"));
  await screen.findByText("Copia 1 file");
  await user.click(screen.getByText("Modifica"));
  await user.click(screen.getByText("Sposta"));
  expect(screen.queryByText("Copia 1 file")).toBeNull();
  expect(screen.queryByText("Sposta 1 file")).toBeNull();
  expect(screen.getByText(/anche se già presente/)).toBeTruthy();
  await user.click(screen.getByText("Rivedi spostamento"));
  expect(applied).toEqual([]);
  await user.click(await screen.findByText("Sposta 1 file"));
  expect(await screen.findByText("Rimosso dal telefono")).toBeTruthy();
  expect(screen.getByText("Variazione misurata · 0 B")).toBeTruthy();
  expect(applied).toEqual(["move-plan"]);
});

test("stop targets only the active plan and waits for the engine to pause", async () => {
  const user = userEvent.setup();
  const paused = vi.fn();
  let finish!: (result: Transfer) => void;
  const running = new Promise<Transfer>(resolve => { finish = resolve; });
  const calls: string[] = [];
  mockIPC((command, data) => {
    calls.push(command);
    if (command === "transfer_run") return running;
    expect(command).toBe("transfer_stop");
    expect(data).toEqual({ serial, mode: "copy", plan: preview.plan });
  });
  render(<TransferActions selection={selected} language="it" editing={false} initialReview={preview} onPause={paused} />);
  await user.click(screen.getByText("Copia 1 file"));
  await user.click(await screen.findByText("Ferma trasferimento"));
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Arresto in corso…" }).disabled).toBe(true);
  expect(paused).not.toHaveBeenCalled();
  finish({ ...preview, status: "paused", cause: "stopped", items: [{ ...preview.items[0], outcome: "pending" }] });
  await screen.findByText("Trasferimento in pausa");
  expect(screen.getByText("In attesa")).toBeTruthy();
  expect(paused).toHaveBeenCalledOnce();
  expect(calls).toEqual(["transfer_run", "transfer_stop"]);
});

test("reopen a verified move and report a missing original without claiming success", async () => {
  const user = userEvent.setup();
  const move = { ...preview, mode: "move", cause: "uncertain", copied_bytes: 7 };
  const items = [{ ...file, target: preview.items[0].target, outcome: "copied", removal: "missing" }];
  const applied = vi.fn();
  mockIPC((command, data) => {
    if (command === "transfer_pending") return { serial, jobs: [{ ...move, done: 0, available: true }] };
    if (command === "review_resume") return { ...move, status: "dry_run", items };
    if (command === "transfer_run") {
      applied(data);
      return { ...move, status: "partial", items, measured_change_bytes: 4096 };
    }
    throw new Error(command);
  });
  render(<PendingTransfers serial={serial} language="en" />);
  expect(await screen.findByText("Verified new copies · 7 B")).toBeTruthy();
  expect(screen.getByText("Removal unconfirmed")).toBeTruthy();
  await user.click(screen.getByText("Resume"));
  expect(await screen.findByText("No eligible files.")).toBeTruthy();
  expect(screen.getAllByText(/Missing/).length).toBeGreaterThan(0);
  expect(screen.queryByRole("button", { name: /Move/ })).toBeNull();
  await user.click(screen.getByText("Cancel"));
  expect(applied).not.toHaveBeenCalled();
});

test("reopen a paused transfer, reconnect the disk, review before resuming the same job", async () => {
  const user = userEvent.setup();
  let connected = false;
  let completed = false;
  mockIPC((command, data) => {
    const payload = data as { plan: string; serial: string; resume: boolean; confirm: boolean };
    expect(payload.serial).toBe(serial);
    if (command === "transfer_pending") return {
      serial, jobs: completed ? [] : [{ ...preview, available: connected, done: 0 }],
    };
    expect(payload.plan).toBe(preview.plan);
    if (command === "review_resume") return { ...preview, status: "dry_run" };
    if (command === "transfer_run") {
      expect(payload.resume && payload.confirm).toBe(true);
      completed = true;
      return { ...preview, status: "complete", items: [{ ...preview.items[0], outcome: "copied" }] };
    }
    throw new Error(command);
  });
  const first = render(<PendingTransfers serial={serial} language="it" />);
  expect(await screen.findByText(/Ricollega il disco/)).toBeTruthy();
  expect(screen.queryByText("Riprendi")).toBeNull();
  first.unmount();
  connected = true;
  const second = render(<PendingTransfers serial={serial} language="en" />);
  await user.click(await screen.findByText("Resume"));
  expect(await screen.findByText(file.path)).toBeTruthy();
  expect(completed).toBe(false);
  second.rerender(<PendingTransfers serial={serial} language="en"
    reviewScope={{ partial: false, excluded: 0, uncertain: 0 }} />);
  expect(screen.queryByText("Resume · Copy 1 file")).toBeNull();
  await user.click(await screen.findByText("Resume"));
  await user.click(screen.getByText("Resume · Copy 1 file"));
  expect(await screen.findByText("Copied and verified")).toBeTruthy();
  expect(completed).toBe(true);
});

test("inspect and forget an explicitly saved folder across sessions without approving a transfer", async () => {
  const applied = bridge();
  const user = userEvent.setup();
  const actions = <TransferActions selection={selected} language="en" editing={false} />;
  const first = render(actions);
  await user.click(screen.getByText("Copy"));
  await user.click(await screen.findByText("Choose folder"));
  await user.click(await screen.findByText("Remember for this phone"));
  await screen.findByText("Saved on this computer");
  first.unmount();
  const second = render(actions);
  await user.click(screen.getByText("Copy"));
  await screen.findByText(folder);
  await user.click(await screen.findByText("Forget saved folder"));
  expect(screen.queryByText(folder)).toBeNull();
  second.unmount();
  render(actions);
  await user.click(screen.getByText("Copy"));
  await screen.findByText("Choose folder");
  expect(screen.queryByText(folder)).toBeNull();
  expect(applied).toEqual([]);
});

test("settings explicitly register, inspect, rename and forget a mounted folder without a transfer", async () => {
  const { Settings } = await import("../src/Settings");
  vi.stubGlobal("localStorage", { getItem: () => null });
  const user = userEvent.setup();
  const changes: unknown[] = [];
  let name = "";
  mockIPC((command, data) => {
    if (command === "choose_folder") return folder;
    if (command === "transfer_default_layout") return "year-month";
    if (command === "transfer_duplicate_search") return false;
    if (command === "transfer_layout") return { serial, destination: folder, layout: "original", inherited: false, binding: "volume" };
    expect(command).toBe("named_destinations");
    const payload = data as { serial: string; change?: { action: string; name?: string } };
    expect(payload.serial).toBe(serial);
    if (payload.change) {
      changes.push(payload.change);
      name = payload.change.name ?? "";
    }
    return { serial, aliases: name ? [{ id: "local", name, destination: folder, kind: "network", binding: "volume", layout: "flat", inherited: false,
      status: "ready", capacity_bytes: 8192, free_bytes: 4096 }] : [] };
  });
  render(<Settings language="it" locale="it" setLocale={() => {}} theme="system" setTheme={() => {}} serial={serial} />);
  await user.click(screen.getByText("Destinazioni"));
  const field = await screen.findByLabelText("Nome destinazione");
  await user.type(field, "NAS");
  await user.selectOptions(screen.getByLabelText("Tipo di destinazione"), "network");
  const layout = screen.getByLabelText<HTMLSelectElement>("Organizzazione delle cartelle");
  await user.selectOptions(layout, "flat");
  await user.click(screen.getByText("Scegli cartella montata"));
  await screen.findByText(folder);
  expect(changes).toEqual([]);
  expect(layout.value).toBe("original");
  expect(screen.getByText(/Questa cartella ha già una regola salvata/)).toBeTruthy();
  await user.selectOptions(layout, "flat");
  expect(screen.queryByText(/Questa cartella ha già una regola salvata/)).toBeNull();
  await user.click(screen.getByText("Registra destinazione"));
  await screen.findByText(/liberi su/);
  await user.click(screen.getByText("Modifica NAS"));
  const edit = screen.getByLabelText<HTMLSelectElement>("Organizzazione delle cartelle");
  expect(edit.value).toBe("flat");
  await user.selectOptions(edit, "");
  await user.clear(field);
  await user.type(field, "Archivio");
  await user.click(screen.getByText("Salva"));
  await user.click(await screen.findByText("Dimentica nome Archivio"));
  expect(screen.queryByText(folder)).toBeNull();
  expect(changes).toEqual([
    { action: "register", name: "NAS", folder, kind: "network", organization: { binding: "volume", layout: "flat" } },
    { action: "rename", id: "local", name: "Archivio", kind: "network", organization: { binding: "volume", layout: null } },
    { action: "forget", id: "local" },
  ]);
});

test("an unresolved suggestion waits for a choice, and a named transfer never falls back to a preference", async () => {
  const user = userEvent.setup();
  const calls: string[] = [];
  mockIPC((command, data) => {
    calls.push(command);
    if (command === "transfer_destination") return { serial, destination: "/other", free_bytes: 1024 };
    if (command === "named_destinations") return { serial, aliases: [
      { id: "offline", name: "Drive", destination: "/disconnected", status: "unavailable", capacity_bytes: null, free_bytes: null },
      { id: "local", name: "NAS", destination: folder, status: "ready", capacity_bytes: 8192, free_bytes: 4096 },
    ] };
    expect(data).toMatchObject({ serial, mode: "move", alias: "NAS" });
    if (command === "transfer_plan") return { ...preview, mode: "move", destination: "/other" };
    throw new Error(command);
  });
  render(<TransferActions selection={selected} language="en" editing={false} suggestion={{ operation: "move" }} />);
  const button = await screen.findByRole<HTMLButtonElement>("button", { name: "Review move" });
  expect(button.disabled).toBe(true);
  await user.click(screen.getByText("Destinations"));
  expect((await screen.findByRole<HTMLButtonElement>("button", { name: "Use Drive" })).disabled).toBe(true);
  await user.click(screen.getByText("Use NAS"));
  await user.click(button);
  await screen.findByText(/Check this name in Settings/);
  expect(screen.queryByText("Move 1 file")).toBeNull();
  expect(calls).toEqual(["named_destinations", "transfer_plan"]);
});

test.each([true, false])("refresh removed files after a move and keep paused transfers resumable (pause=%s)", async pause => {
  const { Files } = await import("../src/Files");
  const user = userEvent.setup();
  const move = { ...preview, mode: "move" };
  let paused = false;
  let moved = false;
  mockIPC((command, data) => {
    if (command === "scan_files") {
      const { events } = data as { events: Channel<unknown> };
      const files = moved ? [] : [{ ...file, category: "Images" }];
      const batch = { serial, status: "complete", count: files.length, bytes: moved ? 0 : file.size, sources: [], gaps: [] };
      events.onmessage({ event: "batch", data: { ...batch, files } });
      events.onmessage({ event: "final", data: batch });
      return 1;
    }
    if (command === "transfer_pending") return { serial, jobs: paused && !moved ? [{ ...move, done: 0, available: true }] : [] };
    if (command === "edit_selection") return selected;
    if (command === "transfer_destination") return { serial, destination: folder, free_bytes: 4096 };
    if (command === "transfer_plan") return move;
    if (command === "review_resume") return { ...move, status: "dry_run" };
    if (command === "transfer_run") {
      if (pause && !paused) {
        paused = true;
        return { ...move, status: "paused", cause: "stopped" };
      }
      moved = true;
      return { ...move, status: "complete", items: [{ ...move.items[0], outcome: "copied", removal: "removed" }] };
    }
    throw Error(command);
  });
  render(<Files serial={serial} language="en" />);
  await user.click(await screen.findByLabelText(/Select IMG_/));
  await user.click(await screen.findByText("Move"));
  await user.click(await screen.findByText("Review move"));
  await user.click(await screen.findByText("Move 1 file"));
  if (pause) {
    await screen.findByText("Transfer paused");
    await user.click(await screen.findByText("Resume"));
    await user.click(await screen.findByText("Resume · Move 1 file"));
    await screen.findByText("Transfer results");
  } else {
    await screen.findByText("Moved from phone · 1 / 1");
    expect(screen.queryByLabelText(/Select IMG_/)).toBeNull();
    expect(screen.getByText("0 files selected")).toBeTruthy();
  }
  expect(screen.queryByText("Transfer paused")).toBeNull();
  await user.click(screen.getByText("Done"));
  await screen.findByText("0 files selected");
  expect(screen.queryByLabelText(/Select IMG_/)).toBeNull();
  expect(screen.queryByText("Resume")).toBeNull();
});

test.each(["it", "en"] as const)("a partial review separates omissions and rescan from approval in %s", async language => {
  const user = userEvent.setup();
  const it = language === "it";
  const rescan = vi.fn();
  const run = vi.fn();
  mockIPC(run);
  const scope = { partial: true, uncertain: 1, uncertainPaths: ["/sdcard/DCIM/unknown.png"], excluded: 2 };
  render(<TransferActions language={language} editing={false} phoneName="Shared phone" selection={selected}
    initialReview={{ ...preview, alias: "Pictures" }} reviewScope={scope} onRescan={rescan} />);
  expect(screen.getByText("Shared phone · " + file.path)).toBeTruthy();
  expect(screen.getByText("Pictures · " + folder + "/2022/07/")).toBeTruthy();
  expect(screen.getByText(it ? /data o tipo incerti · 1 file/ : /uncertain date or type · 1 file/)).toBeTruthy();
  expect(screen.getByText(it ? /manualmente · 2 file/ : /Manually excluded · 2 files/)).toBeTruthy();
  expect(screen.getByText(it ? /Scansione incompleta/ : /Partial scan/)).toBeTruthy();
  const inspect = screen.getByText(it ? "Esamina" : "Inspect");
  inspect.focus();
  await user.keyboard("{Enter}");
  expect(await screen.findByText(scope.uncertainPaths[0])).toBeTruthy();
  expect(screen.getByRole("button", { name: it ? "Copia 1 file" : "Copy 1 file" })).toBeTruthy();
  await user.click(screen.getByText(it ? "Ripeti scansione" : "Scan again"));
  expect(rescan).toHaveBeenCalledOnce();
  expect(run).not.toHaveBeenCalled();
});

test("disambiguate the phone only for matching names and summarize mixed folders with every full path pair", async () => {
  const profiles = [{ serial: "OTHER", name: "Studio", last_seen: "" }];
  const phone = reviewPhoneName("Studio", serial, profiles);
  expect(reviewPhoneName("Travel", serial, profiles)).toBe("Travel");
  const document = { ...file, id: "doc", path: "/sdcard/Download/" + "book".repeat(45) + ".pdf" };
  const second = { ...file, id: "second", path: "/sdcard/DCIM/another.jpg" };
  const items = [preview.items[0], { ...document, target: document.path.split("/").at(-1)!, outcome: "ready" as const },
    { ...second, target: "2023/10/another.jpg", outcome: "ready" as const }];
  const selection = { ...selected, files: [file, document, second], count: 3, bytes: 21 };
  render(<TransferActions language="en" editing={false} phoneName={phone} selection={selection}
    initialReview={{ ...preview, count: 3, bytes: 21, items }} />);
  expect(screen.getByText("Studio · FAKE123 · 2 folders")).toBeTruthy();
  expect(screen.getByText(folder + " · 3 folders")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Copy 3 files" })).toBeTruthy();
  await userEvent.click(screen.getByText("Details"));
  expect(screen.getAllByRole("listitem").map(row => row.textContent))
    .toEqual(items.map(item => item.path + "→ " + folder + "/" + item.target + "Ready"));
});

test.each(["collision", "changed", "unverified"] as const)("no eligible files after %s", outcome => {
  render(<TransferActions selection={selected} language="en" editing={false}
    initialReview={{ ...preview, items: [{ ...preview.items[0], outcome }] }} />);
  expect(screen.getByText("No eligible files.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Copy/ })).toBeNull();
  expect(screen.getByRole("button", { name: "Edit" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Cancel" })).toBeTruthy();
});

test("surface a collision, count only the ready file and warn if the space may not suffice", () => {
  const conflict = { ...preview.items[0], id: "other", path: "/sdcard/Other/conflict.jpg", outcome: "collision" as const };
  render(<TransferActions selection={{ ...selected, files: [file, conflict], count: 2, bytes: 14 }}
    language="en" editing={false} initialReview={{ ...preview, count: 2, bytes: 14, free_bytes: 3, items: [...preview.items, conflict] }} />);
  expect(screen.getByText("Phone · " + file.path)).toBeTruthy();
  expect(screen.getByRole("button", { name: "Copy 1 file" })).toBeTruthy();
  expect(screen.getAllByRole("alert").map(row => row.textContent)).toEqual(["Name taken · skipped", "The copies may not fit in this folder."]);
});

test("show the actual verified path on reuse after move confirmation", async () => {
  const target = folder + "/already-here.jpg";
  const move = { ...preview, mode: "move" as const };
  const run = vi.fn(() => ({ ...move, status: "complete", items: [{ ...file, target, outcome: "archived", removal: "removed" }] }));
  mockIPC(run);
  render(<TransferActions selection={selected} language="en" editing={false} initialReview={move} />);
  expect(screen.getByText(/only after verifying its copy, even if it already exists/)).toBeTruthy();
  expect(screen.queryByText("→ " + target)).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Move 1 file" }));
  expect(await screen.findByText("Identical copy verified")).toBeTruthy();
  expect(screen.getByText("→ " + target)).toBeTruthy();
  expect(screen.getByText("Removed from phone")).toBeTruthy();
  expect(run).toHaveBeenCalledOnce();
});
