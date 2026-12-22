import { invoke } from "@tauri-apps/api/core";
import type { StorageReport } from "./storageReport";
import type { Criteria } from "./fileFilters";
import type { FileMeasurement } from "./fileTotals";
import type { DestinationKind } from "./transferBridge";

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

export interface SearchRequest {
  version: 1;
  kind: "request";
  action: "show";
  scope: "library";
  criteria: { [K in Exclude<keyof Criteria, "review_media" | "name" | "exact_name">]?: NonNullable<Criteria[K]> };
}

interface SearchEvidence {
  serial: string;
  measured_at: string;
  coverage: "complete" | "partial";
  gap_count: number;
  count: number;
  bytes: number;
  uncertain: number;
  files: NonNullable<FileMeasurement["view"]>["files"];
}

export type FileProposal =
  | { action: "show"; criteria: Criteria }
  | { action: "total"; criteria: Criteria }
  | { action: "select" | "add" | "narrow"; criteria: Criteria; within_results?: boolean }
  | { action: "prepare"; scope?: "visible" | "marked"; operation: "copy" | "move" | "delete"; destination_alias?: string; destination_kind?: DestinationKind; target_bytes?: number; delete_category?: "screenshot"; criteria?: Criteria }
  | { action: "undo" };
export type Proposal = FileProposal | { action: "explain" }
  | { action: "measure"; scope: "visible" | "marked" }
  | { action: "navigate"; view: "overview" | "storage" | "files" };

export interface Interpretation {
  action: "show" | "select" | "narrow";
  criteria: SearchRequest["criteria"];
  review: string;
}

interface VerifiedFilters {
  criteria: SearchRequest["criteria"];
  binding: string;
}

export interface AssistantResult {
  verified_filters?: VerifiedFilters;
  editable_filters?: SearchRequest["criteria"];
  interpretation?: Interpretation;
  status: string;
  failure?: string;
  requested_model?: string;
  version?: 1;
  reason?: "ready" | "invalid_candidate" | "unverified_meaning" | "unsupported" | "device_unavailable" | "result_limit"
    | "incomplete" | "incompatible" | "unfamiliar" | "unrelated" | "ambiguous" | "typo";
  previous_question?: string;
  missing?: "year" | "action" | "limit";
  response_language?: "it" | "en";
  host_usage?: null;
  evidence?: SearchEvidence;
  answer?: string;
  investigation?: {
    kind: "slowness" | "reclaim";
    checks: { files?: { status: string; view?: FileMeasurement["view"] } };
  };
  choices?: { label: string; reply: string }[];
  provider: Provider | null;
  billing: Billing | null;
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

/** Recheck the original identities in the active scan before changing the view. */
export function measuredView(result: AssistantResult, serial?: string): FileMeasurement["view"] {
  const { evidence, proposal } = result;
  if (!evidence) {
    if (result.host_usage === null && result.status === "proposed" && proposal?.action === "show") throw "malformed";
    return;
  }
  const limit = proposal?.action === "show" ? proposal.criteria.largest ?? proposal.criteria.latest : undefined;
  if (result.shared || result.provider || result.billing || result.host_usage !== null ||
      result.version !== 1 || result.reason !== "ready" || result.status !== "proposed" ||
      result.budget?.calls !== 0 || proposal?.action !== "show" ||
      (limit != null && (!Number.isSafeInteger(limit) || limit < 1 || limit > 9999)) ||
      evidence.serial !== serial || !["complete", "partial"].includes(evidence.coverage) ||
      !Array.isArray(evidence.files) || evidence.count !== evidence.files.length ||
      evidence.count > (limit ?? 50_000) || !Number.isSafeInteger(evidence.bytes) ||
      evidence.files.some(file => !/^[0-9a-f]{64}$/.test(file.id) ||
        !Number.isSafeInteger(file.size) || file.size < 0 || !Number.isSafeInteger(file.modified) || file.modified < 0) ||
      new Set(evidence.files.map(file => file.id)).size !== evidence.count ||
      evidence.files.reduce((sum, file) => sum + file.size, 0) !== evidence.bytes) throw "malformed";
  return { criteria: proposal.criteria, files: evidence.files };
}

export function requestAssistant(
  provider: Provider, billing: Billing, key: string,
  request: { action: "connect" | "models" } | { action: "candidate"; serial: string; question: string; candidate: SearchRequest }
    | { action: "explain"; question: string; report: Measurement; model?: string; consent?: string; token_limit?: number; budget?: Budget }
    | { action: "propose"; online: boolean; question: string; report: Measurement | Pick<Measurement, "serial">; model?: string; consent?: string; token_limit?: number; budget?: Budget; criteria?: Criteria;
        selection_count: number; visible_count?: number; same_set?: boolean; previous_question?: string; interpretation?: Interpretation; verified_filters?: VerifiedFilters },
  requestId?: string,
) {
  if (request.action === "candidate") {
    return invoke<AssistantResult>("assistant_request", {
      provider, billing, requestId, apiKey: null, request: { ...request, candidate: JSON.stringify(request.candidate) },
    });
  }
  return invoke<AssistantResult>("assistant_request", {
    provider, billing, requestId, apiKey: billing === "api" && !(request.action === "propose" && !request.online) ? key : null, request,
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
