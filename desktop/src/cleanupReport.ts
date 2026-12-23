import { invoke } from "@tauri-apps/api/core";
import { useState } from "react";

type Coverage = "complete" | "partial" | "unavailable";
export interface CleanupGroup {
  id: string;
  title: string;
  note: string;
  action: "delete-files" | "remove-folders" | "trim-caches";
  handling: "regenerable" | "review" | "personal" | "folders";
  contains_media: boolean;
  coverage: Coverage | "estimated";
  count: number | null;
  bytes: number | null;
}

export interface CleanupPlan {
  serial: string;
  measured_at: string;
  plan_id: string;
  coverage: Coverage;
  groups: CleanupGroup[];
}

export interface CleanupItem {
  id?: string;
  category?: string;
  path: string;
  size: number;
  modified: number | null;
}

export interface CleanupDetails {
  serial: string;
  group: CleanupGroup;
  items: CleanupItem[];
}

export function readCleanupGroup(plan: CleanupPlan, group: string, limit: number) {
  return invoke<CleanupDetails>("cleanup_group", {
    serial: plan.serial, planId: plan.plan_id, group, limit,
  });
}

// Keep this in the phone/session-keyed view so leaving a report never grants approval.
export function useCleanup(serial: string, snapshot?: CleanupPlan, invalidate?: () => void) {
  const [plan, setPlan] = useState<CleanupPlan | null>();
  const [status, setStatus] = useState<"idle" | "loading" | "failed">("idle");

  async function measure() {
    if (status === "loading") return;
    setStatus("loading");
    setPlan(null);
    try {
      const result = await invoke<CleanupPlan>("cleanup_plan", { serial });
      if (result.serial !== serial || !result.plan_id || !Number.isFinite(Date.parse(result.measured_at))) {
        throw new Error("invalid_report");
      }
      setPlan(result);
      setStatus("idle");
    } catch {
      setStatus("failed");
    }
  }

  return { plan: plan === undefined ? snapshot : plan ?? undefined, status, measure, invalidate: () => {
    setPlan(null);
    invalidate?.();
  } };
}

export type CleanupState = ReturnType<typeof useCleanup>;
