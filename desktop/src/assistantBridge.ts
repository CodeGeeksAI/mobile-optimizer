import { invoke } from "@tauri-apps/api/core";
import type { StorageReport } from "./storageReport";
import type { Criteria } from "./fileFilters";
import type { FileMeasurement } from "./fileTotals";

export type Provider = "codex" | "claude";
export type Billing = "plan" | "api";
export type Measurement = Pick<StorageReport, "serial" | "total_bytes" | "free_bytes"> & {
  phone_name?: string;
  phone_model?: string;
  files?: Pick<StorageReport["files"], "status" | "categories">;
  measured_at?: string;
  historical?: boolean;
};

export interface Usage {
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  estimatedTotal?: number;
}

export interface Budget {
  token_limit: number;
  tokens: number;
  calls: number;
  wait_ms: number;
  consultations: number;
  correcting: boolean;
  corrected: boolean;
}

export type LimitReason = "tokens" | "calls" | "wait" | "correction" | "provider" | "consultations";

export interface ModelOption { id: string; name: string }

export type FileProposal =
  | { action: "show"; criteria: Criteria }
  | { action: "total"; criteria: Criteria }
  | { action: "select" | "add" | "narrow"; criteria: Criteria; within_results?: boolean }
  | { action: "prepare"; scope?: "visible" | "marked"; operation: "copy" | "move" | "delete"; destination_alias?: string; target_bytes?: number; delete_category?: "screenshot"; criteria?: Criteria }
  | { action: "undo" };
export type Proposal = FileProposal | { action: "explain" }
  | { action: "measure"; scope: "visible" | "marked" }
  | { action: "navigate"; view: "overview" | "storage" | "files" };

export interface AssistantResult {
  status: string;
  answer?: string;
  investigation?: {
    kind: "slowness" | "reclaim";
    checks: { files?: { status: string; view?: FileMeasurement["view"] } };
  };
  choices?: { label: string; reply: string }[];
  provider: Provider;
  billing: Billing;
  model?: string;
  disclosure_id?: string;
  recipient?: string;
  proposal?: Proposal;
  learned?: boolean;
  shared?: { question: string; total_bytes?: number; free_bytes?: number; measured_at?: string; coverage?: string; categories?: { name: string; count: number; bytes: number }[] };
  usage?: Usage;
  budget?: Budget;
  limit_reason?: LimitReason;
  partial?: string;
  models?: ModelOption[];
  estimated_cost_usd?: number | null;
}

export function requestAssistant(
  provider: Provider, billing: Billing, key: string,
  request: { action: "connect" | "models" } | { action: "explain"; question: string; report: Measurement; model?: string; consent?: string; token_limit?: number; budget?: Budget }
    | { action: "propose"; online: boolean; question: string; report: Measurement; model?: string; consent?: string; token_limit?: number; budget?: Budget; criteria?: Criteria;
        selection_count: number; visible_count?: number; same_set?: boolean; previous_question?: string },
  requestId?: string,
) {
  return invoke<AssistantResult>("assistant_request", {
    provider, billing, requestId, apiKey: billing === "api" ? key : null, request,
  });
}

export async function savedCodexSession() {
  const result = await invoke<{ status: string }>("codex_status");
  return result.status === "connected";
}

export function cancelLogin() {
  return invoke<void>("cancel_login");
}

export function cancelAssistant(requestId: string) {
  return invoke<void>("cancel_assistant", { requestId });
}
