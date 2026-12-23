import { Channel, invoke } from "@tauri-apps/api/core";
import type { FileIdentity, FileSelection } from "./useSelection";

export type Mode = "copy" | "move";
export type Layout = "year-month" | "original" | "flat";
export type LayoutPreference = { serial: string; destination: string; binding: string; layout: Layout; inherited: boolean };
export type DestinationKind = "network" | "computer";
export type Destination = { serial: string; destination: string | null; free_bytes: number | null };
type Outcome = "ready" | "changed" | "missing" | "copied" | "archived" | "collision"
  | "unavailable" | "full" | "unverified" | "pending";
type Removal = "retained" | "removed" | "missing" | "uncertain" | "refused";
export type Item = FileIdentity & { target: string; outcome: Outcome; removal?: Removal | null };
type Phase = "destination" | "source" | "search" | "copy" | "verify" | "remove";
export type Progress = { serial: string; plan: string | null; done: number; count: number } &
  ({ phase: Phase; item?: never } | { item: Item; phase?: never });
export type ProgressState = { phase: Phase; done?: number; count?: number };
type Listener = (progress: ProgressState) => void;
export type Transfer = {
  duplicate_search?: boolean;
  layout?: Layout | null;
  serial: string; plan: string; mode: Mode; destination: string; estimate: number;
  status: "preview" | "dry_run" | "complete" | "partial" | "paused"; count: number; bytes: number; copied_bytes?: number;
  cause?: "stopped" | Outcome | Removal | null;
  free_bytes: number | null; items: Item[]; alias?: string | null; capacity_bytes?: number | null;
  archive_label?: string | null;
  destination_kind?: DestinationKind | null; destination_name?: string | null;
  phone_free_before: number | null; phone_free_after: number | null; measured_change_bytes: number | null;
};

export const chooseFolder = () => invoke<string | null>("choose_folder");
export async function duplicateSearch(enabled?: boolean) {
  const result = await invoke<boolean>("transfer_duplicate_search", { enabled: enabled ?? null });
  if (typeof result !== "boolean" || (enabled !== undefined && result !== enabled)) throw new Error("invalid_report");
  return result;
}
export const stopTransfer = ({ serial, mode, plan }: Transfer) =>
  invoke<void>("transfer_stop", { serial, mode, plan });

export async function defaultLayout(layout?: Layout) {
  const result = await invoke<Layout>("transfer_default_layout", { layout: layout ?? null });
  if (!["year-month", "original", "flat"].includes(result) || (layout && layout !== result)) throw new Error("invalid_report");
  return result;
}

export async function folderLayout(serial: string, destination: string, change?: Pick<LayoutPreference, "binding" | "layout">) {
  const result = await invoke<LayoutPreference>("transfer_layout", { serial, destination, ...change });
  if (result.serial !== serial || !result.destination || !result.binding || typeof result.inherited !== "boolean" ||
      !["year-month", "original", "flat"].includes(result.layout) ||
      (change && (change.layout !== result.layout || change.binding !== result.binding))) throw new Error("invalid_report");
  return result;
}

export async function savedDestination(serial: string, change?: string | null) {
  const result = await invoke<Destination>("transfer_destination", {
    serial, remember: change ?? null, forget: change === null,
  });
  if (result.serial !== serial) throw new Error("invalid_profile");
  return result;
}

// A resumed job reuses the plan ID. Only the channel for this invocation
// can update it, and even that channel expires when its promise settles.
export async function stream<T = Transfer>(command: "transfer_plan" | "review_resume" | "transfer_run" | "delete_plan" | "delete_run",
  args: { serial: string; plan?: string } & Record<string, unknown>, count: number, done?: number, notify?: Listener) {
  let active = true;
  let phase: Phase = command === "delete_plan" ? "source" : command === "delete_run"
    ? args.mode === "permanent" ? "remove" : "copy" : "destination";
  const events = new Channel<Progress>(event => {
    if (!active || event.serial !== args.serial || event.plan !== (args.plan ?? null) ||
        event.count !== count || event.done < (done ?? 0) || event.done > count) return;
    if (event.phase) phase = event.phase;
    done = event.done;
    notify?.({ phase, done, count });
  });
  notify?.({ phase, done, count });
  try {
    return await invoke<T>(command, { ...args, events });
  } finally {
    active = false;
  }
}

export async function review(selection: FileSelection, mode: Mode, destination?: string, alias?: string, label?: string, kind?: DestinationKind, progress?: Listener, layout?: Layout) {
  const { serial } = selection;
  if (alias !== undefined && (!alias.trim() || destination !== undefined)) throw new Error("invalid_destination");
  if (kind && !alias) throw new Error("invalid_destination");
  const result = await stream("transfer_plan", { serial, mode, selection, destination, alias, label, kind, layout },
    selection.count, 0, progress);
  if ((layout && result.layout !== layout) || (result.alias ?? undefined) !== alias ||
      (result.destination_kind ?? undefined) !== kind || (kind && !result.destination_name?.trim()) ||
      (label !== undefined && result.archive_label !== label.trim().normalize()) ||
      (alias !== undefined && (!result.capacity_bytes || result.free_bytes == null))) throw new Error("invalid_destination");
  if (result.status !== "preview" || result.serial !== serial || result.mode !== mode ||
    !result.plan || !result.destination || result.count !== selection.count || result.bytes !== selection.bytes ||
    result.items.length !== selection.count || result.items.some((item, index) => {
      const file = selection.files[index];
      return item.id !== file.id || item.path !== file.path || item.modified !== file.modified || item.size !== file.size;
    })) throw new Error("invalid_plan");
  return result;
}

export async function confirmTransfer(preview: Transfer, progress: Listener) {
  if (preview.status !== "preview" && preview.status !== "dry_run") throw new Error("invalid_plan");
  const { serial, plan, mode } = preview;
  const resume = preview.status === "dry_run";
  const result = await stream("transfer_run", { serial, plan, mode, resume, confirm: true },
    preview.count, resume ? undefined : 0, progress);
  if (result.serial !== serial || result.plan !== plan || result.mode !== mode ||
    result.duplicate_search !== preview.duplicate_search || result.layout !== preview.layout ||
    result.destination !== preview.destination || result.alias !== preview.alias ||
    result.destination_kind !== preview.destination_kind || result.destination_name !== preview.destination_name ||
    !["complete", "partial", "paused"].includes(result.status)) throw new Error("invalid_report");
  return result;
}

type Reference = Pick<Transfer, "mode" | "plan" | "count" | "bytes" | "destination" | "cause">;
export type Job = Reference & {
  done: number; available: boolean; copied_bytes: number;
};

export async function pendingTransfers(serial: string) {
  const result = await invoke<{serial: string; jobs: Job[]}>("transfer_pending", { serial });
  if (result.serial !== serial) throw new Error("invalid_profile");
  return result.jobs;
}

export async function reviewResume(serial: string, job: Reference & { done?: number }, progress?: Listener) {
  const { plan, mode } = job;
  const result = await stream("review_resume", { serial, plan, mode }, job.count, job.done, progress);
  if (result.serial !== serial || result.plan !== plan || result.mode !== mode || result.status !== "dry_run" ||
      result.destination !== job.destination || result.count !== job.count || result.bytes !== job.bytes) {
    throw new Error("invalid_report");
  }
  return result;
}
