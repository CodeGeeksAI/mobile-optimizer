// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { delimiter, resolve } from "node:path";
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { afterEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import type { Channel } from "@tauri-apps/api/core";
import App from "../src/App";
import type { ScanEvent } from "../src/useFileScan";

let home: string | undefined;
afterEach(() => {
  if (home) rmSync(home, { recursive: true, force: true });
  home = undefined;
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
});

const plugin = resolve("../plugins/mobile-optimizer");
function cli(args: string[], input?: unknown, scan = "goals") {
  return execFileSync("python3", [resolve(plugin, "scripts/mobile_optimizer.py"), "--json", ...args], {
    input: JSON.stringify(input), encoding: "utf8", stdio: "pipe",
    env: { ...process.env, MOBILE_OPTIMIZER_HOME: home, FAKE_ADB_STATE: "pair", FAKE_SCAN: scan,
      PATH: resolve(plugin, "tests/fixtures/bridge") + delimiter + process.env.PATH },
  });
}

function workspace(locale: "it" | "en", online?: () => Promise<unknown>, scan = "goals", delay?: { scan?: Promise<void>; filter?: Promise<void> }) {
  vi.stubGlobal("localStorage", { getItem: (key: string) => key === "locale" ? locale : null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const calls: string[] = [];
  if (scan === "combined") {
    home = mkdtempSync(resolve(tmpdir(), "optimizer-combined-"));
    mkdirSync(resolve(home, "NAS"));
  }
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "disconnected" };
    calls.push(command);
    const { request, events, serial = "FAKE123", edit } = args as {
      request: { action: string; online: boolean }; events: Channel<ScanEvent>; serial: string; edit: unknown };
    if (command === "connection") return {
      status: "ready", phone: { serial, model: serial, android: "15", battery: 95, free: 500, total: 1000 },
      devices: ["FAKE123", "FAKE456"].map(serial => ({ serial, state: "device" })),
    };
    if (command === "conversation") return { history: false, conversations: [], id: null, turns: [] };
    if (command === "ask_history") return { status: "unhandled" };
    if (command === "assistant_request") {
      if (request.action === "connect") return { provider: "codex", billing: "plan", status: "connected" };
      if (request.online && online) return online();
      return JSON.parse(cli(["assistant", "propose"], request)).data;
    }
    if (command === "scan_files") {
      const stream = cli(["--serial", serial, "files", "scan", "--stream"], undefined, scan);
      const publish = () => stream.trimEnd().split("\n").forEach(line => events.onmessage(JSON.parse(line)));
      if (delay?.scan) void delay.scan.then(publish);
      else publish();
      return 1;
    }
    if (command === "cancel_scan") return;
    if (command === "estimate_goal") {
      const { operation, targetBytes, selectedBytes } = args as { operation: string; targetBytes: number; selectedBytes: number };
      return JSON.parse(cli(["assistant", "estimate"], { operation, target_bytes: targetBytes, selected_bytes: selectedBytes })).data;
    }
    if (command === "filter_files") {
      const filter = () => JSON.parse(cli(["files", "filter"], args)).data;
      return delay?.filter ? delay.filter.then(filter) : filter();
    }
    if (command === "storage_suggestions") {
      return JSON.parse(cli(["--serial", serial, "storage", "--suggestions"])).data;
    }
    if (command === "edit_selection") return JSON.parse(cli(["files", "select"], edit)).data;
    if (scan === "combined") {
      const { selection, choices, mode, plan, confirm, allowMedia } = args as {
        selection?: unknown; choices?: unknown; mode: string; plan: string; confirm?: boolean; allowMedia?: boolean;
      };
      const run = (args: string[], input?: unknown) =>
        JSON.parse(cli(["--serial", serial, ...args], input, scan)).data;
      if (command === "combine_files") return run(["files", "combine", "--mode", mode, "--delete-category", "screenshot"], { selection, choices });
      if (command === "choose_folder") return resolve(home!, "NAS");
      if (command === "transfer_plan") return run(["transfer", "plan", "--mode", mode, "--dest", resolve(home!, "NAS")], selection);
      if (command === "delete_plan") return run(["delete", "plan"], selection);
      if (command === "recheck_step" || command === "transfer_run" || command === "delete_run") {
        const action = mode === "trash" ? ["delete", "run"] : ["transfer", "run", "--mode", mode];
        const report = run([...action, "--plan", plan, ...(confirm ? ["--confirm"] : []), ...(allowMedia ? ["--allow-media"] : [])]);
        if (command === "recheck_step") return report.status === "dry_run" && report.items.every((item: {outcome: string}) => item.outcome === "ready");
        return report;
      }
    }
    if (command === "transfer_pending") return { serial, jobs: [] };
    if (command === "transfer_destination") return { serial, destination: null, free_bytes: null };
    throw new Error(command);
  });
  const user = userEvent.setup();
  render(<App />);
  async function ask(question: string) {
    const field = screen.getByRole("textbox", { name: /Show files|Mostra file/ });
    await user.clear(field);
    await user.type(field, question + "{Enter}");
  }
  return { user, ask, calls };
}

test("local suggestions open the measured Files criteria without a provider or selection", async () => {
  const { user, calls } = workspace("en");
  await user.click(await screen.findByRole("button", { name: "Find files to review" }));
  await user.click(await screen.findByRole("button", { name: /Screenshots.*10 B occupied/ }));
  const checkbox = await screen.findByLabelText<HTMLInputElement>(/Example.png/);
  expect(checkbox.checked).toBe(false);
  expect(screen.queryByLabelText(/Mare.mp4/)).toBeNull();
  expect(calls).not.toContain("assistant_request");
  expect(calls).not.toContain("edit_selection");
  expect(calls).not.toContain("delete_plan");
});

test.each(["en", "it"] as const)("Overview, summer, manual exclusion, narrow and undo in %s", async locale => {
  const { ask, user, calls } = workspace(locale);
  const it = locale === "it";
  await screen.findByText("FAKE123", { selector: "strong" });
  const goal = it ? "Sposta tutte le foto dell’estate 2024" : "Move all summer 2024 photos";
  await ask(goal);
  const checkbox = (day: string) => screen.getByLabelText<HTMLInputElement>(new RegExp("IMG_2024" + day));
  await screen.findByRole("button", { name: it ? "Rivedi spostamento" : "Review move" });
  expect(screen.getByText(goal)).toBeTruthy();
  expect(screen.getByDisplayValue("2024-06-01")).toBeTruthy();
  expect(screen.queryByText(it ? "Gestisci gli screenshot a parte" : "Review screenshots separately")).toBeNull();
  expect(screen.getByDisplayValue("2024-08-31")).toBeTruthy();
  expect(checkbox("0602").checked && checkbox("0713").checked && checkbox("0820").checked).toBe(true);
  expect(screen.queryByLabelText(/IMG_undated/)).toBeNull();
  await user.click(checkbox("0602"));
  expect(checkbox("0602").checked).toBe(false);
  await ask(it ? "Escludi luglio" : "Exclude July");
  await waitFor(() => expect(screen.getByText(it ? "1 file selezionato" : "1 file selected")).toBeTruthy());
  expect(checkbox("0602").checked).toBe(false);
  expect(screen.queryByLabelText(/IMG_20240713/)).toBeNull();
  expect(checkbox("0820").checked).toBe(true);
  if (it) await ask("Annulla");
  else await user.click(screen.getByText("Undo edit"));
  await waitFor(() => expect(checkbox("0713").checked).toBe(true));
  expect(checkbox("0602").checked).toBe(false);
  expect(checkbox("0820").checked).toBe(true);
  expect(screen.getByText(goal)).toBeTruthy();
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
}, 12000);

test.each(["en", "it"] as const)("Browse, select, match names locally, keep last valid view and prepare only in %s", async locale => {
  const { ask, calls, user } = workspace(locale);
  const it = locale === "it";
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "Mostra tutto da WhatsApp nel 2026" : "Show everything from WhatsApp in 2026");
  const photo = await screen.findByLabelText<HTMLInputElement>(/IMG-20260104/);
  expect(photo.checked).toBe(false);
  expect(screen.getByLabelText<HTMLInputElement>(/VID-20260104/).checked).toBe(false);
  expect(calls).not.toContain("edit_selection");
  await ask(it ? "Seleziona solo le foto" : "Select only the photos");
  await waitFor(() => expect(screen.getByLabelText<HTMLInputElement>(/IMG-20260104/).checked).toBe(true));
  expect(screen.queryByLabelText(/VID-20260104/)).toBeNull();
  await ask(it ? "Mostra i video con Mare nel nome" : "Show videos with Mare in the name");
  await screen.findByLabelText(/Barca_MARE/);
  expect(screen.getByLabelText(/Mare.mp4/)).toBeTruthy();
  await ask(it ? "Mostra i video con nome esatto Mare" : "Show videos named exactly Mare");
  await screen.findByLabelText(/Mare.mp4/);
  expect(screen.queryByLabelText(/Barca_MARE/)).toBeNull();
  const exact = screen.getByLabelText<HTMLInputElement>(it ? "Nome esatto" : "Exact name");
  const disclosure = exact.closest("details")!;
  expect(disclosure.open).toBe(false);
  await user.click(disclosure.querySelector("summary")!);
  expect(disclosure.open).toBe(true);
  await user.click(screen.getByRole("button", { name: it ? "Nome file" : "File name" }));
  expect(exact.checked).toBe(true);
  await user.click(exact);
  await user.click(screen.getByText(it ? "Applica filtri" : "Apply filters"));
  await screen.findByLabelText(/Barca_MARE/);
  await ask(it ? "Trova video che mostrano il mare" : "Find videos showing the sea");
  expect(screen.getByRole("alert").textContent).toMatch(/No media|Nessun contenuto/);
  await ask(it ? "E ora?" : "What next?");
  expect(screen.getByRole("alert").textContent).toContain(it ? "Mostrami i 5 video più grandi" : "Show the 5 largest videos");
  expect(screen.getByLabelText(/Barca_MARE/)).toBeTruthy();
  await ask(it ? "Seleziona tutti gli screenshot e cancellali dal telefono?" : "Select all screenshots and delete them");
  await screen.findByText(it ? "Rivedi eliminazione" : "Review deletion");
  expect(screen.getByLabelText<HTMLInputElement>(/Example.png/).checked).toBe(true);
  expect(calls.filter(command => /delete|trash|transfer_run/.test(command))).toEqual([]);
}, 12000);

test.each(["phone", "manual"])("discard a delayed proposal after a %s change", async change => {
  let reply!: (result: unknown) => void;
  const delayed = new Promise(resolve => { reply = resolve; });
  const { user, ask } = workspace("en", () => delayed);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all screenshots");
  await waitFor(() => expect(screen.getByLabelText<HTMLInputElement>(/Example.png/).checked).toBe(true));
  await user.click(screen.getByRole("button", { name: "Copy" }));
  expect(await screen.findByText("Review screenshots separately")).toBeTruthy();
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await ask("Show videos larger than 5 bytes");
  expect(screen.getByText(/Waiting for a response/)).toBeTruthy();
  if (change === "phone") {
    await user.selectOptions(screen.getByLabelText("Choose phone"), "FAKE456");
    await screen.findByText("FAKE456", { selector: "strong" });
  } else {
    await user.click(screen.getByLabelText(/Example.png/));
  }
  await act(async () => reply({ provider: "codex", billing: "plan", status: "proposed",
    proposal: { action: "navigate", view: "storage" } }));
  if (change === "phone") {
    expect(screen.getByRole("heading", { name: "Overview" })).toBeTruthy();
    expect(screen.queryByText("Select all screenshots")).toBeNull();
    expect(screen.queryByDisplayValue(/Show videos larger/)).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  } else {
    expect(screen.getByRole("alert").textContent).toMatch(/view has changed/);
    expect(screen.getByLabelText<HTMLInputElement>(/Example.png/).checked).toBe(false);
  }
}, 10000);

test.each(["en", "it"] as const)("refine a 20 GB goal locally without approving an operation in %s", async locale => {
  const { ask, user, calls } = workspace(locale, undefined, "space-goal");
  const it = locale === "it";
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "Libera 20 GB senza toccare foto o video dal 2024 in poi" :
    "Free 20 GB without touching photos or videos from 2024 onward");
  expect(await screen.findByText(/(Estimated recovery|Recupero stimato) · 20[.,]4 GB/)).toBeTruthy();
  expect(screen.queryByLabelText(/VID_2024|VID_unknown|IMG_2022/)).toBeNull();
  const review = screen.getByRole<HTMLButtonElement>("button", { name: it ? "Rivedi spostamento" : "Review move" });
  expect(review.disabled).toBe(true);
  await ask(it ? "Escludi il 2023" : "Exclude 2023");
  expect(await screen.findByText(/(Shortfall|Mancano) · 12[.,]5 GB/)).toBeTruthy();
  expect(screen.getByText(/(Estimated recovery|Recupero stimato) · 7[.,]5 GB/)).toBeTruthy();
  await user.click(screen.getByRole("button", { name: it ? "Copia" : "Copy" }));
  expect(await screen.findByText(/(Estimated recovery|Recupero stimato) · 0 B/)).toBeTruthy();
  await user.click(screen.getByRole("button", { name: it ? "Sposta" : "Move" }));
  await user.click(screen.getByLabelText(/VID_20220102/));
  expect(await screen.findByText(/(Shortfall|Mancano) · 15[.,]0 GB/)).toBeTruthy();
  const amount = screen.getByLabelText(it ? "Obiettivo di spazio (GB)" : "Space target (GB)");
  await user.clear(amount);
  await user.type(amount, it ? "7,5" : "7.5");
  expect(await screen.findByText(/(Shortfall|Mancano) · 2[.,]5 GB/)).toBeTruthy();
  await ask(it ? "Libera 10 GB" : "Free 10 GB");
  expect(await screen.findByText(/(Shortfall|Mancano) · 5[.,]0 GB/)).toBeTruthy();
  expect(screen.getByLabelText<HTMLInputElement>(/VID_20220102/).checked).toBe(false);
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
}, 15000);

test.each(["en", "it"] as const)("review overlapping photos with separate consent in %s", async locale => {
  const { ask, user, calls } = workspace(locale, undefined, "combined");
  const it = locale === "it";
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "Sposta le foto del 2023 sul NAS e cancella gli screenshot dello stesso anno" :
    "Move 2023 photos to the NAS and delete that year's screenshots");
  const conflict = (day: number) => screen.findByRole<HTMLSelectElement>("combobox",
    { name: new RegExp("Screenshot_2023010" + day) });
  const button = (name: string) => screen.findByRole<HTMLButtonElement>("button", { name });
  const review = it ? "Rivedi operazioni" : "Review operations";
  const media = it ? /Approvo la rimozione/ : /I approve removal/;
  const approve = () => screen.findByRole<HTMLInputElement>("checkbox", { name: media });
  await conflict(2);
  expect(screen.queryByLabelText(/IMG_20240104/)).toBeNull();
  expect(screen.getByText(/3 file.*(Estimated recovery|Spazio recuperabile stimato).*18 B/)).toBeTruthy();
  await user.selectOptions(await conflict(2), "trash");
  expect((await button(review)).disabled).toBe(true);
  await user.selectOptions(await conflict(3), "skip");
  expect(await screen.findByText(/2 file.*12 B/)).toBeTruthy();
  await user.click(await button(it ? "Scegli cartella" : "Choose folder"));
  await user.click(await button(review));
  await user.click(await approve());
  await user.click(await button(it ? "Modifica le scelte" : "Change choices"));
  expect((await conflict(2)).value).toBe("trash");
  await user.selectOptions(await conflict(3), "transfer");
  expect(await screen.findByText(/3 file.*(Estimated recovery|Spazio recuperabile stimato).*18 B/)).toBeTruthy();
  await user.click(await button(review));
  expect((await approve()).checked).toBe(false);
  await user.click(await approve());
  const confirmTrash = it ? "Sposta nel cestino locale" : "Move to local trash";
  expect(calls).not.toContain("delete_run");
  expect(calls).not.toContain("transfer_run");
  if (it) {
    await user.click(await button("Salta · Sposta"));
    expect(calls).not.toContain("transfer_run");
  } else {
    await user.click(await button("Confirm move"));
    expect(calls.filter(action => action === "transfer_run")).toHaveLength(1);
    expect(calls).toContain("recheck_step");
    expect(readFileSync(resolve(home!, "NAS/2023/01/IMG_20230101.jpg"), "utf8")).toBe("picture");
  }
  expect(calls).not.toContain("delete_run");
  expect((await button(confirmTrash)).disabled).toBe(true);
  await user.click(await approve());
  await user.click(await button(confirmTrash));
  expect(await screen.findByText(it ? /Nel cestino$/ : /In trash$/)).toBeTruthy();
  expect(screen.getByText(/(Overall measured change|Variazione complessiva misurata) · 0 B/)).toBeTruthy();
  expect(calls.filter(action => action === "delete_run")).toHaveLength(1);
}, 30000);

test("largest videos in Italian on the English Files screen", async () => {
  let finishScan!: () => void;
  let finishFilter!: () => void;
  const { ask, calls } = workspace("en", undefined, "space-goal", {
    scan: new Promise<void>(resolve => { finishScan = resolve; }),
    filter: new Promise<void>(resolve => { finishFilter = resolve; }),
  });
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("mostrami i 5 video più grandi");
  expect(screen.getByText("Scanning the phone…").closest('[role="status"]')).toBeTruthy();
  expect(screen.queryByText("0 files · 0 B")).toBeNull();
  await act(async () => finishScan());
  await waitFor(() => expect(calls).toContain("filter_files"));
  expect(screen.getByText("Finding the largest videos…")).toBeTruthy();
  expect(screen.getByText("11 files scanned")).toBeTruthy();
  expect(screen.queryByText("No files found")).toBeNull();
  expect(screen.queryByText("0 files · 0 B")).toBeNull();
  await act(async () => finishFilter());
  expect(screen.queryByRole("alert")?.textContent).toBeUndefined();
  const names = () => Array.from(document.querySelectorAll(".file-entry strong"), entry => entry.textContent);
  await waitFor(() => expect(names()).toEqual([
    "VID_unknown.mp4", "VID_20240101.mp4", "VID_20240102.mp4", "VID_20240103.mp4", "VID_20230101.mp4",
  ]));
  expect(screen.queryByText("Finding the largest videos…")).toBeNull();
  expect(screen.queryByText("11 files scanned")).toBeNull();
  expect(screen.getByLabelText("Active filters").textContent).toContain("Largest files · 5");
  expect(calls).not.toContain("edit_selection");
});

test("cancelling the scan ends progress and ignores late video results", async () => {
  let finishScan!: () => void;
  const { ask, calls, user } = workspace("it", undefined, "space-goal", {
    scan: new Promise<void>(resolve => { finishScan = resolve; }),
  });
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("mostrami i 5 video più grandi");
  expect(screen.getByText("Scansione del telefono…")).toBeTruthy();
  await user.click(screen.getByText("Annulla scansione"));
  await act(async () => finishScan());
  expect(screen.getByText(/Scansione annullata/)).toBeTruthy();
  expect(screen.queryByText("Scansione del telefono…")).toBeNull();
  expect(screen.queryByText("Nessun file trovato")).toBeNull();
  expect(calls).not.toContain("filter_files");
  expect(document.querySelector(".file-entry")).toBeNull();
});

test("latest photos replace largest videos without another scan or selection", async () => {
  const { ask, calls, user } = workspace("en", undefined, "ranking");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("mostrami i 5 video più grandi");
  await screen.findByLabelText(/VID_unknown.mp4/);
  const names = () => Array.from(document.querySelectorAll(".file-entry strong"), entry => entry.textContent);
  expect(names()).toHaveLength(5);
  await ask("mostrami le ultime 5 foto");
  expect(screen.queryByRole("alert")?.textContent).toBeUndefined();
  await waitFor(() => expect(names()).toEqual([
    "photo_0.jpg", "photo_1.jpg", "IMG_20261220.jpg", "IMG_20261219.jpg", "IMG_20261218.jpg",
  ]));
  expect(screen.getByLabelText("Active filters").textContent).not.toContain("Largest");
  await user.click(screen.getByText("Filters"));
  expect(screen.getByLabelText<HTMLSelectElement>("Show").value).toBe("latest");
  const count = screen.getByLabelText("How many");
  await user.clear(count);
  await user.type(count, "2");
  await user.click(screen.getByText("Apply filters"));
  await waitFor(() => expect(names()).toEqual(["photo_0.jpg", "photo_1.jpg"]));
  expect(screen.queryByText("mostrami le ultime 5 foto")).toBeNull();
  await user.click(screen.getByText("Clear filters"));
  expect(names()).toHaveLength(17);
  expect(calls.filter(action => action === "scan_files")).toHaveLength(1);
  expect(calls).not.toContain("edit_selection");
});
