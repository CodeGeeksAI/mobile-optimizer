import { Channel, invoke } from "@tauri-apps/api/core";
import type { FileIdentity, FileSelection } from "./useSelection";

export type Mode = "copy" | "move";
export type DestinationKind = "network" | "computer";
export type Destination = { serial: string; destination: string | null; free_bytes: number | null };
type Outcome = "ready" | "changed" | "missing" | "copied" | "archived" | "collision"
  | "unavailable" | "full" | "unverified" | "pending";
type Removal = "retained" | "removed" | "missing" | "uncertain" | "refused";
export type Item = FileIdentity & { target: string; outcome: Outcome; removal?: Removal | null };
export type Progress = { serial: string; plan: string; done: number; count: number; item: Item };
export type Transfer = {
  serial: string; plan: string; mode: Mode; destination: string; estimate: number;
  status: "preview" | "dry_run" | "complete" | "partial" | "paused"; count: number; bytes: number; copied_bytes?: number;
  cause?: "stopped" | Outcome | Removal | null;
  free_bytes: number | null; items: Item[]; alias?: string | null; capacity_bytes?: number | null;
  archive_label?: string | null;
  destination_kind?: DestinationKind | null; destination_name?: string | null;
  phone_free_before: number | null; phone_free_after: number | null; measured_change_bytes: number | null;
};

export const chooseFolder = () => invoke<string | null>("choose_folder");
export const stopTransfer = ({ serial, mode, plan }: Transfer) =>
  invoke<void>("transfer_stop", { serial, mode, plan });

export async function savedDestination(serial: string, change?: string | null) {
  const result = await invoke<Destination>("transfer_destination", {
    serial, remember: change ?? null, forget: change === null,
  });
  if (result.serial !== serial) throw new Error("invalid_profile");
  return result;
}

export async function review(selection: FileSelection, mode: Mode, destination?: string, alias?: string, label?: string, kind?: DestinationKind) {
  const { serial } = selection;
  if (alias !== undefined && (!alias.trim() || destination !== undefined)) throw new Error("invalid_destination");
  if (kind && !alias) throw new Error("invalid_destination");
  const result = await invoke<Transfer>("transfer_plan", { serial, mode, selection, destination, alias, label, kind });
  if ((result.alias ?? undefined) !== alias ||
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

export async function confirmTransfer(preview: Transfer, progress: (event: Progress) => void) {
  if (preview.status !== "preview" && preview.status !== "dry_run") throw new Error("invalid_plan");
  const { serial, plan, mode } = preview;
  const events = new Channel<Progress>();
  events.onmessage = event => {
    if (event.serial === serial && event.plan === plan) progress(event);
  };
  const result = await invoke<Transfer>("transfer_run", { serial, plan, mode, resume: preview.status === "dry_run", confirm: true, events });
  if (result.serial !== serial || result.plan !== plan || result.mode !== mode ||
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

export async function reviewResume(serial: string, job: Reference) {
  const { plan, mode } = job;
  const result = await invoke<Transfer>("review_resume", { serial, plan, mode });
  if (result.serial !== serial || result.plan !== plan || result.mode !== mode || result.status !== "dry_run" ||
      result.destination !== job.destination || result.count !== job.count || result.bytes !== job.bytes) {
    throw new Error("invalid_report");
  }
  return result;
}
