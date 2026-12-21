import { invoke } from "@tauri-apps/api/core";
import type { StorageReport } from "./storageReport";
import type { Criteria } from "./fileFilters";

export type Provider = "codex" | "claude";
export type Billing = "plan" | "api";
export type Measurement = Pick<StorageReport, "serial" | "total_bytes" | "free_bytes"> & {
  files?: Pick<StorageReport["files"], "status" | "categories">;
  measured_at?: string;
  historical?: boolean;
};

export interface Usage {
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
}

export interface ModelOption { id: string; name: string }

export type FileProposal =
  | { action: "show" | "select" | "narrow"; criteria: Criteria }
  | { action: "prepare"; operation: "copy" | "move" | "delete"; target_bytes?: number; delete_category?: "screenshot"; criteria?: Criteria }
  | { action: "undo" };
export type Proposal = FileProposal | { action: "explain" }
  | { action: "navigate"; view: "overview" | "storage" | "files" };

export interface AssistantResult {
  status: string;
  answer?: string;
  provider: Provider;
  billing: Billing;
  model?: string;
  proposal?: Proposal;
  shared?: { question: string; total_bytes?: number; free_bytes?: number; measured_at?: string; coverage?: string; categories?: { name: string; count: number; bytes: number }[] };
  usage?: Usage;
  models?: ModelOption[];
  estimated_cost_usd?: number | null;
}

export function requestAssistant(
  provider: Provider, billing: Billing, key: string,
  request: { action: "connect" | "models" } | { action: "explain"; question: string; report: Measurement; model?: string }
    | { action: "propose"; online: boolean; question: string; report: Measurement; model?: string; criteria?: Criteria; selection_count: number },
) {
  return invoke<AssistantResult>("assistant_request", {
    provider, billing, apiKey: billing === "api" ? key : null, request,
  });
}

export async function savedCodexSession() {
  const result = await invoke<{ status: string }>("codex_status");
  return result.status === "connected";
}

export function cancelLogin() {
  return invoke<void>("cancel_login");
}
