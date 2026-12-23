// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { delimiter, resolve } from "node:path";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, renameSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { afterEach, describe, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { fileAnswer } from "../src/fileTotals";
import * as bridge from "../src/assistantBridge";
import type { Channel } from "@tauri-apps/api/core";
import App from "../src/App";
import { OperatorSession } from "../src/OperatorSession";
import type { ScanEvent } from "../src/useFileScan";

let home: string | undefined;
let session: string | undefined;
afterEach(() => {
  if (home) rmSync(home, { recursive: true, force: true });
  home = undefined;
  session = undefined;
  cleanup();
  clearMocks();
  vi.unstubAllGlobals();
});

const plugin = resolve("../plugins/mobile-optimizer");
function cli(args: string[], input?: unknown, scan = "goals") {
  return execFileSync("python3", [resolve(plugin, "scripts/mobile_optimizer.py"), "--json", ...args], {
    input: JSON.stringify(input), encoding: "utf8", stdio: "pipe",
    env: { ...process.env, MOBILE_OPTIMIZER_HOME: home, MOBILE_OPTIMIZER_SESSION: session,
      FAKE_ADB_STATE: "pair", FAKE_SCAN: scan,
      PATH: resolve(plugin, "tests/fixtures/bridge") + delimiter + process.env.PATH },
  });
}

function workspace(locale: "it" | "en", online?: (request: unknown) => Promise<unknown>, scan = "goals", delay?: { dark?: boolean; investigation?: Promise<unknown>; scan?: Promise<void>; filter?: Promise<void>; selection?: Promise<void>; history?: Promise<void>; preview?: Promise<void>; storage?: "pending" | "failed"; free?: number }) {
  vi.stubGlobal("localStorage", { getItem: (key: string) => key === "locale" ? locale : null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: !!delay?.dark, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const calls: string[] = [];
  const operator = scan === "customers";
  const history = scan === "history" || scan === "calendar" || scan === "structured";
  if (operator) scan = "combined";
  let attached = "FAKE123";
  let videoModified = false;
  // Every proposal can consult this phone's local phrase catalog.
  home = mkdtempSync(resolve(tmpdir(), "optimizer-goals-"));
  if (scan === "combined" || scan === "references" || scan === "camera-copy" || history) {
    mkdirSync(resolve(home, "NAS"));
  }
  mockIPC((command, args) => {
    if (command === "codex_status") return { status: "disconnected" };
    calls.push(command);
    if (command === "storage_report" && delay?.storage) {
      return delay.storage === "failed" ? Promise.reject(new Error("storage")) : new Promise(() => {});
    }
    if (command === "operator_session") {
      const { action } = args as { action: string };
      const state = JSON.parse(cli(["operator", action, "--confirm"])).data;
      session = state.session;
      if (action === "end") attached = "FAKE456";
      return state.mode;
    }
    const { request, events, serial = attached, edit } = args as {
      request: { action: string; online: boolean }; events: Channel<ScanEvent>; serial: string; edit: unknown };
    if (command === "connection") return {
      status: "ready", phone: { serial, model: operator ? "Test Phone" : serial, android: "15", battery: 95, free: delay?.free ?? 500, total: 1000 },
      devices: ["FAKE123", "FAKE456"].map(serial => ({ serial, state: "device" })),
    };
    if (command === "conversation" && history) {
      const { action, id, question, answer, view } = request as typeof request & {
        id?: string; question?: string; answer?: string; view?: unknown;
      };
      const flags = id ? ["--id", id] : [];
      if (action === "append") flags.push("--confirm");
      return JSON.parse(cli(["--serial", serial, "conversations", action, ...flags],
        action === "append" ? { question, answer, view } : undefined)).data;
    }
    if (command === "conversation") return { history: false, conversations: [], id: null, turns: [] };
    if (command === "space_plan") {
      const mode = (edit as { plan_id?: string }).plan_id ? "edit" : "scan";
      return JSON.parse(cli(["--serial", serial, "space", mode], edit, scan)).data;
    }
    if (command === "app_inventory" && scan === "help") {
      return JSON.parse(cli(["--serial", serial, "apps", "list", "--unused-days", "0"], undefined, "apps")).data;
    }
    if (command === "cleanup_plan" && scan === "help") {
      return { serial, measured_at: new Date().toISOString(), plan_id: "current", coverage: "complete", groups: [
        { id: "app-caches", action: "trim-caches", title: "App caches", handling: "regenerable", count: null, bytes: 42, note: "Estimate" },
      ] };
    }
    if (command === "diagnostic_history" && scan === "help") {
      return { samples: [], date_from: "2026-03-01", date_to: "2026-03-07", retention_days: 90 };
    }
    if (command === "ask_history" && (scan === "help" || scan === "space-goal" || history)) {
      const { question, connected, id, views } = args as { question: string; connected: boolean; id?: string; views?: unknown };
      const flags = connected ? ["--connected"] : [];
      if (id) flags.push("--id", id);
      const reply = JSON.parse(cli(["--serial", serial, "conversations", "ask", ...flags], { question, views })).data;
      return delay?.history?.then(() => reply) ?? reply;
    }
    if (command === "ask_history") return delay?.history?.then(() => ({ status: "unhandled" })) ?? { status: "unhandled" };
    if (command === "cancel_assistant") return;
    if (command === "assistant_phrases") {
      const flags = ["list", "review"].includes(request.action) ? [] : ["--confirm"];
      const { professional } = args as { professional: boolean };
      return JSON.parse(cli(["--serial", serial, "assistant", "phrases", ...flags],
        { ...request, scope: professional ? "professional" : undefined })).data;
    }
    if (command === "assistant_request") {
      if (request.action === "connect") {
        const { provider, billing } = args as { provider: string; billing: string };
        return { provider, billing, status: "connected" };
      }
      if (request.action === "candidate") {
        const { serial, candidate, question } = request as typeof request & {
          serial: string; candidate: string; question: string;
        };
        expect((args as { apiKey: string | null }).apiKey).toBeNull();
        return JSON.parse(cli(["--serial", serial, "assistant", "propose"],
          { question, candidate: JSON.parse(candidate) }, scan)).data;
      }
      if (delay?.investigation && !request.online) return delay.investigation;
      if (request.online && online) return online(request);
      return JSON.parse(cli(["assistant", "propose"], request)).data;
    }
    if (command === "scan_files") {
      if (scan === "offline") {
        events.onmessage({ event: "final", data: {
          serial, status: "failed", error: "offline", sources: [], gaps: [], count: 0, bytes: 0,
        } });
        return 1;
      }
      const stream = cli(["--serial", serial, "files", "scan", "--stream"], undefined, ["help", "history"].includes(scan) ? "goals" : scan);
      const publish = () => stream.trimEnd().split("\n").forEach(line => {
        const event: ScanEvent = JSON.parse(line);
        if (videoModified && event.event === "batch") {
          for (const file of event.data.files) if (file.path.endsWith("Mare.mp4")) file.modified++;
        }
        events.onmessage(event);
      });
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
      const filter = () => JSON.parse(cli(["--serial", serial, "files", "filter"], args)).data;
      return delay?.filter ? delay.filter.then(filter) : filter();
    }
    if (command === "storage_suggestions") {
      return JSON.parse(cli(["--serial", serial, "storage", "--suggestions"])).data;
    }
    if (command === "edit_selection") {
      const select = () => JSON.parse(cli(["files", "select"], edit)).data;
      return delay?.selection ? delay.selection.then(select) : select();
    }
    if (scan === "combined" || scan === "references" || scan === "camera-copy" || scan === "calendar") {
      const { selection, choices, mode, alias, destination, plan, confirm, allowMedia, afterTransfer, resume } = args as {
        selection?: unknown; choices?: unknown; mode: string; alias?: string; destination?: string;
        plan: string; confirm?: boolean; allowMedia?: boolean; afterTransfer?: string; resume?: boolean;
      };
      const run = (args: string[], input?: unknown) =>
        JSON.parse(cli(["--serial", serial, ...args], input, scan)).data;
      if (command === "combine_files") return run(["files", "combine", "--mode", mode, "--delete-category", "screenshot"], { selection, choices });
      if (command === "choose_folder") return resolve(home!, "NAS");
      if (command === "named_destinations") {
        const { change } = args as { change?: { name: string; folder: string; template?: string; kind?: string } };
        return run(["transfer", "aliases", ...(change ?
          ["--register", change.name, "--dest", change.folder, ...(change.kind ? ["--kind", change.kind] : []),
            ...(change.template ? ["--template", change.template] : []), "--confirm"] : [])]);
      }
      if (command === "transfer_plan") {
        const target = alias ? ["--alias", alias] : destination ? ["--dest", destination] : [];
        const { label, kind } = args as { label?: string; kind?: string };
        if (kind) target.push("--kind", kind);
        if (label) target.push("--label", label);
        const result = run(["transfer", "plan", "--mode", mode, ...target], selection);
        return delay?.preview ? delay.preview.then(() => result) : result;
      }
      if (command === "delete_plan") return run(["delete", "plan", ...(afterTransfer ? ["--after-transfer", afterTransfer] : [])], selection);
      if (command === "review_resume") return run(["transfer", "resume", "--mode", mode, "--plan", plan]);
      if (command === "recheck_step" || command === "transfer_run" || command === "delete_run") {
        const action = mode === "trash" ? ["delete", "run"] : ["transfer", resume ? "resume" : "run", "--mode", mode];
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
  render(operator ? <OperatorSession><App /></OperatorSession> : <App />);
  async function ask(question: string) {
    const field = screen.getByRole("textbox", { name: /Show files|Mostra file/ });
    await user.clear(field);
    await user.type(field, question + "{Enter}");
  }
  return { user, ask, calls, modifyVideo: () => { videoModified = true; }, changeFiles: (mode: string) => { scan = mode; } };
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
  expect(calls.filter(command => /delete|trash|transfer_run/.test(command))).toEqual(["delete_plan"]);
}, 12000);

test.each(["phone", "manual", "operation"])("discard a delayed proposal after a %s change", async change => {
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
  } else if (change === "operation") {
    await user.click(screen.getByRole("button", { name: "Move" }));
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
    expect(screen.getByLabelText<HTMLInputElement>(/Example.png/).checked).toBe(change === "operation");
    if (change === "operation") expect(screen.getByText("Review move")).toBeTruthy();
  }
}, 10000);

test.each(["en", "it"] as const)("phone investigation shows only measured proposals before a separate file review in %s", async locale => {
  const { ask, user, calls } = workspace(locale, undefined, "help");
  const it = locale === "en"; // The reply follows the question, even with opposite controls.
  await screen.findByText("FAKE123", { selector: "strong" });
  const slow = it ? "Il telefono è lento, cosa posso fare?" : "My phone is slow, what can I do?";
  await ask(slow);
  const card = await screen.findByRole("region", { name: it ? "Controlli sul telefono" : "Phone checks" });
  expect(card.textContent).toContain("CPU · top · 2 s");
  expect(card.textContent).toContain(it ? "10.0% in uso" : "10.0% busy");
  expect(card.textContent).toContain(it ? "Temperatura batteria · Non disponibile" : "Battery temperature · Unavailable");
  expect(card.textContent).toContain("123.4 GB");
  await user.click(screen.getByText(it ? "Modifica la richiesta" : "Edit request"));
  expect(screen.getByDisplayValue(slow)).toBeTruthy();
  await ask(it ? "Aiutami a liberare 20 GB solo dai file senza perdere fotografie" : "Help me free 20 GB from files only without losing photos");
  const proposal = await screen.findByRole("region", { name: it ? "Stima dello spazio recuperabile" : "Estimated space recovery" });
  expect(proposal.textContent).toContain("30 B");
  expect(proposal.textContent).toContain("21474836450 B");
  expect(calls).not.toContain("scan_files");
  await user.click(screen.getByText(it ? "Rivedi e modifica i file proposti" : "Review and adjust proposed files"));
  expect((await screen.findByLabelText<HTMLInputElement>(/Mare.mp4/)).checked).toBe(false);
  expect(screen.queryByLabelText(/IMG_|Example.png/)).toBeNull();
  expect(calls.filter(action => action === "assistant_request")).toHaveLength(2);
  expect(calls.filter(action => /edit_selection|delete_|transfer_plan|transfer_run/.test(action))).toEqual([]);
}, 12000);

test("phone investigation announces local checks and Stop discards late results", async () => {
  let release!: (reply: unknown) => void;
  const pending = new Promise(resolve => { release = resolve; });
  const { ask, calls, user } = workspace("en", undefined, "help", { investigation: pending });
  await screen.findByText("FAKE123", { selector: "strong" });
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await ask("My phone is slow");
  await screen.findByText("Checking the phone locally…");
  await user.click(screen.getByRole("button", { name: "Stop request" }));
  await act(async () => release({ status: "investigated", provider: "codex", billing: "plan",
    budget: { calls: 0 }, answer: "Late measurements", investigation: { kind: "slowness", checks: {} } }));
  expect(calls).toContain("cancel_assistant");
  expect(screen.queryByText("Late measurements")).toBeNull();
  expect(screen.getByRole("alert").textContent).toContain("Request stopped");
});

test("phone investigation rechecks exact identities and keeps the view when a file changed", async () => {
  const { ask, user, calls, modifyVideo } = workspace("en", undefined, "history");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Show screenshots");
  await screen.findByLabelText(/Example.png/);
  await ask("Free 20 GB from files only without losing photos");
  modifyVideo();
  await user.click(await screen.findByText("Review and adjust proposed files"));
  await screen.findByText(/can’t verify those exact files/);
  expect(screen.getByLabelText(/Example.png/)).toBeTruthy();
  expect(calls.filter(action => action === "scan_files")).toHaveLength(2);
  expect(calls.filter(action => /edit_selection|delete_|transfer_plan|transfer_run/.test(action))).toEqual([]);
}, 12000);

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

function registerNAS() {
  const archive = realpathSync(resolve(home!, "NAS"));
  cli(["--serial", "FAKE123", "transfer", "aliases", "--register", "NAS", "--dest", archive, "--confirm"]);
  return archive;
}

// Measure the rendered request status, excluding typing, setup and subsequent
// navigation. The details table is already in the DOM even while collapsed.
function measureRequest(expectedCalls = "0", expectedTokens = "0") {
  const form = document.querySelector("form.goal")!;
  const status = form.querySelector('[role="status"]')!;
  let started: number | undefined;
  let feedback: number | undefined;
  let clicks = 0;
  const count = () => { clicks++; };
  const observer = new MutationObserver(() => {
    if (started !== undefined && status.textContent && feedback === undefined) {
      feedback = performance.now() - started;
    }
  });
  form.addEventListener("submit", () => {
    started = performance.now();
    observer.observe(status, { childList: true, subtree: true, characterData: true });
    document.addEventListener("click", count, true);
  }, { capture: true, once: true });
  return () => {
    observer.disconnect();
    document.removeEventListener("click", count, true);
    expect(feedback).toBeDefined();
    const calls = screen.getByText(/^(Model calls|Chiamate al modello)$/).nextElementSibling!.textContent;
    const tokens = screen.getByText(/^(Total tokens|Token totali)$/).nextElementSibling!.textContent;
    expect([calls, tokens]).toEqual([expectedCalls, expectedTokens]);
    return { feedbackMs: Math.round(feedback!), clicks, calls, tokens };
  };
}

test("teach a new phrase explicitly, then rescan offline and review a new NAS plan", async () => {
  const online = vi.fn();
  const { ask, calls, user, changeFiles } = workspace("en", online, "combined");
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  const meaning = "Copy camera photos to the NAS";
  await ask(meaning);
  expect((await screen.findByText("Copy 2 files")).closest(".transfer-actions")!.textContent).toContain("IMG_20240104.jpg");
  expect(calls).not.toContain("assistant_phrases");
  await user.click(screen.getByText("History off"));
  await user.click(screen.getByText("Saved phrases"));
  const field = screen.getByLabelText<HTMLInputElement>("Phrase");
  await waitFor(() => expect(field.disabled || field.matches(":disabled")).toBe(false));
  expect(screen.getByLabelText<HTMLInputElement>("Meaning").value).toBe(meaning);
  await user.clear(field);
  const phrase = "portami gli scatti in archivio";
  await user.type(field, phrase);
  await user.click(screen.getByText("Review meaning"));
  await screen.findByText(/Prepare copy · Camera photos · NAS/);
  expect(screen.queryByText("Remember phrase")).toBeNull();
  expect(readdirSync(home!)).not.toContain("phrases");
  await user.click(screen.getByText("This is what I mean"));
  await user.click(screen.getByText("Remember phrase"));
  await screen.findByText("… gli scatti in archivio");
  await user.click(screen.getByRole("button", { name: "Disable" }));
  await user.click(await screen.findByRole("button", { name: "Enable" }));
  await screen.findByRole("button", { name: "Disable" });
  await user.click(screen.getByText("History off"));
  changeFiles("references");
  const finish = measureRequest();
  await ask(phrase);
  await user.click(await screen.findByText("Sostituisci piano"));
  await waitFor(() => expect(calls.filter(action => action === "transfer_plan")).toHaveLength(2));
  const latest = (await screen.findByText("Copy 7 files")).closest(".transfer-actions")!;
  const metrics = finish();
  expect(metrics.clicks).toBe(1);
  console.info("Learned phrase review", metrics);
  expect(latest.textContent).toContain("IMG_20240501.jpg");
  expect(latest.textContent).not.toContain("IMG_20240104.jpg");
  expect(calls.filter(action => action === "scan_files")).toHaveLength(2);
  expect(online).not.toHaveBeenCalled();
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(archive)).toEqual([]);
  await user.click(screen.getByText("History off"));
  await user.click(screen.getByText("Temporary chat"));
  await user.click(screen.getByText("Temporary chat"));
  expect(screen.queryByText("Saved phrases")).toBeNull();
}, 25000);

test.each(["it", "en"] as const)("one confirmation moves exactly the requested photos to the NAS in %s", async locale => {
  const online = vi.fn();
  const { ask, calls, user } = workspace(locale, online, "combined", { dark: locale === "it" });
  const archive = registerNAS();
  const it = locale === "it";
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "spostami tutte le foto sulla nas" : "Move all 2024 photos to the NAS");
  const confirm = await screen.findByRole("button", { name: it ? "Sposta 2 file" : "Move 1 file" });
  const review = confirm.closest(".transfer-actions")!;
  const route = review.querySelector(".review-route")!;
  expect(route.textContent).toContain("FAKE123 · /sdcard/DCIM/Camera/");
  expect(route.textContent).toContain("NAS · " + archive);
  if (!it) expect(route.textContent).toContain("/2024/01/");
  expect(review.textContent).toContain(it ? "2 file · 12 B" : "1 file · 5 B");
  expect(review.textContent).not.toMatch(/File esclusi|Omitted|Manually excluded|Esclusi manualmente/);
  expect(review.querySelectorAll("button.primary")).toHaveLength(1);
  expect(review.textContent).toContain(it ? "dopo la verifica della copia" : "after verifying its copy");
  expect(review.querySelectorAll("li")).toHaveLength(it ? 2 : 1);
  expect(review.textContent).not.toContain("Screenshot_");
  expect(review.textContent).toContain("IMG_20240104.jpg");
  expect(screen.getByRole("button", { name: it ? "Modifica" : "Edit" })).toBeTruthy();
  expect(calls.filter(action => action === "transfer_plan")).toHaveLength(1);
  expect(calls).not.toContain("transfer_destination");
  expect(calls).not.toContain("choose_folder");
  expect(online).not.toHaveBeenCalled();
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(archive)).toEqual([]);
  await user.click(confirm);
  await screen.findByText(it ? "Variazione misurata · 0 B" : "Measured change · 0 B");
  expect(screen.getAllByText(it ? "Rimosso dal telefono" : "Removed from phone")).toHaveLength(it ? 2 : 1);
  expect(calls.filter(action => action === "transfer_run")).toHaveLength(1);
  expect(calls).not.toContain("delete_run");
  expect(readFileSync(resolve(archive, "2024/01/IMG_20240104.jpg"), "utf8")).toBe("newer");
  expect(readdirSync(archive).sort()).toEqual(it ? ["2023", "2024"] : ["2024"]);
}, 25000);

test("a shortcut taught in Settings reviews fresh files for a second customer without approving a copy", async () => {
  const online = vi.fn();
  const { ask, calls, user, changeFiles } = workspace("en", online, "customers");
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  await screen.findByRole("heading", { name: "Test Phone" });
  await click("Settings");
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Test Phone" });
  const archive = registerNAS();
  await click("Settings");
  await user.click(screen.getByText("Professional shortcuts"));
  const option = await screen.findByRole("option", { name: "routine backup" });
  await user.selectOptions(option.closest("select")!, "routine backup");
  await user.type(screen.getByLabelText("Meaning"), "Copy camera photos to the NAS");
  await click("Review meaning");
  expect(screen.queryByText("Save for all customers")).toBeNull();
  await user.click(await screen.findByText("This is what I mean"));
  await click("Save for all customers");
  await screen.findByText("Disable");
  expect(calls).not.toContain("scan_files");
  expect(calls).not.toContain("transfer_plan");
  await ask("routine backup");
  const preview = async (count: number) => (await screen.findByText(`Copy ${count} files`)).closest(".transfer-actions")!.textContent;
  expect(await preview(2)).toContain("IMG_20240104.jpg");
  await click("End session");
  changeFiles("references");
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Test Phone" });
  expect(screen.queryByText(/^Copy \d+ files?$/)).toBeNull();
  await ask("routine backup");
  const second = await preview(7);
  expect(second).toContain("IMG_20240501.jpg");
  expect(second).not.toContain("IMG_20240104.jpg");
  expect(calls.filter(action => action === "scan_files")).toHaveLength(2);
  expect(calls.filter(action => action === "transfer_plan")).toHaveLength(2);
  expect(online).not.toHaveBeenCalled();
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(archive)).toEqual([]);
}, 25000);

test("two same-model customers each archive with one Italian request and one click offline", async () => {
  const online = vi.fn(async () => { throw Error("offline"); });
  const { ask, calls, user } = workspace("it", online, "customers");
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  const root = realpathSync(resolve(home!, "NAS"));
  await screen.findByRole("heading", { name: "Test Phone" });
  await click("Impostazioni");
  const folders: string[] = [];
  for (const serial of ["FAKE123", "FAKE456"]) {
    await click("Avvia sessione cliente");
    await screen.findByRole("heading", { name: "Test Phone" });
    if (!folders.length) {
      await click("Impostazioni");
      await click("Destinazioni professionali");
      await user.type(await screen.findByLabelText("Nome destinazione"), "Laboratorio");
      await user.selectOptions(screen.getByLabelText("Tipo di destinazione"), "network");
      const template = screen.getByLabelText("Modello cartella");
      await user.click(template);
      await user.keyboard("{Home}Lab-");
      await click("Scegli cartella montata");
      await click("Registra destinazione");
      await screen.findByText("Lab-{date}_{device}_{session}");
      await click("Panoramica");
    }
    const start = calls.length;
    const finish = measureRequest();
    await ask("spostami tutte le foto sulla nas");
    const confirm = await screen.findByRole("button", { name: "Sposta 2 file" });
    const review = confirm.closest(".transfer-actions")!.textContent!;
    expect(review).toContain("Laboratorio");
    const name = review.match(/Lab-\d{4}-\d{2}-\d{2}_Test Phone_[a-f0-9]{16}/)![0];
    expect(review).toContain(serial);
    expect(review).toContain("Laboratorio · " + resolve(root, name));
    for (const earlier of folders) expect(review).not.toContain(earlier);
    expect(readdirSync(root)).toEqual(folders);
    expect(calls.slice(start)).not.toContain("transfer_run");
    await user.click(confirm);
    await screen.findByText("Variazione misurata · 0 B");
    const metrics = finish();
    expect(metrics.clicks).toBe(1);
    console.info("Customer archive", metrics);
    expect(screen.getAllByText("Rimosso dal telefono")).toHaveLength(2);
    expect(calls.slice(start).filter(c => c === "transfer_plan" || c === "transfer_run"))
      .toEqual(["transfer_plan", "transfer_run"]);
    expect(online).not.toHaveBeenCalled();
    folders.push(name);
    await click("Termina sessione");
  }
  expect(readdirSync(root).sort()).toEqual([...folders].sort());
  for (const [index, name] of folders.entries()) {
    const camera = resolve(root, name, "sdcard/DCIM/Camera");
    expect(readFileSync(resolve(camera, "IMG_20230101.jpg"), "utf8")).toBe(index ? "another" : "picture");
    expect(readFileSync(resolve(camera, "IMG_20240104.jpg"), "utf8")).toBe(index ? "other" : "newer");
  }
}, 45000);

test("editing the customer folder clears approval and a late collision requires another preview", async () => {
  const { ask, calls, user } = workspace("en", undefined, "customers");
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  await screen.findByRole("heading", { name: "Test Phone" });
  await click("Settings");
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Test Phone" });
  const root = registerNAS();
  await ask("Move all photos to the NAS");
  await screen.findByText("Move 2 files");
  await click("Edit");
  expect(screen.queryByText(/^Move \d+ files?$/)).toBeNull();
  const label = screen.getByLabelText<HTMLInputElement>("Device label for this folder");
  expect(label.value).toBe("Test Phone");
  await user.clear(label);
  await user.type(label, "Desk 2");
  await click("Review move");
  const updated = (await screen.findByText("Move 2 files")).closest(".transfer-actions")!;
  const folder = updated.textContent!.match(/\d{4}-\d{2}-\d{2}_Desk 2_[a-f0-9]{16}/)![0];
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(root)).toEqual([]);
  mkdirSync(resolve(root, folder));
  await click("Move 2 files");
  await screen.findByText(/Review again for a new available folder/);
  expect(screen.queryByText(/^Move \d+ files?$/)).toBeNull();
  await click("Review move");
  const next = (await screen.findByText("Move 2 files")).closest(".transfer-actions")!;
  expect(next.textContent).toContain(folder + "-2");
  expect(calls.filter(action => action === "transfer_run")).toHaveLength(1);
  expect(readdirSync(root)).toEqual([folder]);
  expect(readdirSync(resolve(root, folder))).toEqual([]);
}, 25000);

test("chat assent never runs a NAS plan and changing a criterion invalidates its review", async () => {
  const { ask, calls, user } = workspace("en", undefined, "combined");
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("sposta tutte le foto sul NAS");
  await screen.findByText("Move 2 files");
  await ask("yes");
  expect(calls).not.toContain("transfer_run");
  await user.click(screen.getByRole("button", { name: "Edit" }));
  expect(screen.queryByText(/^Move \d+ files?$/)).toBeNull();
  await user.click(screen.getByRole("button", { name: "Review move" }));
  await screen.findByText("Move 2 files");
  await user.click(screen.getByText("Filters"));
  await user.selectOptions(screen.getByLabelText("Category"), "video");
  expect(screen.queryByText(/^Move \d+ files?$/)).toBeNull();
  expect(calls.filter(action => action === "transfer_plan")).toHaveLength(2);
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(archive)).toEqual([]);
}, 15000);

test("stopping an automatic NAS review ignores its late preview", async () => {
  let release!: () => void;
  const { ask, calls, user } = workspace("en", undefined, "combined", {
    preview: new Promise<void>(resolve => { release = resolve; }),
  });
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Move all photos to the NAS");
  await waitFor(() => expect(calls).toContain("transfer_plan"));
  await user.click(screen.getByText("Stop request"));
  await act(async () => release());
  expect(screen.queryByText(/^Move \d+ files?$/)).toBeNull();
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(archive)).toEqual([]);
}, 15000);

test("manual exclusions require a subset choice before NAS review", async () => {
  const { ask, calls, user } = workspace("en", undefined, "combined");
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all photos");
  await user.click(await screen.findByLabelText(/IMG_20230101/));
  await screen.findByText("1 file selected");
  await ask("Move all photos to the NAS");
  expect((await screen.findByRole("alert")).textContent).toContain("manually excluded 1 file");
  expect(calls).not.toContain("transfer_plan");
  await user.click(screen.getByText("Review found files only"));
  const review = (await screen.findByText("Move 1 file")).closest(".transfer-actions")!;
  expect(review.textContent).toContain("Manually excluded · 1 file");
  expect(review.textContent).toContain("IMG_20240104.jpg");
  expect(review.textContent).not.toContain("IMG_20230101.jpg");
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(archive)).toEqual([]);
}, 12000);

test("a missing NAS name leaves an editable draft without falling back to a saved path", async () => {
  const { ask, calls } = workspace("en", undefined, "combined");
  cli(["--serial", "FAKE123", "transfer", "destination", "--remember", resolve(home!, "NAS"), "--confirm"]);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Move all photos to the NAS");
  await screen.findByText(/Check this name in Settings/);
  expect(screen.getByText("Destinations")).toBeTruthy();
  expect(screen.queryByText(/^Move \d+ files?$/)).toBeNull();
  expect(calls).not.toContain("transfer_destination");
  expect(calls).not.toContain("transfer_run");
});

test.each(["photos", "partial"])("ambiguous %s coverage requires a choice before NAS review", async scan => {
  const { ask, calls } = workspace("en", undefined, scan);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(scan === "photos" ? "Move all photos to the NAS" : "Move all videos to the NAS");
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain(scan === "photos" ? "uncertain date or type" : "permission denied");
  expect(alert.textContent).toContain("Review found files only");
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
});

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
  expect((await approve()).disabled).toBe(true);
  await user.click(await button(it ? "Modifica le scelte" : "Change choices"));
  expect((await conflict(2)).value).toBe("trash");
  await user.selectOptions(await conflict(3), "transfer");
  expect(await screen.findByText(/3 file.*(Estimated recovery|Spazio recuperabile stimato).*18 B/)).toBeTruthy();
  await user.click(await button(review));
  expect((await approve()).checked).toBe(false);
  expect((await approve()).disabled).toBe(true);
  const confirmTrash = it ? "Sposta nel cestino locale · 1 file" : "Move to local trash · 1 file";
  expect(calls).not.toContain("delete_run");
  expect(calls).not.toContain("transfer_run");
  if (it) {
    await user.click(await button("Salta · Sposta"));
    expect(calls).not.toContain("transfer_run");
  } else {
    await user.click(await button("Move 2 files"));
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

test("USB interruption blocks dependent deletion through resume review and fresh approvals", async () => {
  const { ask, calls, user } = workspace("en", undefined, "combined");
  await screen.findByText("FAKE123", { selector: "strong" });
  cli(["--serial", "FAKE123", "transfer", "aliases", "--register", "NAS", "--dest", resolve(home!, "NAS"), "--confirm"]);
  await ask("Move 2023 photos to the NAS and delete that year's screenshots");
  const button = (name: string) => screen.findByRole<HTMLButtonElement>("button", { name });
  const approve = () => screen.findByRole<HTMLInputElement>("checkbox", { name: /I approve removal/ });
  await user.selectOptions(await screen.findByLabelText("Apply to undecided screenshots"), "trash");
  await user.click(await button("Review operations"));
  expect((await approve()).disabled).toBe(true);
  vi.stubEnv("FAKE_TRANSFER_INTERRUPT", "yes");
  try { await user.click(await button("Move 1 file")); } finally { vi.unstubAllEnvs(); }
  await user.click(await button("Review interrupted transfer"));
  expect((await approve()).disabled).toBe(true);
  expect(calls).not.toContain("recheck_step");
  expect(calls).not.toContain("delete_run");
  expect(calls.filter(action => action === "transfer_run")).toHaveLength(1);
  await user.click(await button("Resume · Move 1 file"));
  expect(calls.filter(action => action === "transfer_run")).toHaveLength(2);
  expect(calls).toContain("recheck_step");
  expect((await button("Move to local trash · 2 files")).disabled).toBe(true);
  expect((await approve()).checked).toBe(false);
  expect(calls).not.toContain("delete_run");
  await user.click(await approve());
  await user.click(await button("Move to local trash · 2 files"));
  expect(calls.filter(action => action === "delete_run")).toHaveLength(1);
  expect(await screen.findAllByText(/In trash$/)).toHaveLength(2);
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

test.each(["it", "en"] as const)("keyboard comparison and manual layout stay local in %s", async locale => {
  const { ask, calls, user } = workspace(locale, undefined, "formats");
  const it = locale === "it";
  const compare = it ? "Confronta dimensioni" : "Compare sizes";
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "Show PDFs" : "Mostra i PDF");
  const button = await screen.findByRole("button", { name: compare });
  expect(screen.getByText(/2 PDF.*200/)).toBeTruthy();
  const mark = await screen.findByLabelText<HTMLInputElement>(/Trip\.PDF/);
  await user.click(mark);
  await waitFor(() => expect(mark.checked).toBe(true));
  const before = calls.length;
  button.focus();
  await user.keyboard("{Enter}");
  const bars = () => Array.from(document.querySelectorAll("meter"), bar => [bar.value, bar.max]);
  expect(bars()).toEqual([[120, 120], [80, 120]]);
  await user.tab();
  await user.tab();
  await user.tab();
  expect(document.activeElement).toBe(screen.getByLabelText(it ? "Griglia" : "Grid"));
  await user.keyboard(" ");
  expect(document.querySelector(".file-grid")).toBeTruthy();
  expect(mark.checked).toBe(true);
  expect(bars()).toHaveLength(2);
  expect(calls.slice(before)).not.toContain("assistant_request");
  expect(calls.slice(before)).not.toContain("edit_selection");
  await ask(it ? "Mostrami i 5 video più grandi" : "Show the 5 largest videos");
  await screen.findByLabelText(/VID_unknown.mp4/);
  expect(bars()).toHaveLength(0);
  expect(document.querySelector(".file-grid")).toBeTruthy();
  await user.click(screen.getByLabelText(it ? "Vista automatica" : "Automatic layout"));
  expect(document.querySelector(".file-grid")).toBeNull();
  await ask(it ? "Mostrami le ultime 5 foto" : "Show the latest 5 photos");
  await screen.findByLabelText(/IMG_20261220/);
  expect(document.querySelector(".file-grid")).toBeTruthy();
  expect(screen.queryByLabelText(compare)).toBeNull();
}, 12000);

test("latest photos give way to a local dated PDF list with editable extensions", async () => {
  const { ask, calls, user } = workspace("en", undefined, "formats");
  const entries = () => Array.from(document.querySelectorAll(".file-entry strong"), entry => entry.textContent);
  const request = () => document.querySelector(".file-request q")?.textContent;
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("mostrami i 5 video più grandi");
  await screen.findByLabelText(/VID_unknown.mp4/);
  expect(entries()).toEqual(["VID_unknown.mp4", "VID_20240101.mp4", "VID_20240102.mp4", "VID_20240103.mp4", "VID_20230101.mp4"]);
  expect(request()).toBe("mostrami i 5 video più grandi");
  expect(screen.getByLabelText("Active filters").textContent).toContain("Largest files · 5");
  await ask("mostrami le ultime 5 foto");
  await waitFor(() => expect(document.querySelectorAll(".file-grid .file-entry")).toHaveLength(5));
  expect(entries()).toEqual(["photo_0.jpg", "photo_1.jpg", "IMG_20261220.jpg", "IMG_20261219.jpg", "IMG_20261218.jpg"]);
  expect(request()).toBe("mostrami le ultime 5 foto");
  expect(screen.getByLabelText("Active filters").textContent).toContain("Most recent · 5");
  await ask("ci sono dei pdf?");
  await screen.findByText("2 files · 200 B");
  expect(request()).toBe("ci sono dei pdf?");
  expect(screen.getByLabelText("Active filters").textContent).toBe(".pdf");
  expect(screen.getByLabelText("List").getAttribute("aria-pressed")).toBe("true");
  expect(document.querySelector(".file-grid")).toBeNull();
  expect(document.querySelector(".file-entry small")?.textContent).toContain("2023");
  const ids = () => Array.from(document.querySelectorAll(".file-entry"), entry => entry.getAttribute("data-file-id"));
  const scan = (...extensions: string[]) => JSON.parse(cli([
    "--serial=FAKE123", "files", "scan", ...extensions.flatMap(value => ["--extension", value]),
  ], undefined, "formats")).data.files.map((file: { id: string }) => file.id);
  expect(ids()).toEqual(scan("pdf"));
  expect(screen.getAllByLabelText<HTMLInputElement>(/Select Trip\./).every(box => !box.checked)).toBe(true);
  await user.click(screen.getByText("Filters"));
  const field = screen.getByLabelText<HTMLInputElement>("File extensions");
  expect(field.value).toBe("pdf");
  await user.type(field, ", .PDF, GPX, zip");
  await user.click(screen.getByText("Apply filters"));
  await screen.findByText("4 files · 260 B");
  expect(ids()).toEqual(scan("pdf", "gpx", "zip"));
  await user.click(screen.getByText("Totals by extension"));
  expect(screen.getByText(".pdf · 2 · 200 B")).toBeTruthy();
  expect(screen.getByText(".gpx · 1 · 20 B")).toBeTruthy();
  expect(calls.filter(action => action === "scan_files")).toHaveLength(1);
  expect(calls).not.toContain("edit_selection");
}, 12000);

test.each(["it", "en"] as const)("frozen results, library reranking and explicit additions in %s", async locale => {
  const it = locale === "it";
  const { ask, user, calls } = workspace(locale, undefined, "refinement");
  const entries = () => Array.from(document.querySelectorAll(".file-entry strong"), entry => entry.textContent);
  const clips = (count: number, step = 1) => Array.from({ length: count }, (_, n) => "Film" + n * step + ".mp4");
  const excluded = () => screen.getByLabelText<HTMLInputElement>(/Film2\.mp4/);
  const selected = (count: number) => screen.findByText(count + (it ? " file selezionati" : " files selected"));
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "Mostrami i 10 video più grandi" : "Show the 10 largest videos");
  await waitFor(() => expect(entries()).toEqual(clips(10)));
  await selected(0);
  await ask(it ? "Seleziona tutto" : "Select all");
  await selected(10);
  expect(entries()).toEqual(clips(10));
  await user.click(excluded());
  await selected(9);
  await ask(it ? "Fra questi, solo WhatsApp" : "Only WhatsApp among these");
  await selected(4);
  expect(entries()).toEqual(clips(5, 2));
  expect(excluded().checked).toBe(false);
  expect(screen.getByText(it ? "Fra i risultati precedenti · 10" : "Within previous results · 10")).toBeTruthy();
  await ask(it ? "Annulla" : "Undo");
  await selected(9);
  expect(entries()).toEqual(clips(10));
  await ask(it ? "Solo WhatsApp" : "Only WhatsApp");
  await selected(4);
  expect(entries()).toEqual(clips(10, 2));
  expect(excluded().checked).toBe(false);
  expect(screen.getByLabelText<HTMLInputElement>(/Film18\.mp4/).checked).toBe(false);
  await ask(it ? "Aggiungi questi" : "Add these");
  await selected(9);
  expect(excluded().checked).toBe(false);
  expect(screen.getByLabelText<HTMLInputElement>(/Film18\.mp4/).checked).toBe(true);
  expect(calls.filter(action => action === "scan_files")).toHaveLength(1);
  expect(calls).not.toContain("delete_plan");
  expect(calls).not.toContain("transfer_plan");
}, 16000);

test("failed, unresolved and successful searches preserve, clear and undo marks at the right time", async () => {
  const delay: { filter?: Promise<void> } = {};
  const { ask, user } = workspace("en", undefined, "goals", delay);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all screenshots");
  const original = () => screen.getByLabelText<HTMLInputElement>(/Example\.png/);
  await screen.findByText("1 file selected");
  await ask("What next?");
  expect(screen.getByRole("alert")).toBeTruthy();
  expect(original().checked).toBe(true);
  let reject!: () => void;
  delay.filter = new Promise<void>((_, fail) => { reject = fail; });
  await ask("Show videos");
  await screen.findByText("Finding matching files…");
  await act(async () => reject());
  expect(screen.getByRole("alert").textContent).toContain("Check the filters");
  expect(screen.getByText("Previous results").parentElement?.textContent).toContain("Select all screenshots");
  expect(original().checked).toBe(true);
  delay.filter = undefined;
  await ask("Are there any PDFs?");
  await screen.findByText("No files found");
  expect(screen.queryByText("Previous results")).toBeNull();
  expect(screen.getByText("0 files selected")).toBeTruthy();
  await user.click(screen.getByText("Undo edit"));
  expect(original().checked).toBe(true);
  expect(document.querySelector(".file-request q")?.textContent).toBe("Select all screenshots");
}, 12000);

// The CLI checks each selected file before the review can offer approval.
function findTrashApproval() {
  return screen.findByLabelText<HTMLInputElement>(/I approve removal/, {}, { timeout: 5000 });
}

test("a complete deletion request opens local trash for review without approving it", async () => {
  const { ask, calls } = workspace("en", undefined, "combined");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Elimina tutti gli screenshot");
  await screen.findByText("2 files selected");
  await findTrashApproval();
  await ask("yes");
  expect((await findTrashApproval()).checked).toBe(false);
  expect(calls.filter(action => action.startsWith("delete_"))).toEqual(["delete_plan"]);
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Move to local trash · 2 files" }).disabled).toBe(true);
}, 15000);

test.each(["filter", "conversation"])("a %s change invalidates trash approval without changing marks", async change => {
  const { ask, calls, user } = workspace("en", undefined, "references");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Show videos");
  await screen.findByText(/^5 files · /);
  await ask("Cancella questi");
  await screen.findByText("5 files selected");
  const approval = await findTrashApproval();
  expect(approval.checked).toBe(false);
  await user.click(approval);
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Move to local trash · 5 files" }).disabled).toBe(false);
  if (change === "filter") {
    await user.click(screen.getByText("Filters"));
    await user.selectOptions(screen.getByLabelText("Category"), "photo");
  } else {
    await user.click(screen.getByRole("button", { name: "History off" }));
    await user.click(screen.getByText("New conversation"));
  }
  expect(screen.queryByText(/^Move to local trash/)).toBeNull();
  expect(screen.getByText("5 files selected")).toBeTruthy();
  await user.click(screen.getByText("Review deletion"));
  expect((await findTrashApproval()).checked).toBe(false);
  expect(calls.filter(action => action.startsWith("delete_"))).toEqual(["delete_plan", "delete_plan"]);
}, 15000);

test("a filter change discards a late combined review", async () => {
  let release!: () => void;
  const { ask, calls, user } = workspace("en", undefined, "combined", {
    preview: new Promise<void>(resolve => { release = resolve; }),
  });
  registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Move 2023 photos to the NAS and delete that year's screenshots");
  await user.selectOptions(await screen.findByLabelText("Apply to undecided screenshots"), "trash");
  await user.click(await screen.findByRole("button", { name: "Review operations" }));
  await waitFor(() => expect(calls).toContain("transfer_plan"));
  await user.click(screen.getByText("Filters"));
  await user.selectOptions(screen.getByLabelText("Category"), "video");
  await act(async () => release());
  expect(screen.queryByText(/^Move \d+ files?$/)).toBeNull();
  expect(screen.queryByLabelText(/I approve removal/)).toBeNull();
  expect(screen.getByText("Review operations")).toBeTruthy();
  expect(calls).not.toContain("delete_run");
  expect(calls).not.toContain("transfer_run");
}, 15000);

test("a replacement waits for consent and undo never restores approval", async () => {
  const { ask, user, calls } = workspace("en", undefined, "combined");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all screenshots");
  await user.click(await screen.findByRole("button", { name: "Delete" }));
  await user.click(await screen.findByRole("button", { name: "Review deletion" }));
  const approval = () => screen.getByLabelText<HTMLInputElement>(/I approve removal/);
  await user.click(await findTrashApproval());
  await ask("Mostrami le ultime 5 foto");
  expect(approval().checked).toBe(true);
  await user.click(await screen.findByText("Mantieni piano"));
  expect(approval().checked).toBe(true);
  expect(screen.getByText("2 files selected")).toBeTruthy();
  await ask("Show the latest 5 photos");
  await user.click(await screen.findByText("Replace plan"));
  await screen.findByText("0 files selected");
  expect(screen.queryByLabelText(/I approve removal/)).toBeNull();
  await user.click(screen.getByText("Undo edit"));
  await screen.findByText("2 files selected");
  expect(screen.queryByLabelText(/I approve removal/)).toBeNull();
  expect(calls.filter(call => call === "delete_plan")).toHaveLength(1);
  expect(calls).not.toContain("delete_run");
}, 16000);

test("an empty library still exposes the active PDF criterion", async () => {
  const { ask, calls } = workspace("it", undefined, "empty");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Are there any PDFs?");
  await screen.findByText("Nessun file trovato");
  expect(screen.getByLabelText("Filtri attivi").textContent).toBe(".pdf");
  expect(screen.getByText("0 file · 0 B")).toBeTruthy();
  expect(calls).not.toContain("edit_selection");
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

test("Overview announces local interpretation before history returns and Stop prevents dispatch", async () => {
  let release!: () => void;
  const { ask, calls, user } = workspace("en", undefined, "goals", {
    history: new Promise<void>(resolve => { release = resolve; }),
  });
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Mostra i video");
  expect(screen.getByText("Interpreting your request…").closest('[role="status"]')).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Overview" })).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Stop request" }));
  await act(async () => release());
  expect(calls).not.toContain("assistant_request");
  expect(screen.getByRole("alert").textContent).toContain("Richiesta interrotta");
  expect(screen.getByDisplayValue("Mostra i video")).toBeTruthy();
});

test("stopping an Overview search releases the scan and ignores its final batch", async () => {
  let release!: () => void;
  const { ask, calls, user } = workspace("it", undefined, "goals", {
    scan: new Promise<void>(resolve => { release = resolve; }),
  });
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Seleziona tutti gli screenshot");
  await screen.findByText("Scansione del telefono…");
  await user.click(screen.getByRole("button", { name: "Interrompi richiesta" }));
  await act(async () => release());
  expect(calls).toContain("cancel_scan");
  expect(calls).not.toContain("edit_selection");
  expect(screen.getByText("FAKE123", { selector: "strong" })).toBeTruthy();
  expect(document.querySelector(".file-entry")).toBeNull();
});

test("a newer question supersedes a delayed provider answer without losing typed text", async () => {
  let release!: (reply: unknown) => void;
  const pending = new Promise(resolve => { release = resolve; });
  const result = { status: "answered", provider: "codex", billing: "plan" };
  const online = vi.fn().mockReturnValueOnce(pending).mockResolvedValue({ ...result, answer: "Latest reply" });
  const { ask, calls, user } = workspace("en", online);
  await screen.findByText("FAKE123", { selector: "strong" });
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await ask("How much space is available?");
  await screen.findByText("Waiting for a response…");
  await ask("How much space is occupied?");
  await screen.findByText("Latest reply");
  expect(calls).toContain("cancel_assistant");
  await act(async () => release({ ...result, answer: "Obsolete reply" }));
  expect(screen.queryByText("Obsolete reply")).toBeNull();
  expect(screen.getByText("Latest reply")).toBeTruthy();
  expect(screen.getByDisplayValue("How much space is occupied?")).toBeTruthy();
});

test("Stop during preparation discards a late selection and keeps the previous filters and marks", async () => {
  let release!: () => void;
  const delay: { selection?: Promise<void> } = {};
  const { ask, calls, user } = workspace("en", undefined, "goals", delay);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all screenshots");
  const checked = () => screen.getByLabelText<HTMLInputElement>(/Example.png/).checked;
  await waitFor(() => expect(checked()).toBe(true));
  const previous = screen.getByLabelText("Active filters").textContent;
  delay.selection = new Promise<void>(resolve => { release = resolve; });
  await ask("Move all videos");
  await screen.findByText("Preparing review…");
  await user.click(screen.getByRole("button", { name: "Stop request" }));
  await act(async () => release());
  expect(checked()).toBe(true);
  expect(screen.getByLabelText("Active filters").textContent).toBe(previous);
  expect(screen.queryByText("Review move")).toBeNull();
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
}, 10000);

test("a rejected interpretation or provider draft cannot replace existing marks", async () => {
  const question = "Seleziona i video più grandi di 1 GB ordinati per dimensione, primi cinque";
  const response = { provider: "codex", billing: "plan", shared: { question } };
  const online = vi.fn().mockResolvedValueOnce({ ...response, status: "clarify" })
    .mockResolvedValueOnce({ ...response, status: "proposed", proposal: { action: "prepare", operation: "delete", scope: "marked" } })
    .mockResolvedValueOnce({ ...response, status: "disconnected" });
  const { ask, calls, user } = workspace("en", online);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all screenshots");
  const mark = await screen.findByLabelText<HTMLInputElement>(/Example.png/);
  await waitFor(() => expect(mark.checked).toBe(true));
  const filters = screen.getByLabelText("Active filters").textContent;
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  const before = calls.length;
  for (const recovery of [/Prova una ricerca/, /Prova una ricerca/, /usa i filtri locali/]) {
    await ask(question);
    expect((await screen.findByRole("alert")).textContent).toMatch(recovery);
    expect(mark.checked).toBe(true);
    expect(screen.getByLabelText("Active filters").textContent).toBe(filters);
    expect(calls.slice(before)).not.toContain("edit_selection");
    expect(calls.slice(before)).not.toContain("filter_files");
    expect(calls.slice(before)).not.toContain("delete_plan");
    expect(screen.queryByText("Review deletion")).toBeNull();
  }
  await ask("Show videos");
  await screen.findByLabelText(/Mare.mp4/);
  expect(online).toHaveBeenCalledTimes(3);
}, 15000);

test("oversized input, invalid replies and provider failures preserve the last result", async () => {
  const response = { provider: "codex", billing: "plan" };
  const online = vi.fn().mockResolvedValueOnce({ ...response, status: "answered", answer: {} })
    .mockResolvedValueOnce({ ...response, status: "network" });
  const { ask, user } = workspace("en", online);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all screenshots");
  await screen.findByLabelText(/Example.png/);
  const previous = screen.getByLabelText("Active filters").textContent;
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await user.click(screen.getByRole("textbox", { name: /Show files/ }));
  await user.paste("Mostrami " + "x".repeat(1600));
  await user.keyboard("{Enter}");
  expect(screen.getByRole("alert").textContent).toContain("1.600");
  expect(online).not.toHaveBeenCalled();
  await ask("How much space is free?");
  expect(screen.getByRole("alert").textContent).toContain("unreadable");
  await ask("Quanto spazio ho?");
  expect(screen.getByRole("alert").textContent).toContain("Controlla la rete");
  expect(screen.getByLabelText<HTMLInputElement>(/Example.png/).checked).toBe(true);
  expect(screen.getByLabelText("Active filters").textContent).toBe(previous);
}, 10000);

test.each(["en", "it"] as const)("photo evidence, browse and safe move agree with the plugin in %s", async locale => {
  const { ask, calls, user } = workspace(locale, undefined, "photos");
  const it = locale === "it";
  await screen.findByText("FAKE123", { selector: "strong" });
  const results = () => Array.from(document.querySelectorAll(".file-entry"), entry => entry.getAttribute("data-file-id"));
  const scan = (category: string, ...args: string[]) => JSON.parse(cli([
    "--serial=FAKE123", "files", "scan", "--category", category, ...args,
  ], undefined, "photos"));
  await ask(it ? "Mostra tutte le foto" : "Show all photos");
  const photos = scan("photo");
  const ids = (report: typeof photos) => report.data.files.map((file: { id: string }) => file.id);
  await waitFor(() => expect(results()).toEqual(ids(photos)));
  const evidence = photos.tables[0].rows[0][4];
  expect(screen.getByText(it ? "Cartella e nome da fotocamera" : evidence)).toBeTruthy();
  const criteria = screen.getByText(it ? "Come identifichiamo le foto" : "How photos are identified");
  expect(criteria.closest("details")!.open).toBe(false);
  await user.click(criteria);
  const note = photos.notes.find((line: string) => line.includes("No visual content"));
  expect(screen.getByText(it ? /contenuto visivo/ : note)).toBeTruthy();
  expect(screen.queryByTitle("/sdcard/Pictures/Screenshots/Screen.png")).toBeNull();
  await user.click(screen.getByText(it ? "Classificazione incerta (6)" : "Uncertain classification (6)"));
  expect(screen.getByText(/Download\/PXL_20231111.jpg/)).toBeTruthy();
  await user.click(screen.getByRole("button", { name: it ? "Sfoglia tutte le immagini" : "Browse all images" }));
  const all = ids(scan("image"));
  await waitFor(() => expect(results()).toEqual(all));
  expect(screen.getByTitle("/sdcard/Pictures/Screenshots/Screen.png")).toBeTruthy();
  expect(screen.getByLabelText<HTMLInputElement>(/PXL_20231111.jpg/).checked).toBe(false);
  expect(calls).not.toContain("edit_selection");
  await ask(it ? "Sposta tutte le immagini" : "Move all images");
  const reviewed = ids(scan("image", "--review-media"));
  await waitFor(() => expect(results()).toEqual(reviewed));
  expect(screen.queryByLabelText(/PXL_20231111.jpg/)).toBeNull();
  expect(screen.getByLabelText<HTMLInputElement>(/PXL_20231110.jpg/).checked).toBe(true);
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
}, 15000);

test.each(["en", "it"] as const)("help in the other language opens Files from the %s interface", async locale => {
  const { ask, calls, user } = workspace(locale, undefined, "help");
  const it = locale === "it";
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "What can you do with this phone?" : "Cosa puoi fare con questo telefono?");
  await screen.findByText(it ? /I can find and select files/ : /Posso cercare e selezionare file/);
  expect(calls).not.toContain("scan_files");
  await user.click(screen.getByRole("button", { name: it ? "Sfoglia file" : "Browse files" }));
  const file = await screen.findByLabelText<HTMLInputElement>(/Example.png/);
  expect(file.checked).toBe(false);
  await ask(it ? "Tell me a joke" : "Che tempo fa?");
  await screen.findByText(it ? /manage your phone/ : /gestire il telefono/);
  expect(screen.getByLabelText(/Example.png/)).toBe(file);
  expect(calls.filter(command => command === "scan_files")).toHaveLength(1);
  expect(calls).not.toContain("conversation");
  expect(calls).not.toContain("assistant_request");
  expect(calls).not.toContain("edit_selection");
});

test("typed and clicked clarifications keep the requested PDF format local", async () => {
  const { ask, calls, user } = workspace("en", undefined, "formats");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Prendimi i PDF");
  expect(await screen.findByRole("button", { name: "Prepara una copia" })).toBeTruthy();
  expect(calls).not.toContain("scan_files");
  await ask("Mostrameli");
  await screen.findByText("2 files · 200 B");
  expect(calls).not.toContain("edit_selection");
  await ask("Get me the PDFs");
  await user.click(await screen.findByRole("button", { name: "Select" }));
  await screen.findByText("2 files selected");
  expect(screen.getByLabelText("Active filters").textContent).toBe(".pdf");
  expect(calls).not.toContain("transfer_plan");
}, 12000);

test("seven old images never reach the direct trash review of five newly shown videos", async () => {
  const { ask, calls } = workspace("en", undefined, "references");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Seleziona tutte le immagini");
  await screen.findByText("7 files selected");
  await ask("Mostrami i 5 video più grandi");
  await screen.findByText("0 files selected");
  await ask("Cancella questi");
  const approve = await findTrashApproval();
  expect(approve.checked).toBe(false);
  const review = approve.closest(".transfer-actions")!;
  expect(review.querySelectorAll("li")).toHaveLength(5);
  expect(review.textContent).not.toContain(".jpg");
  expect(review.textContent).toContain("Clip_5.mp4");
  await ask("Sì, confermo");
  expect(approve.checked).toBe(false);
  expect(calls.filter(action => action === "delete_plan")).toHaveLength(1);
  expect(calls).not.toContain("delete_run");
}, 16000);

test.each([true, false])("a clarification binds the exact visible or marked set (visible = %s)", async visible => {
  const { ask, calls, user } = workspace("it", undefined, "references");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Show videos");
  for (const name of ["Clip_1.mp4", "Clip_4.mp4"]) await user.click(await screen.findByLabelText(new RegExp(name)));
  await ask("Delete these");
  const chooseVisible = await screen.findByRole("button", { name: "Visible (5)" });
  expect(screen.getByRole("button", { name: "Selected (2)" })).toBeTruthy();
  expect(calls).not.toContain("delete_plan");
  if (visible) await user.click(chooseVisible);
  else await ask("solo quelli selezionati");
  const approve = await screen.findByLabelText<HTMLInputElement>(/Approvo/);
  const review = approve.closest(".transfer-actions")!;
  expect(review.querySelectorAll("li")).toHaveLength(visible ? 5 : 2);
  expect(review.textContent).toContain("Clip_1.mp4");
  expect(review.textContent).toContain("Clip_4.mp4");
  expect(approve.checked).toBe(false);
  expect(calls).not.toContain("delete_run");
}, 14000);

test("unsupported content and inverted bounds wait for deliberate alternatives", async () => {
  const { ask, user, calls } = workspace("en");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Trova video che mostrano il mare");
  const alternative = await screen.findByRole("button", { name: "Cerca “mare” nel nome" });
  expect(calls).not.toContain("scan_files");
  await user.click(alternative);
  await screen.findByText("2 files · 20 B");
  await ask("Show videos between 15 bytes and 3 bytes");
  expect(screen.getByRole("alert").textContent).toContain("3 B – 15 B");
  expect(screen.getByLabelText("Active filters").textContent).toContain("mare");
  await user.click(screen.getByRole("button", { name: "Use range" }));
  await screen.findByText("3 files · 30 B");
  expect(calls).not.toContain("edit_selection");
}, 12000);

test("equal counts still require clarification for different identities and edits revoke it", async () => {
  const { ask, calls, user } = workspace("en", undefined, "references");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select the 5 largest images");
  await screen.findByText("5 files selected");
  await user.click(screen.getByText("Filters"));
  await user.selectOptions(screen.getByLabelText("Category"), "video");
  await user.click(screen.getByText("Apply filters"));
  await screen.findByLabelText(/Clip_1.mp4/);
  await ask("Delete these");
  await screen.findByRole("button", { name: "Visible (5)" });
  expect(screen.getByRole("button", { name: "Selected (5)" })).toBeTruthy();
  await user.click(screen.getByLabelText(/Clip_1.mp4/));
  await screen.findByText("6 files selected");
  await ask("Selected");
  expect(calls).not.toContain("delete_plan");
  expect(calls).not.toContain("delete_run");
}, 12000);

test("totals use the chosen set in the question language without changing results", async () => {
  const { ask, calls, user } = workspace("en", undefined, "formats");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("ci sono dei pdf?");
  await screen.findByText("Ho trovato 2 PDF (200 byte).");
  expect(screen.queryByText("Local records")).toBeNull();
  const file = screen.getByLabelText<HTMLInputElement>("Select Trip.PDF · /sdcard/Telegram");
  await user.click(file);
  await waitFor(() => expect(file.checked).toBe(true));
  await ask("quanto pesano in totale?");
  await user.click(await screen.findByRole("button", { name: "Selezionati (1)" }));
  await screen.findByText("La selezione contiene 1 file (120 byte).");
  await ask("How much space do they take up?");
  await ask("visible");
  await screen.findByText("In total, 2 PDFs use 200 bytes.");
  expect(file.checked).toBe(true);
  expect(screen.getByLabelText("Active filters").textContent).toBe(".pdf");
  expect(calls.filter(action => action === "scan_files" || action === "edit_selection" || action === "filter_files"))
    .toEqual(["scan_files", "filter_files", "edit_selection"]);
}, 12000);

test("a hidden filtered list retains the exact marks and manual exclusions", async () => {
  const { ask, calls, user } = workspace("en", undefined, "formats");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all PDFs");
  await screen.findByText("2 files selected");
  await user.click(screen.getByLabelText("Select Trip.pdf · /sdcard/Download"));
  await screen.findByText("1 file selected");
  await user.click(screen.getByRole("button", { name: "Overview" }));
  await ask("How much space do they take up?");
  await user.click(await screen.findByRole("button", { name: "Visible (2)" }));
  await screen.findByText("In total, 2 PDFs use 200 bytes.");
  expect(screen.getByRole("heading", { name: "Overview" })).toBeTruthy();
  await ask("Select them");
  await screen.findByRole("heading", { name: "Files" });
  expect(screen.getByLabelText("Active filters").textContent).toContain(".pdf");
  expect(screen.getByLabelText<HTMLInputElement>("Select Trip.PDF · /sdcard/Telegram").checked).toBe(true);
  expect(screen.getByLabelText<HTMLInputElement>("Select Trip.pdf · /sdcard/Download").checked).toBe(false);
  expect(screen.getByText("1 file selected")).toBeTruthy();
  expect(calls.filter(action => action === "scan_files")).toHaveLength(1);
}, 12000);

test("a partial zero offers measured alternatives and preserves the filter until chosen", async () => {
  const { ask, user, calls } = workspace("en", undefined, "partial");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Are there any PDFs?");
  await screen.findByText(/No matches in accessible folders/);
  expect(document.querySelector(".assistant-answer")?.textContent).toContain("Nothing matched in the folders I could check");
  expect(document.querySelector(".assistant-answer")?.textContent).not.toContain("0 PDFs");
  expect(screen.getByText(/Restricted.*permission denied/)).toBeTruthy();
  expect(screen.getByLabelText("Active filters").textContent).toBe(".pdf");
  await user.click(screen.getByRole("button", { name: "Any extension (1)" }));
  expect((await screen.findByLabelText<HTMLInputElement>("Select Found.mp4")).checked).toBe(false);
  expect(calls).not.toContain("edit_selection");
});

test.each(["review", "rescan"])("partial bulk request waits for %s", async choice => {
  const { ask, user, calls } = workspace("en", undefined, "partial");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Move all videos");
  const prompt = await screen.findByRole("alert");
  expect(prompt.textContent).toContain("Restricted (permission denied)");
  expect(prompt.textContent).toContain("1 file (10 bytes)");
  expect(screen.queryByText("Review move")).toBeNull();
  const button = Array.from(prompt.querySelectorAll("button")).find(el =>
    el.textContent === (choice === "review" ? "Review found files only" : "Scan again"));
  await user.click(button!);
  if (choice === "rescan") {
    expect((await screen.findByRole("alert")).textContent).toContain("Restricted (permission denied)");
    expect(screen.queryByText("Review move")).toBeNull();
    await user.click(screen.getByText("Review found files only"));
  }
  expect((await screen.findByLabelText<HTMLInputElement>("Select Found.mp4")).checked).toBe(true);
  expect(calls.filter(action => action === "scan_files")).toHaveLength(choice === "review" ? 1 : 2);
  expect(calls).not.toContain("transfer_plan");
});

test("return to an earlier view locally, never restore its marks, and reject a changed file", async () => {
  const { ask, calls, user, modifyVideo } = workspace("en", undefined, "history");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select all videos");
  expect((await screen.findByLabelText<HTMLInputElement>(/Mare.mp4/)).checked).toBe(true);
  await ask("Show all photos");
  await user.click(await screen.findByLabelText(/IMG_20240602/));
  const conversations = screen.getByRole("button", { name: "Conversations" });
  await user.click(conversations);
  await user.click(screen.getByText("New conversation"));
  await user.click(conversations);
  const saved = await screen.findByRole<HTMLSelectElement>("combobox", { name: "Conversations" });
  await user.selectOptions(saved, saved.options[1]);
  await user.click(await screen.findByRole("button", { name: /Return to view 1/ }));
  expect((await screen.findByLabelText<HTMLInputElement>(/Mare.mp4/)).checked).toBe(false);
  expect(screen.queryByLabelText(/IMG_20240602/)).toBeNull();
  expect(calls.filter(action => action === "scan_files")).toHaveLength(2);
  await ask("Show all photos");
  await user.click(await screen.findByLabelText(/IMG_20240602/));
  modifyVideo();
  await ask("Torna alla vista 1");
  expect((await screen.findByRole("alert")).textContent).toContain("verificare esattamente");
  expect(screen.getByLabelText<HTMLInputElement>(/IMG_20240602/).checked).toBe(true);
  expect(calls.filter(name => name === "assistant_request")).toHaveLength(3);
  expect(calls).not.toContain("delete_plan");
  expect(calls).not.toContain("transfer_plan");
}, 15000);

test("clarifications and failures are local history, temporary views survive only inside their chat", async () => {
  const { ask, calls, user } = workspace("en", undefined, "history");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Prendimi i PDF");
  await screen.findByRole("button", { name: "Prepara una copia" });
  await ask("What next?");
  expect((await screen.findByRole("alert")).textContent).toContain("Show the 5 largest videos");
  await user.click(screen.getByRole("button", { name: "Conversations" }));
  await screen.findByText("Prendimi i PDF");
  await screen.findByText("What next?");
  await user.click(screen.getByText("Temporary chat"));
  await ask("Show videos");
  await screen.findByLabelText(/Mare.mp4/);
  await ask("Show all photos");
  await screen.findByLabelText(/IMG_20240602/);
  const requests = calls.filter(name => name === "assistant_request").length;
  await ask("Torna ai video");
  await screen.findByLabelText(/Mare.mp4/);
  expect(calls.filter(name => name === "assistant_request")).toHaveLength(requests);
  const saved = () => JSON.parse(cli(["--serial", "FAKE123", "conversations", "list"])).data.conversations;
  expect(saved()).toEqual([expect.objectContaining({ count: 2 })]);
  await user.click(screen.getByRole("button", { name: "Temporary chat" }));
  await user.click(screen.getByText("New conversation"));
  await ask("Return to view 1");
  await screen.findByText(/I can’t find that view/);
}, 15000);

test("WhatsApp totals measure the requested files and leave the current page and marks intact", async () => {
  const { ask, calls } = workspace("en");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Quanto spazio occupa WhatsApp?");
  await screen.findByText(/In totale, 2 file occupano 20 byte\. WhatsApp · Scansione del /);
  expect(screen.getByRole("heading", { name: "Overview" })).toBeTruthy();
  await ask("Selezionami gli screenshot");
  const file = await screen.findByLabelText<HTMLInputElement>(/Example.png/);
  await waitFor(() => expect(file.checked).toBe(true));
  await ask("How much space do WhatsApp videos over 5 bytes take up?");
  await screen.findByText(/In total, 1 file uses 10 bytes\. WhatsApp · Videos · at least 6 B · Scanned at /);
  expect(file.checked).toBe(true);
  expect(screen.queryByLabelText(/VID-20260104/)).toBeNull();
  expect(calls.filter(action => action === "filter_files" || action === "edit_selection"))
    .toEqual(["filter_files", "filter_files", "edit_selection", "filter_files"]);
});

test("qualified offline moves stage the exact photo criteria without approval", async () => {
  const { ask, calls } = workspace("en");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Puoi spostarmi le foto del 2024 tranne luglio?");
  await screen.findByRole("button", { name: "Review move" });
  expect(screen.getByDisplayValue("2024-01-01")).toBeTruthy();
  expect(screen.getByDisplayValue("2024-12-31")).toBeTruthy();
  expect(screen.getByLabelText<HTMLInputElement>(/IMG_20240602/).checked).toBe(true);
  expect(screen.queryByLabelText(/IMG_20240713/)).toBeNull();
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
});


test("combined review uses the operator's device label in the proposed destination", async () => {
  const { ask, calls, user } = workspace("en", undefined, "customers");
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  await screen.findByRole("heading", { name: "Test Phone" });
  await click("Settings");
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Test Phone" });
  const root = registerNAS();
  await ask("Move 2023 photos to the NAS and delete that year's screenshots");
  const label = await screen.findByLabelText<HTMLInputElement>("Device label for this folder");
  await user.type(label, "Desk 3");
  await user.selectOptions(await screen.findByLabelText("Apply to undecided screenshots"), "trash");
  await click("Review operations");
  await screen.findByText(/_Desk 3_/, { selector: ".review-route span" });
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(root)).toEqual([]);
}, 25000);

test("ranked copies replace an untouched destination prompt and review only recorded videos", async () => {
  const { ask, calls } = workspace("en", undefined, "camera-copy");
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Copia le 5 immagini più grandi");
  await screen.findByText("Puoi rivedere 5 file (26 byte).");
  expect(screen.getByText("5 files selected")).toBeTruthy();
  expect(screen.getByText("Accessible folders only")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(calls).not.toContain("transfer_plan");
  await ask("copia gli ultimi 2 video registrati sulla NAS");
  const review = (await screen.findByText("Copy 2 files")).closest(".transfer-actions")!;
  expect(screen.queryByText(/Puoi rivedere 5 file/)).toBeNull();
  expect(screen.getByText("Puoi rivedere 2 file (12 byte).")).toBeTruthy();
  expect(screen.getByText("2 files selected")).toBeTruthy();
  expect(review.textContent).toContain("NAS");
  expect(review.textContent).toContain("VID_20240503.mp4");
  expect(review.textContent).toContain("VID_20240502.mp4");
  expect(review.textContent).not.toMatch(/IMG_|unknown|undated|VID_20240501|VID_20260504/);
  expect(calls.filter(action => action === "transfer_plan")).toHaveLength(1);
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(archive)).toEqual([]);
}, 15000);

test("failed questions and undo do not leave a previous search count above the list", async () => {
  const { ask, user } = workspace("en", undefined, "formats");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("ci sono dei pdf?");
  await screen.findByText("Ho trovato 2 PDF (200 byte).");
  await ask("What next?");
  await screen.findByRole("alert");
  expect(screen.queryByText(/Ho trovato 2 PDF/)).toBeNull();
  expect(screen.getByText("Previous results")).toBeTruthy();
  expect(screen.getByText("2 files · 200 B")).toBeTruthy();
  await ask('Mostrami i PDF con "MO-Test-00000000" nel nome');
  await screen.findByText(/Ho trovato 0 PDF/);
  await user.click(screen.getByText("Undo edit"));
  await screen.findByText("2 files · 200 B");
  expect(screen.queryByText(/Ho trovato 0 PDF/)).toBeNull();
}, 12000);

test.each([
  ["Copia sul disco di rete gli ultimi due video registrati", "Riprese"],
  ["Copy the last 2 recorded videos to the network drive", "Archive 4"],
])("generic destination keeps capture order and resolves a unique registration for %s", async (question, name) => {
  const online = vi.fn(async () => { throw Error("offline"); });
  const { ask, calls } = workspace("en", online, "camera-copy");
  const folder = realpathSync(resolve(home!, "NAS"));
  cli(["--serial", "FAKE123", "transfer", "aliases", "--register", name, "--kind", "network", "--dest", folder, "--confirm"]);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(question);
  const review = (await screen.findByText("Copy 2 files")).closest(".transfer-actions")!.textContent!;
  expect(review).toContain(name + " · " + folder);
  expect(review).toMatch(/VID_20240503.mp4.*VID_20240502.mp4/);
  expect(review).not.toMatch(/unknown|undated|VID_20240501|VID_20260504/);
  expect(calls).not.toContain("transfer_destination");
  expect(calls).not.toContain("transfer_run");
  expect(online).not.toHaveBeenCalled();
  expect(readdirSync(folder)).toEqual([]);
}, 15000);

test("two network registrations retain Copy and the files until a specific folder is chosen", async () => {
  const { ask, calls, user } = workspace("en", undefined, "camera-copy");
  const other = resolve(home!, "other");
  mkdirSync(other);
  for (const [name, folder] of [["Workshop", resolve(home!, "NAS")], ["Archive", other]]) {
    cli(["--serial", "FAKE123", "transfer", "aliases", "--register", name, "--kind", "network", "--dest", folder, "--confirm"]);
  }
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Copia gli ultimi due video registrati sulla NAS");
  await screen.findByText(/Several folders match/);
  expect(screen.getByText("2 files selected")).toBeTruthy();
  expect(screen.queryByText(/^Copy \d+ files?$/)).toBeNull();
  expect(screen.queryByText("Choose folder for NAS")).toBeNull();
  await user.click(screen.getByRole("button", { name: /Workshop ·/ }));
  await user.click(screen.getByRole("button", { name: "Review copy" }));
  const review = (await screen.findByText("Copy 2 files")).closest(".transfer-actions")!.textContent!;
  expect(review).toContain("Workshop · " + realpathSync(resolve(home!, "NAS")));
  expect(calls).not.toContain("transfer_destination");
  expect(calls).not.toContain("transfer_run");
}, 15000);

test("first NAS copy asks for a mounted folder, explicit registration and a separate confirmation", async () => {
  const { ask, calls, user } = workspace("en", undefined, "camera-copy");
  const registry = () => JSON.parse(cli(["--serial", "FAKE123", "transfer", "aliases"])).data.aliases;
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("copia gli ultimi 2 video registrati sulla NAS");
  await user.click(await screen.findByText("Choose folder for NAS"));
  const save = await screen.findByText("Save as NAS and review copy");
  expect(registry()).toEqual([]);
  expect(screen.queryByText(/^Copy \d+ files?$/)).toBeNull();
  await user.click(save);
  await screen.findByText("Copy 2 files");
  expect(registry()).toMatchObject([{ name: "NAS", kind: "network", status: "ready" }]);
  expect(screen.getByText("2 files selected")).toBeTruthy();
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(resolve(home!, "NAS"))).toEqual([]);
}, 15000);

test("a request for more recordings than verified still offers a subset", async () => {
  const { ask, calls } = workspace("en", undefined, "camera-copy");
  registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Copia gli ultimi 5 video registrati sulla NAS");
  const prompt = await screen.findByRole("alert");
  expect(prompt.textContent).toContain("Puoi rivedere 3 file");
  expect(prompt.textContent).toContain("Rivedi solo i file trovati");
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
});

test("a full ranked copy keeps scan coverage out of the short answer", () => {
  expect(fileAnswer({
    scope: "visible", count: 5, bytes: Math.round(180.7 * 1024 ** 2), rankedCopy: true,
    uncertain: 7033, status: "partial", gaps: ["Shared storage"],
  }, "it")).toBe("Puoi rivedere 5 file (180,7 MB).");
});

test.each(["Move", "Delete"] as const)("switching from Copy to %s sets automatic uncertain images aside", async action => {
  const { ask, calls, user } = workspace("en", undefined, "camera-copy");
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Copia le 2 immagini più grandi sul NAS");
  await screen.findByText("Copy 2 files");
  const unknown = screen.getByLabelText<HTMLInputElement>(/unknown.png/);
  expect(unknown.checked).toBe(true);
  await user.click(screen.getByRole("button", { name: "Edit" }));
  await user.click(screen.getByRole("button", { name: action }));
  expect(screen.queryByText(/^Copy \d+ files?$/)).toBeNull();
  await screen.findByText("1 file selected");
  expect(unknown.checked).toBe(false);
  expect(screen.getByLabelText<HTMLInputElement>(/IMG_20240501/).checked).toBe(true);
  expect(screen.getByText(/Uncertain images set aside \(1\)/)).toBeTruthy();
  const review = action === "Move" ? "Review move" : "Review deletion";
  await user.click(screen.getByRole("button", { name: review }));
  const confirm = action === "Move" ? "Move 1 file" : "Move to local trash · 1 file";
  const panel = (await screen.findByText(confirm)).closest(".transfer-actions")!;
  expect(panel.textContent).toContain("IMG_20240501.jpg");
  expect(panel.textContent).toContain("5 B");
  expect(panel.textContent).not.toContain("unknown.png");
  if (action === "Delete") await user.click(screen.getByLabelText(/I approve removal/));
  // An individual mark restores only this exact image and revokes approval.
  await user.click(unknown);
  await screen.findByText("2 files selected");
  expect(screen.queryByText(confirm)).toBeNull();
  await user.click(screen.getByRole("button", { name: review }));
  const updated = await screen.findByRole<HTMLButtonElement>("button", { name: action === "Move" ? "Move 2 files" : "Move to local trash · 2 files" });
  expect(updated.closest(".transfer-actions")!.textContent).toContain("unknown.png");
  if (action === "Delete") expect(updated.disabled).toBe(true);
  expect(calls).not.toContain("transfer_run");
  expect(calls).not.toContain("delete_run");
  expect(readdirSync(archive)).toEqual([]);
}, 18000);

test.each(["spostale", "eliminali"])("the %s follow-up checks the same exact ranked files as a direct request", async verb => {
  const { ask, calls, user } = workspace("en", undefined, "camera-copy");
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Copia le 2 immagini più grandi");
  await screen.findByText("2 files selected");
  const move = verb === "spostale";
  await ask(move ? verb + " sul NAS" : verb);
  await user.click(await screen.findByText("Sostituisci piano"));
  const subset = await screen.findByText("Rivedi solo i file trovati");
  expect(subset.closest("section")!.textContent).toContain("1 file (5 byte)");
  expect(calls).not.toContain("delete_plan");
  expect(calls).not.toContain("transfer_plan");
  await user.click(subset);
  const panel = (await screen.findByText(move ? "Move 1 file" : "Move to local trash · 1 file")).closest(".transfer-actions")!;
  expect(panel.textContent).toContain("IMG_20240501.jpg");
  expect(panel.textContent).not.toMatch(/unknown.png|IMG_20240502/);
  expect(screen.getByText("1 file selected")).toBeTruthy();
  expect(screen.getByLabelText<HTMLInputElement>(/unknown.png/).checked).toBe(false);
  await ask("Sì, confermo");
  expect(calls).not.toContain("transfer_run");
  expect(calls).not.toContain("delete_run");
  expect(readdirSync(archive)).toEqual([]);
}, 18000);

test("a manually edited copy still asks before replacing the draft", async () => {
  const { ask, calls, user } = workspace("en", undefined, "camera-copy");
  registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Copia le 5 immagini più grandi");
  await screen.findByText("Puoi rivedere 5 file (26 byte).");
  await user.click(await screen.findByLabelText(/unknown.png/));
  await screen.findByText("4 files selected");
  expect(screen.queryByText(/Puoi rivedere 5 file/)).toBeNull();
  await ask("copia gli ultimi 2 video registrati sulla NAS");
  await screen.findByText("Sostituisci piano");
  expect(calls).not.toContain("transfer_plan");
}, 15000);

test("an offline NAS keeps its registered name and never suggests reassigning it", async () => {
  const { ask, calls } = workspace("en", undefined, "camera-copy");
  const archive = registerNAS();
  renameSync(archive, archive + "-offline");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("copia gli ultimi 2 video registrati sulla NAS");
  await screen.findByText(/Check this name in Settings/);
  expect(screen.queryByText("Choose folder for NAS")).toBeNull();
  expect(screen.queryByText(/^Copy \d+ files?$/)).toBeNull();
  expect(calls).not.toContain("transfer_run");
}, 15000);

test.each(["PC", "disco di rete", "Archivio Blu"])("copy to %s keeps the action and asks for a folder without saving it", async destination => {
  const { ask, calls, user } = workspace("en", undefined, "camera-copy");
  const other = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("copia le 2 immagini più grandi sul " + destination);
  const choose = await screen.findByText("Choose folder for " + destination);
  expect(screen.getByText("2 files selected")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Copy" }).getAttribute("aria-pressed")).toBe("true");
  expect(screen.queryByText(/^Copy \d+ files?$/)).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
  await user.click(choose);
  const review = await screen.findByRole("button", { name: "Review copy" });
  expect(review.classList.contains("primary")).toBe(true);
  await user.click(review);
  await screen.findByText("Copy 2 files");
  expect(calls).not.toContain("transfer_run");
  expect(JSON.parse(cli(["--serial", "FAKE123", "transfer", "aliases"])).data.aliases).toHaveLength(1);
  expect(readdirSync(other)).toEqual([]);
}, 15000);

test("only an exact saved destination can prefill the review", async () => {
  const { ask, calls } = workspace("en", undefined, "camera-copy");
  const folder = realpathSync(resolve(home!, "NAS"));
  cli(["--serial", "FAKE123", "transfer", "aliases", "--register", "Archivio Blu", "--dest", folder, "--confirm"]);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("copia le 2 immagini più grandi su archivio blu");
  const review = (await screen.findByText("Copy 2 files")).closest(".transfer-actions")!;
  expect(screen.getByText("2 files selected")).toBeTruthy();
  expect(review.textContent?.toLowerCase()).toContain("archivio blu");
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(folder)).toEqual([]);
}, 15000);

test("a destination without a selection guides the user to Files", async () => {
  const { ask, calls, user } = workspace("en", undefined, "camera-copy");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("copia sul pc");
  await user.click(await screen.findByRole("button", { name: "Apri file" }));
  await screen.findByLabelText(/unknown.png/);
  expect(screen.getByText("0 files selected")).toBeTruthy();
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
}, 12000);

test("copy to a network folder uses the manual selection and leaves the other files alone", async () => {
  const { ask, calls, user } = workspace("en", undefined, "combined");
  await screen.findByText("FAKE123", { selector: "strong" });
  await user.click(screen.getByRole("button", { name: "Files" }));
  await user.click(await screen.findByLabelText(/IMG_20230101/));
  await screen.findByText("1 file selected");
  await ask("Copia sul disco di rete");
  expect(await screen.findByText("Visibili (4)")).toBeTruthy();
  expect(calls).not.toContain("transfer_plan");
  await user.click(await screen.findByRole("button", { name: "Selezionati (1)" }));
  await user.click(await screen.findByText("Choose folder for disco di rete"));
  await user.click(await screen.findByRole("button", { name: "Review copy" }));
  const review = (await screen.findByText("Copy 1 file")).closest(".transfer-actions")!;
  expect(review.textContent).toContain("IMG_20230101");
  expect(review.textContent).not.toContain("IMG_20240104");
  expect(calls).not.toContain("transfer_run");
}, 15000);

test("an operator can choose a one-time folder without creating a professional destination", async () => {
  const { ask, calls, user } = workspace("en", undefined, "customers");
  const click = async (name: string) => user.click(await screen.findByRole("button", { name }));
  await screen.findByRole("heading", { name: "Test Phone" });
  await click("Settings");
  await click("Start customer session");
  await screen.findByRole("heading", { name: "Test Phone" });
  await ask("Copia le 2 immagini più grandi sul PC");
  await click("Choose folder for PC");
  expect(screen.queryByText("Save as PC and review copy")).toBeNull();
  await click("Review copy");
  await screen.findByText("Copy 2 files");
  expect(screen.getByText("2 files selected")).toBeTruthy();
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(resolve(home!, "NAS"))).toEqual([]);
}, 15000);

test.each([false, true])("a month-specific copy uses only that month with previous turns: %s", async prior => {
  const { ask, calls, user } = workspace("en", undefined, "calendar");
  await screen.findByText("FAKE123", { selector: "strong" });
  if (prior) {
    await ask("mostrami i 5 video più grandi");
    await screen.findByLabelText(/VID_20261115/);
    await ask("copia le 2 immagini più grandi sul pc");
    await screen.findByText("Choose folder for pc");
    const saved = JSON.parse(cli(["--serial", "FAKE123", "conversations", "list"])).data.conversations;
    expect(saved[0].count).toBe(2);
    await user.click(screen.getByRole("button", { name: "Overview" }));
  }
  await ask("copia le immagini di novembre 2026 sul pc");
  await screen.findByLabelText(/IMG_20261101/);
  await screen.findByLabelText(/IMG_20261130/);
  expect(screen.getByText("2 files selected")).toBeTruthy();
  expect(screen.queryByLabelText(/IMG_20261031|IMG_20261201|VID_20261115/)).toBeNull();
  expect(screen.getByRole("button", { name: "Copy" }).getAttribute("aria-pressed")).toBe("true");
  await user.click(await screen.findByText("Choose folder for pc"));
  await user.click(await screen.findByRole("button", { name: "Review copy" }));
  const review = (await screen.findByText("Copy 2 files")).closest(".transfer-actions")!;
  expect(review.textContent).toContain("IMG_20261101.jpg");
  expect(review.textContent).toContain("IMG_20261130.jpg");
  expect(calls).not.toContain("transfer_run");
  expect(readdirSync(resolve(home!, "NAS"))).toEqual([]);
}, 18000);

describe("structured request replay", () => {
  const review = JSON.parse(readFileSync(resolve(plugin, "tests/fixtures/structured-requests/review.json"), "utf8"));
  const names = () => Array.from(document.querySelectorAll(".file-entry strong"), entry => entry.textContent);
  const ready = () => screen.findByText("FAKE123", { selector: "strong" });

  test.each(["pending", "failed"] as const)("PDF lookup when storage is %s", async storage => {
    const { ask, calls, user } = workspace("en", undefined, "formats", { storage });
    await ready();
    await user.click(screen.getByRole("button", { name: "Storage" }));
    await screen.findByText(storage === "failed" ? /Could not measure storage/ : /Measuring storage/);
    await ask(review.pdf.it[0].toLowerCase());
    await screen.findByText("Ho trovato 2 PDF (200 byte).");
    expect(names().sort()).toEqual(["Trip.PDF", "Trip.pdf"]);
    expect(screen.getByLabelText("Active filters").textContent).toBe(".pdf");
    expect(screen.queryByText("Continue with ChatGPT")).toBeNull();
    expect(calls).toContain("scan_files");
    expect(calls).not.toContain("edit_selection");
  }, 12000);

  test.each(["Files", "Overview"])("copy a manual mark from %s", async tab => {
    const { ask, calls, user } = workspace("en", undefined, "combined");
    await ready();
    await user.click(screen.getByRole("button", { name: "Files" }));
    await user.click(await screen.findByLabelText(/IMG_20230101/));
    await screen.findByText("1 file selected");
    if (tab === "Overview") await user.click(screen.getByRole("button", { name: tab }));
    await ask("Quanto spazio occupano i file selezionati?");
    await screen.findByText("La selezione contiene 1 file (7 byte).");
    expect(screen.getByRole("heading", { name: tab })).toBeTruthy();
    expect(calls.filter(action => action === "scan_files" || action === "edit_selection"))
      .toEqual(["scan_files", "edit_selection"]);
    await ask("Copia sul PC");
    const selected = await screen.findByRole("button", { name: "Selezionati (1)" });
    expect(screen.getByRole("button", { name: "Visibili (4)" })).toBeTruthy();
    expect(calls).not.toContain("transfer_plan");
    await user.click(selected);
    await user.click(await screen.findByText("Choose folder for PC"));
    await user.click(await screen.findByRole("button", { name: "Review copy" }));
    const panel = (await screen.findByText("Copy 1 file")).closest(".transfer-actions")!;
    expect(panel.querySelectorAll("li")).toHaveLength(1);
    expect(panel.textContent).toContain("IMG_20230101");
    expect(calls).not.toContain("transfer_run");
  }, 15000);

  test("a free-space poll preserves a valid pending file reply", async () => {
    let finish!: (value: unknown) => void;
    const online = vi.fn().mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
    const state = { free: 500 };
    const { ask, user, calls } = workspace("en", online, "structured", state);
    await ready();
    await user.click(screen.getByText("Connect assistant"));
    await user.click(screen.getByText("Continue with ChatGPT"));
    await ask("Show videos sorted by size, first five");
    await waitFor(() => expect(online).toHaveBeenCalledTimes(1));
    const polls = () => calls.filter(c => c === "connection").length;
    const before = polls();
    state.free = 501;
    await waitFor(() => expect(polls()).toBeGreaterThan(before), { timeout: 5000 });
    const expected = review.largest.expected;
    await act(async () => finish({
      provider: "codex", billing: "plan", status: "proposed",
      proposal: { action: expected.action, criteria: expected.criteria },
      usage: { input_tokens: 2, output_tokens: 1, total_tokens: 3 },
    }));
    await waitFor(() => expect(names()).toEqual(expected.files.map((path: string) => path.split("/").pop())));
    expect(screen.getByText("5 files · 367 B")).toBeTruthy();
    expect(calls).not.toContain("edit_selection");
  }, 15000);

  test("changing copy to move omits the uncertain image from review", async () => {
    const { ask, user, calls } = workspace("en", undefined, "camera-copy");
    await ready();
    await ask("Copia le 2 immagini più grandi");
    await screen.findByText("2 files selected");
    expect(screen.getByLabelText<HTMLInputElement>(/unknown.png/).checked).toBe(true);
    await user.click(screen.getByRole("button", { name: "Move" }));
    await screen.findByText("1 file selected");
    await user.click(screen.getByRole("button", { name: "Choose folder" }));
    await user.click(await screen.findByRole("button", { name: "Review move" }));
    const panel = (await screen.findByText("Move 1 file")).closest(".transfer-actions")!;
    expect(panel.textContent).toContain("IMG_20240501.jpg");
    expect(panel.textContent).not.toContain("unknown.png");
    expect(calls).not.toContain("transfer_run");
  }, 15000);

  test("an inclusive video total takes precedence over dated capacity history", async () => {
    const { ask, calls } = workspace("en", undefined, "structured");
    await ready();
    await ask("Quanto spazio occupano i video dal 2024-01-01 al 2024-01-02?");
    await screen.findByText(/In totale, 2 file occupano 101 byte.*Scansione parziale/);
    expect(screen.queryByText(/Nessuna misura salvata/)).toBeNull();
    expect(calls).toContain("scan_files");
    expect(calls).not.toContain("edit_selection");
  }, 12000);
});

function checkVideoRanking(paths: string[]) {
  const inventory: { path: string; id: string }[] = JSON.parse(
    cli(["--serial=FAKE123", "files", "scan"], undefined, "structured")).data.files;
  const ids = paths.map(path => inventory.find(file => file.path === path)!.id);
  expect(Array.from(document.querySelectorAll(".file-entry"), node => node.getAttribute("data-file-id"))).toEqual(ids);
  expect(screen.getByLabelText("Active filters").textContent).toMatch(/Videos.*Largest files · 5/);
  expect(document.querySelectorAll(".file-mark:checked")).toHaveLength(0);
}

test.each(["it", "en"] as const)("host candidate displays the same verified video ranking without sharing or marking (%s)", async language => {
  const turn = JSON.parse(readFileSync(resolve(plugin, "tests/fixtures/structured-requests/ranking.json"), "utf8"));
  const expected = JSON.parse(readFileSync(resolve(plugin, "tests/fixtures/structured-requests/review.json"), "utf8")).largest.expected;
  const { ask, calls } = workspace("en", undefined, "structured");
  await screen.findByText("FAKE123", { selector: "strong" });
  // Supply a single interpretation from the host, retaining the original UI question.
  const submit = bridge.requestAssistant;
  const host = vi.spyOn(bridge, "requestAssistant").mockImplementationOnce((provider, billing, key, request, id) => {
    if (request.action !== "propose") throw new Error("expected a file question");
    return submit(provider, billing, key, {
      action: "candidate", serial: request.report.serial, question: request.question, candidate: turn.candidate,
    }, id);
  });
  try {
    const finish = measureRequest();
    await ask(language === "en" ? turn.question : "Mostrami i cinque video più grandi");
    await screen.findByText("5 files · 367 B");
    checkVideoRanking(expected.files);
    expect(calls.filter(command => command === "assistant_request")).toHaveLength(1);
    expect(calls).not.toContain("edit_selection");
    expect(screen.getByText(language === "en" ? /I found 5 files .*Partial scan/ : /Ho trovato 5 file .*Scansione parziale/)).toBeTruthy();
    const metrics = finish();
    expect(metrics.clicks).toBe(0);
    console.info("Host ranking", language, metrics);
    const result = await host.mock.results[0].value;
    expect(() => bridge.measuredView(result, "FAKE456")).toThrow("malformed");
    expect(() => bridge.measuredView({ ...result, shared: { question: turn.question } }, "FAKE123")).toThrow("malformed");
  } finally {
    host.mockRestore();
  }
}, 12000);

test("a clicked action, typed correction and year keep the same local transfer", async () => {
  const { ask, calls, user } = workspace("en", undefined, "calendar");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Mi porti sul computer le foto di novembre?");
  await screen.findByRole("button", { name: "Copia" });
  await user.click(screen.getByRole("button", { name: "Sposta" }));
  await screen.findByText("Di quale anno?");
  await ask("No, copia");
  await screen.findByText("Di quale anno?");
  expect(calls).not.toContain("scan_files");
  expect(calls).not.toContain("transfer_plan");
  await ask("2026");
  await screen.findByText("2 files selected");
  await waitFor(() => expect(screen.getByRole("button", { name: "Copy" }).getAttribute("aria-pressed")).toBe("true"));
  expect(screen.getByLabelText<HTMLInputElement>(/IMG_20261101/).checked).toBe(true);
  expect(screen.getByLabelText<HTMLInputElement>(/IMG_20261130/).checked).toBe(true);
  expect(screen.queryByLabelText(/IMG_20261031|IMG_20261201|VID_20261115/)).toBeNull();
  expect(calls).not.toContain("transfer_run");
}, 16000);

test("a fresh search discards pending action and year choices", async () => {
  const { ask, calls, user } = workspace("en", undefined, "calendar");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Bring November photos to the PC");
  await screen.findByText("Copy or move the files?");
  await ask("Move");
  await screen.findByText("Which year?");
  await ask("Show videos");
  await screen.findByLabelText(/VID_20261115/);
  expect(screen.queryByText("Which year?")).toBeNull();
  await user.click(screen.getByLabelText(/VID_20261115/));
  await screen.findByText("1 file selected");
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("transfer_run");
}, 12000);

test("a novel file type needs an editable local meaning choice before any scan", async () => {
  const question = "Show the five largest dreamreel files";
  const { candidate } = JSON.parse(readFileSync(resolve(plugin, "tests/fixtures/structured-requests/ranking.json"), "utf8"));
  const expected = JSON.parse(readFileSync(resolve(plugin, "tests/fixtures/structured-requests/review.json"), "utf8")).largest.expected;
  const online = vi.fn(async () => {
    // Use the real plugin to bind an unverified reading to the original words.
    const { interpretation } = JSON.parse(cli(["--serial=FAKE123", "assistant", "propose"],
      { question, candidate }, "structured")).data;
    return { status: "clarify", reason: "unverified_meaning", provider: "codex", billing: "plan",
      interpretation, shared: { question }, usage: { input_tokens: 3, output_tokens: 2, total_tokens: 5 } };
  });
  const { ask, calls, user } = workspace("en", online, "structured");
  await screen.findByText("FAKE123", { selector: "strong" });
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await ask(question);
  await screen.findByText(/Use only these filters.*Videos.*Largest files.*5/);
  expect(screen.getByDisplayValue(question)).toBeTruthy();
  expect(calls).not.toContain("scan_files");
  await user.type(screen.getByDisplayValue(question), " from 2024");
  expect(screen.queryByText(/Use only these filters/)).toBeNull();
  expect(calls).not.toContain("scan_files");
  await ask(question);
  await user.click(await screen.findByRole("button", { name: "Show files" }));
  await screen.findByText("5 files · 367 B");
  expect(Array.from(document.querySelectorAll(".file-entry strong"), node => node.textContent))
    .toEqual(expected.files.map((path: string) => path.split("/").pop()));
  expect(online).toHaveBeenCalledTimes(2);
  expect(calls).not.toContain("edit_selection");
  expect(calls).not.toContain("transfer_plan");
  expect(calls).not.toContain("assistant_phrases");
  await user.click(screen.getByRole("button", { name: "Conversations" }));
  await user.click(screen.getByText("Saved phrases"));
  await waitFor(() => expect(screen.getByLabelText<HTMLInputElement>("Phrase").value).toBe(question));
  await user.click(screen.getByText("Review meaning"));
  await user.click(await screen.findByText("This is what I mean"));
  expect(readdirSync(home!)).not.toContain("phrases");
  await user.click(screen.getByText("Remember phrase"));
  await screen.findByText("show the five largest … files");
  expect(calls.filter(command => command === "scan_files")).toHaveLength(1);
  expect(online).toHaveBeenCalledTimes(2);
}, 20000);

function scriptedProvider(provider: string, billing: string) {
  return async (request: unknown) => JSON.parse(execFileSync("python3",
    [resolve(plugin, "tests/fixtures/bridge/assisted.py"), provider, billing], {
      env: { ...process.env, MOBILE_OPTIMIZER_HOME: home },
      input: JSON.stringify(request), encoding: "utf8", stdio: "pipe",
    })).data;
}

describe.each(["it", "en"] as const)("ranking replay in %s", language => {
  const fixtures = resolve(plugin, "tests/fixtures/structured-requests");
  const expected = JSON.parse(readFileSync(resolve(fixtures, "review.json"), "utf8")).largest.expected;
  const local = JSON.parse(readFileSync(resolve(fixtures, "holdout.json"), "utf8")).largest[language][0];
  const novel = language === "en" ? "Show the five bulkiest videos" : "Mostrami i cinque video più voluminosi";

  test.each([["offline", ""], ["codex", "plan"], ["codex", "api"], ["claude", "api"]])("%s %s", async (provider, billing) => {
    const online = vi.fn(scriptedProvider(provider, billing));
    const { ask, calls, user } = workspace("en", online, "structured");
    await screen.findByText("FAKE123", { selector: "strong" });
    if (billing) {
      await user.click(screen.getByText("Connect assistant"));
      if (billing === "api") {
        await user.selectOptions(screen.getByLabelText("Provider"), provider);
        await user.selectOptions(screen.getByLabelText("Billing"), billing);
        await user.type(screen.getByLabelText("Personal API key"), "invented");
        await user.click(screen.getByText("Use key for this session"));
      } else {
        await user.click(screen.getByText("Continue with ChatGPT"));
      }
    }
    const finish = billing ? measureRequest("1", "19") : measureRequest();
    await ask(billing ? novel : local);
    if (billing) {
      await screen.findByText(novel, { selector: ".disclosure-question" });
      expect(calls).not.toContain("scan_files");
      await user.click(screen.getByRole("button", { name: language === "it" ? "Invia una volta" : "Send once" }));
    }
    await screen.findByText("5 files · 367 B");
    checkVideoRanking(expected.files);
    expect(calls.some(c => /edit_selection|transfer_plan|transfer_run|delete_/.test(c))).toBe(false);
    expect(online).toHaveBeenCalledTimes(billing ? 2 : 0); // Disclosure preview and consent.
    const metrics = finish();
    expect(metrics.clicks).toBe(billing ? 1 : 0);
    console.info("Ranking", language, provider, billing, metrics);
  }, 15000);
});

describe("assisted transfer", () => {
  const question = "Copy the two heaviest images to NAS";
  const scripted = scriptedProvider("codex", "plan");

  test("discloses only filters and rebinds locally before preparing the exact copy", async () => {
    const online = vi.fn(scripted);
    const { ask, calls, user } = workspace("en", online, "camera-copy");
    const archive = registerNAS();
    await screen.findByText("FAKE123", { selector: "strong" });
    await user.click(screen.getByText("Connect assistant"));
    await user.click(screen.getByText("Continue with ChatGPT"));
    await ask(question);
    const preview = await screen.findByText("the two heaviest images", { selector: ".disclosure-question" });
    expect(preview.closest("section")!.textContent).not.toMatch(/Copy|NAS|FAKE123/);
    expect(calls).not.toContain("scan_files");
    await user.click(screen.getByRole("button", { name: "Send once" }));
    const panel = (await screen.findByText("Copy 2 files")).closest(".transfer-actions")!;
    expect(panel.textContent).toContain("unknown.png");
    expect(panel.textContent).toContain("IMG_20240501.jpg");
    expect(panel.textContent).toContain("11 B");
    expect(online).toHaveBeenCalledTimes(2);
    expect(calls.filter(c => c === "assistant_request")).toHaveLength(4); // Connect, preview, dispatch, offline.
    expect(calls).not.toContain("transfer_run");
    expect(calls).not.toContain("delete_run");
    expect(readdirSync(archive)).toEqual([]);
  }, 15000);

  test("a local operation choice survives the provider preview", async () => {
    const { ask, calls, user } = workspace("en", scripted, "camera-copy");
    const archive = registerNAS();
    await screen.findByText("FAKE123", { selector: "strong" });
    await user.click(screen.getByText("Connect assistant"));
    await user.click(screen.getByText("Continue with ChatGPT"));
    await ask(question.replace("Copy", "Transfer"));
    await user.click(await screen.findByRole("button", { name: "Copy" }));
    expect(calls).not.toContain("scan_files");
    await user.click(await screen.findByRole("button", { name: "Send once" }));
    await screen.findByText("Copy 2 files");
    expect(calls).not.toContain("transfer_run");
    expect(readdirSync(archive)).toEqual([]);
  }, 15000);

  test.each(["offline", "declined"])("offers unsubmitted editable filters when %s", async mode => {
    const online = vi.fn(scripted);
    const { ask, calls, user } = workspace("en", online, "camera-copy");
    await screen.findByText("FAKE123", { selector: "strong" });
    if (mode === "declined") {
      await user.click(screen.getByText("Connect assistant"));
      await user.click(screen.getByText("Continue with ChatGPT"));
    }
    await ask(question);
    if (mode === "declined") await user.click(await screen.findByText("Don’t send"));
    expect(screen.getByDisplayValue(question)).toBeTruthy();
    expect(calls).not.toContain("scan_files");
    await user.click(await screen.findByRole("button", { name: /Edit filters.*Images.*Largest files.*2/ }));
    const select = await screen.findByLabelText<HTMLSelectElement>("Category");
    expect(select.value).toBe("image");
    expect(select.closest("details")?.open).toBe(true);
    expect(screen.getByLabelText<HTMLInputElement>("How many").value).toBe("2");
    expect(calls).not.toContain("edit_selection");
    expect(calls).not.toContain("filter_files");
    expect(calls).not.toContain("transfer_plan");
    expect(online).toHaveBeenCalledTimes(mode === "declined" ? 1 : 0);
  }, 12000);
});

test("yearly file totals keep their scope, scan time and marks independently of saved capacity", async () => {
  const { ask, calls } = workspace("en", undefined, "history");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Select screenshots");
  const file = await screen.findByLabelText<HTMLInputElement>(/Example.png/);
  await waitFor(() => expect(file.checked).toBe(true));
  await ask("How much space will videos from 2025 use?");
  await screen.findByText(/In total, 0 files use 0 bytes.*2025-01-01 – 2025-12-31.*Scanned at /);
  await ask("Quanti GB occupano le foto del 2024?");
  await screen.findByText(/In totale, 4 file occupano 40 byte.*2024-01-01 – 2024-12-31.*Scansione del /);
  await ask("Quanto spazio libero avevo ieri?");
  await screen.findByText(/Nessuna misura salvata/);
  expect(file.checked).toBe(true);
  expect(calls.filter(action => action === "scan_files")).toHaveLength(1);
  expect(calls.filter(action => action === "edit_selection")).toHaveLength(1);
  expect(calls.filter(action => action === "assistant_request")).toHaveLength(3);
}, 15000);

test.each(["it", "en"] as const)("videos to photos to PDFs and copy them across tabs in %s", async locale => {
  const it = locale === "it";
  const online = vi.fn();
  const { ask, calls, user } = workspace(locale, online, "formats", { dark: it });
  expect(document.documentElement.dataset.theme).toBe(it ? "dark" : "light");
  const overview = () => user.click(screen.getByRole("button", { name: it ? "Panoramica" : "Overview" }));
  const rows = () => Array.from(document.querySelectorAll(".file-entry"), entry => entry.getAttribute("data-file-id"));
  const marked = () => Array.from(document.querySelectorAll(".file-mark:checked + .file-entry"), entry => entry.getAttribute("data-file-id"));
  const chips = () => screen.getByLabelText(it ? "Filtri attivi" : "Active filters");
  const heading = () => document.querySelector(".file-request q")?.textContent;
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask(it ? "Mostrami i 5 video più grandi" : "Show the 5 largest videos");
  await user.click(await screen.findByLabelText(/VID_unknown.mp4/));
  expect(marked()).toHaveLength(1);
  await overview();
  await ask(it ? "Mostrami le ultime 5 foto" : "Show the latest 5 photos");
  await user.click(await screen.findByLabelText(/photo_1.jpg/));
  expect(document.querySelectorAll(".file-grid .file-entry")).toHaveLength(5);
  expect(chips().textContent).toContain(it ? "Più recenti · 5" : "Most recent · 5");
  expect(marked()).toEqual([rows()[1]]);
  const pdf = it ? "Ci sono dei PDF?" : "Are there any PDFs?";
  await ask(pdf);
  await screen.findByText(it ? "Ho trovato 2 PDF (200 byte)." : "I found 2 PDFs (200 bytes).");
  const ids = JSON.parse(cli(["--serial=FAKE123", "files", "scan", "--extension", "pdf"], undefined, "formats"))
    .data.files.map((file: { id: string }) => file.id);
  expect(heading()).toBe(pdf);
  expect(chips().textContent).toBe(".pdf");
  expect(rows()).toEqual(ids);
  expect(marked()).toEqual([]);
  expect(document.querySelector(".file-grid")).toBeNull();
  await user.click(document.querySelector<HTMLButtonElement>(".file-entry")!);
  await user.keyboard("{ArrowDown}");
  expect(document.activeElement?.getAttribute("data-file-id")).toBe(ids[1]);
  expect(screen.getByText(it ? "Apri PDF" : "Open PDF")).toBeTruthy();
  await ask(pdf);
  expect(screen.queryByText(it ? "Apri PDF" : "Open PDF")).toBeNull();
  expect(document.querySelector(".file-entry[aria-current]")?.getAttribute("data-file-id")).toBe(ids[0]);
  await overview();
  const copy = it ? "Copiali" : "Copy them";
  await ask(copy);
  await screen.findByText(it ? "Scegli cartella" : "Choose folder");
  expect(heading()).toBe(copy);
  expect(rows()).toEqual(ids);
  expect(marked()).toEqual(ids);
  expect(screen.getByRole("button", { name: it ? "Copia" : "Copy" }).getAttribute("aria-pressed")).toBe("true");
  expect(calls.filter(action => action === "scan_files")).toHaveLength(1);
  expect(calls.filter(action => /transfer_plan|transfer_run|delete_/.test(action))).toEqual([]);
  expect(online).not.toHaveBeenCalled();
}, 20000);

test("failed initial scan explains the cause without reporting zero matches", async () => {
  const { ask, calls } = workspace("en", undefined, "offline");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Mostra i video");
  expect((await screen.findByRole("alert")).textContent).toContain("Telefono disconnesso");
  expect(screen.queryByText("No files found")).toBeNull();
  expect(calls).not.toContain("filter_files");
});

test("failed rescan retains the last results and manual checks", async () => {
  const { ask, calls, user, changeFiles } = workspace("it", undefined, "partial");
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Mostra i video");
  await user.click(await screen.findByLabelText(/Found.mp4/));
  await ask("Sposta tutti i video");
  const prompt = await screen.findByRole("alert");
  expect(prompt.textContent).toContain("accesso negato");
  changeFiles("offline");
  await user.click(prompt.querySelectorAll("button")[1]);
  await screen.findByText(/Telefono disconnesso/);
  expect(screen.getByText("Risultati precedenti").parentElement?.textContent).toContain("Mostra i video");
  expect(screen.getByLabelText<HTMLInputElement>(/Found.mp4/).checked).toBe(true);
  expect(calls).not.toContain("transfer_plan");
});

test.each(["clarification", "error", "selection"])("late filter cannot replace a newer %s", async outcome => {
  let release!: () => void;
  const delay: { filter?: Promise<void> } = {};
  const { ask, calls } = workspace("en", undefined, "formats", delay);
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Are there any PDFs?");
  await screen.findByText("I found 2 PDFs (200 bytes).");
  delay.filter = new Promise<void>(resolve => { release = resolve; });
  await ask("Show videos");
  await screen.findByText("Finding matching files…");
  delay.filter = undefined;
  await ask(outcome === "clarification" ? "Bring November photos to the PC" :
    outcome === "error" ? "What next?" : "Select them");
  await act(async () => release());
  if (outcome === "clarification") expect(screen.getByText("Copy or move the files?")).toBeTruthy();
  if (outcome === "error") expect(screen.getByText("Previous results")).toBeTruthy();
  expect(screen.getByLabelText("Active filters").textContent).toContain(".pdf");
  expect(document.querySelectorAll(".file-mark:checked")).toHaveLength(outcome === "selection" ? 2 : 0);
  expect(calls.filter(action => /transfer_|delete_/.test(action) && action !== "transfer_pending")).toEqual([]);
}, 12000);

test("a ranking typo can be edited or confirmed before reviewing a copy", async () => {
  const { ask, calls, user } = workspace("en", scriptedProvider("codex", "plan"), "camera-copy");
  const archive = registerNAS();
  await screen.findByText("FAKE123", { selector: "strong" });
  await user.click(screen.getByText("Connect assistant"));
  await user.click(screen.getByText("Continue with ChatGPT"));
  await ask("copia le ultimie 5 foto");
  await screen.findByText("Intendevi «copia le ultime 5 foto»?");
  expect(screen.queryByText(/Prova una ricerca come/)).toBeNull();
  await user.click(screen.getByRole("button", { name: "Modifica" }));
  const field = screen.getByDisplayValue("copia le ultimie 5 foto");
  expect(document.activeElement).toBe(field);
  expect(screen.queryByText(/Intendevi/)).toBeNull();
  await user.type(field, " sulla nas{Enter}");
  await screen.findByText("Intendevi «copia le ultime 5 foto sulla nas»?");
  expect(calls).not.toContain("scan_files");
  expect(calls).not.toContain("transfer_plan");
  await user.click(screen.getByRole("button", { name: "Sì, procedi" }));
  await screen.findByText("Copy 5 files", {}, { timeout: 4000 });
  expect(screen.getByText("5 files selected")).toBeTruthy();
  expect(screen.queryByText(/Intendevi/)).toBeNull();
  expect(screen.queryByDisplayValue(/copia le/)).toBeNull();
  expect(calls).not.toContain("transfer_run");
  expect(calls).not.toContain("delete_run");
  expect(readdirSync(archive)).toEqual([]);
}, 15000);

test("maintenance requests reuse manual controls and keep unrelated marks", async () => {
  const { ask, calls, user } = workspace("en", undefined, "help");
  await screen.findByText("FAKE123", { selector: "strong" });
  await user.click(screen.getByRole("button", { name: "Files" }));
  const file = await screen.findByLabelText<HTMLInputElement>(/Example.png/);
  await user.click(file);
  await waitFor(() => expect(file.checked).toBe(true));
  await ask("Quali app non uso da sei mesi?");
  const days = await screen.findByLabelText<HTMLInputElement>("Minimum days since use");
  expect(Number(days.value)).toBeGreaterThanOrEqual(181);
  expect(Number(days.value)).toBeLessThanOrEqual(184);
  expect(screen.getByText(/Usage unknown · [1-9]/)).toBeTruthy();
  await user.clear(days);
  await user.type(days, "60");
  expect(screen.getByText("Messenger")).toBeTruthy();
  await ask("Open app caches");
  await screen.findByRole("button", { name: "App caches", expanded: true });
  await ask("Open diagnostic history for the last 7 days");
  expect((await screen.findByText("7 days")).getAttribute("aria-pressed")).toBe("true");
  await ask("Apri salute");
  await screen.findByRole("heading", { name: "Health" });
  await ask("Mostra le prestazioni");
  await screen.findByRole("heading", { name: "Performance" });
  await ask("Show unused apps for 59 days");
  expect((await screen.findByLabelText<HTMLInputElement>("Minimum days since use")).value).toBe("59");
  await user.click(screen.getByRole("button", { name: "Files" }));
  expect(screen.getByLabelText<HTMLInputElement>(/Example.png/).checked).toBe(true);
  expect(calls.filter(item => item === "app_inventory")).toHaveLength(1);
  expect(calls.filter(item => item === "cleanup_plan")).toHaveLength(1);
  expect(calls.filter(item => item === "edit_selection")).toHaveLength(1);
  expect(calls).not.toContain("storage_report");
  expect(calls).not.toContain("assistant_request");
  expect(calls.filter(item => /apply|_run|_change/.test(item))).toEqual([]);
}, 15000);

test("late maintenance request cannot replace manual app filters", async () => {
  let reply!: () => void;
  const history = new Promise<void>(resolve => { reply = resolve; });
  const { ask, user } = workspace("en", undefined, "help", { history });
  await user.click(await screen.findByRole("button", { name: "Apps" }));
  await user.click(screen.getByText("List apps"));
  const search = await screen.findByRole("searchbox");
  await ask("Show unused apps for 180 days");
  await user.type(search, "Messenger");
  await act(async () => reply());
  expect(await screen.findByText(/Your view has changed/)).toBeTruthy();
  expect(screen.getByDisplayValue("Messenger")).toBeTruthy();
  expect(screen.queryByLabelText("Minimum days since use")).toBeNull();
});

test("combined goal uses the real local parser and preserves photo exclusions in the engine", async () => {
  const { ask, calls } = workspace("it", undefined, "structured", { dark: true });
  await screen.findByText("FAKE123", { selector: "strong" });
  await ask("Liberami 10 GB senza toccare le foto");
  await screen.findByText(/File · Completa.*App installate · Non disponibile/);
  expect((screen.getByLabelText("/sdcard/DCIM/Camera/test.jpg") as HTMLSelectElement).disabled).toBe(true);
  expect((screen.getByLabelText("/sdcard/Movies/test.mp4") as HTMLSelectElement).disabled).toBe(false);
  expect((screen.getByLabelText("Conserva le foto") as HTMLInputElement).checked).toBe(true);
  expect((screen.getByLabelText("Obiettivo di spazio (GB)") as HTMLInputElement).value).toBe("10");
  expect(screen.getByText(/Mancano · 10/)).toBeTruthy();
  expect(calls.filter(action => /space_|assistant_request|ask_history/.test(action))).toEqual(["ask_history", "space_plan"]);
}, 12000);
