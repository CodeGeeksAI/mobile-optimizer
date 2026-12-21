import { Channel, invoke } from "@tauri-apps/api/core";
import type { FileIdentity, FileSelection } from "./useSelection";

export type Mode = "copy" | "move";
export type Destination = { serial: string; destination: string | null; free_bytes: number | null };
type Outcome = "ready" | "changed" | "missing" | "copied" | "archived" | "collision"
  | "unavailable" | "full" | "unverified" | "pending";
type Removal = "retained" | "removed" | "missing" | "uncertain" | "refused";
export type Item = FileIdentity & { target: string; outcome: Outcome; removal?: Removal | null };
export type Progress = { serial: string; plan: string; done: number; count: number; item: Item };
export type Transfer = {
  serial: string; plan: string; mode: Mode; destination: string; estimate: number;
  status: "preview" | "dry_run" | "complete" | "paused"; count: number; bytes: number;
  free_bytes: number | null; items: Item[];
  phone_free_before: number | null; phone_free_after: number | null; measured_change_bytes: number | null;
};

export const chooseFolder = () => invoke<string | null>("choose_folder");

export async function savedDestination(serial: string, change?: string | null) {
  const result = await invoke<Destination>("transfer_destination", {
    serial, remember: change ?? null, forget: change === null,
  });
  if (result.serial !== serial) throw new Error("invalid_profile");
  return result;
}

export async function review(selection: FileSelection, mode: Mode, destination?: string) {
  const { serial } = selection;
  const result = await invoke<Transfer>("transfer_plan", { serial, mode, selection, destination });
  if (result.status !== "preview" || result.serial !== serial || result.mode !== mode ||
    result.items.length !== selection.count || result.items.some((item, index) => {
      const file = selection.files[index];
      return item.id !== file.id || item.path !== file.path || item.modified !== file.modified || item.size !== file.size;
    })) throw new Error("invalid_plan");
  return result;
}

export async function confirmTransfer(preview: Transfer, progress: (event: Progress) => void) {
  const { serial, plan, mode } = preview;
  const events = new Channel<Progress>();
  events.onmessage = event => {
    if (event.serial === serial && event.plan === plan) progress(event);
  };
  const result = await invoke<Transfer>("transfer_run", { serial, plan, mode, resume: preview.status === "dry_run", confirm: true, events });
  if (result.serial !== serial || result.plan !== plan || result.mode !== mode) throw new Error("invalid_report");
  return result;
}

export type Job = Pick<Transfer, "mode" | "plan" | "count" | "bytes" | "destination"> & {
  done: number; available: boolean;
};

export async function pendingTransfers(serial: string) {
  const result = await invoke<{serial: string; jobs: Job[]}>("transfer_pending", { serial });
  if (result.serial !== serial) throw new Error("invalid_profile");
  return result.jobs;
}

export async function reviewResume(serial: string, job: Job) {
  const { plan, mode } = job;
  const result = await invoke<Transfer>("review_resume", { serial, plan, mode });
  if (result.serial !== serial || result.plan !== plan || result.mode !== mode || result.status !== "dry_run") {
    throw new Error("invalid_report");
  }
  return result;
}
