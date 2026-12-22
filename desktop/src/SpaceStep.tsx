import { invoke } from "@tauri-apps/api/core";
import { useState, type ComponentProps } from "react";
import { useAnalysisRunning } from "./ChangeReview";
import { AppChangeSummary } from "./AppChange";
import { DeletionSummary, deletionLabels, type Deletion } from "./DeleteActions";
import { OptimizationSummary, useOptimization } from "./Optimization";
import { TechnicalSummary } from "./TechnicalReview";
import { TransferSummary, transferLabels } from "./Transfer";
import { chooseFolder, type Transfer } from "./transferBridge";
import { size, type Language } from "./i18n";
import type { Action, SpacePlan } from "./SpacePlan";

type Detail =
  | { action: "copy" | "move"; detail: Transfer }
  | { action: "trash"; detail: Deletion }
  | { action: "uninstall"; detail: ComponentProps<typeof AppChangeSummary>["preview"] }
  | { action: "trim-caches"; detail: ComponentProps<typeof OptimizationSummary>["preview"] }
  | { action: "thumbnail-cache"; detail: ComponentProps<typeof TechnicalSummary>["preview"] };

type Preview = Detail & { serial: string; plan_id: string; review: string; ready: boolean; requires_media: boolean };

export type Progress = {
  next_action?: Action;
  resuming: boolean; transfer_blocked: boolean;
  phone_free_before: number | null;
  phone_free_after: number | null;
  measured_change_bytes: number | null;
  observed_gap_bytes: number | null;
  outcomes: {
    id: string; action: Action; status: string; target?: string; removal?: string;
    remaining?: number; uncertain?: number;
  }[];
};

const labels = {
  en: {
    review: "Review next step", wait: "Preparing review…", progress: "Observed free space",
    change: "Change", gap: "Remaining goal", available: "Other activity can affect the reading.",
    error: "Review unavailable. Check the phone, app protections and any required drives or previous copies.",
    complete: "Completed", partial: "Partial", failed: "Failed", uncertain: "Unconfirmed", trashed: "In computer trash",
    retained: "Retained", refused: "Refused", removed: "Removed", pending: "Skipped",
    stopped: "Transfer incomplete. Remaining changes are blocked. Check Activity and start a fresh plan.",
    blocked: "Check skipped items and edit the plan before continuing.",
  },
  it: {
    review: "Esamina il prossimo passaggio", wait: "Preparazione della verifica…", progress: "Spazio libero osservato",
    change: "Variazione", gap: "Mancano all’obiettivo", available: "Altre attività possono influire sulla misura.",
    error: "Verifica non disponibile. Controlla il telefono, le protezioni delle app, i dischi e le copie precedenti.",
    complete: "Completato", partial: "Parziale", failed: "Non riuscito", uncertain: "Non verificato", trashed: "Nel cestino del computer",
    retained: "Conservati", refused: "Rifiutato", removed: "Rimosso", pending: "Saltato",
    stopped: "Trasferimento incompleto. I passaggi successivi sono bloccati. Controlla Attività e prepara un nuovo piano.",
    blocked: "Controlla gli elementi saltati e modifica il piano prima di continuare.",
  },
};

export function ObservedSpace({ plan, language, names }: {
  plan: SpacePlan; language: Language; names: Record<Action, string>;
}) {
  if (!plan.outcomes?.length) return null;
  const t = labels[language];
  const files = transferLabels[language];
  const outcomes: Record<string, string> = {
    ...t, copied: files.copied, archived: files.archived, changed: files.changed, missing: files.missing,
    collision: files.collision, unavailable: files.unavailable, full: files.full, unverified: files.unverified,
  };
  const measure = (value: number | null) => value == null ? files.unknown : size(value, language);
  return <section aria-live="polite">
    <strong>{t.progress} · {measure(plan.phone_free_before)} → {measure(plan.phone_free_after)}</strong>
    <p>{t.change} · {measure(plan.measured_change_bytes)} · {t.gap} · {measure(plan.observed_gap_bytes)}</p>
    <small>{t.available}</small>
    {plan.transfer_blocked && <p role="alert">{t.stopped}</p>}
    <ul>{plan.outcomes.map(row => <li key={row.id}>
      <span>{names[row.action]} {row.target && <bdi>{row.target}</bdi>}</span>
      <strong>{outcomes[row.status] ?? t.uncertain}</strong>
      {row.removal && row.removal !== row.status && <small>{row.removal === "retained" ? files.retained : outcomes[row.removal] ?? t.uncertain}</small>}
      {row.remaining != null && <small>{t.retained} · {row.remaining} · {t.uncertain} · {row.uncertain}</small>}
    </li>)}</ul>
  </section>;
}

export function SpaceStep({ plan, language, edit, name, apply }: {
  plan: SpacePlan; language: Language; edit: object; name: string;
  apply: (approval: { review: string; allowMedia: boolean }) => void;
}) {
  const [step, setStep] = useState<Preview>();
  const [busy, setBusy] = useState(false);
  const [approved, approve] = useState(false);
  const [error, fail] = useState(false);
  const optimization = useOptimization();
  const analyzing = useAnalysisRunning();
  const t = labels[language];
  const files = transferLabels[language];
  const { serial, next_action: action } = plan;
  const phoneName = optimization?.phoneName ?? serial;

  async function review(pick = false) {
    setBusy(true);
    fail(false);
    try {
      const destination = pick ? await chooseFolder() : null;
      if (pick && !destination) return;
      const row = await invoke<Preview>("review_space_step", { serial, edit, destination });
      if (row.serial !== serial || row.detail.serial !== serial || row.plan_id !== plan.plan_id ||
          row.action !== action || !row.review) throw new Error();
      setStep(row);
    } catch {
      fail(true);
    } finally {
      setBusy(false);
    }
  }

  function cancel() {
    setStep(undefined);
    approve(false);
  }

  if (!step) return <div className="space-controls">
    <button className="primary" disabled={busy || !!optimization?.running} onClick={() => review()}>
      {busy ? t.wait : plan.resuming ? files.reviewResume : t.review + " · " + name}
    </button>
    {!plan.resuming && (action === "move" || action === "copy" || action === "trash") &&
      <button disabled={busy} onClick={() => review(true)}>
        {action === "trash" ? deletionLabels[language].change : files.folder}
      </button>}
    {error && <p role="alert">{t.error}</p>}
  </div>;

  const confirm = () => {
    if (step.ready && !busy) {
      setBusy(true);
      apply({ review: step.review, allowMedia: step.requires_media && (step.action === "move" || approved) });
    }
  };
  const common = { language, phoneName, busy: busy || !!optimization?.running || analyzing, confirm, edit: cancel, cancel };
  if (step.action === "uninstall") return <AppChangeSummary {...common} preview={step.detail} />;
  if (step.action === "trim-caches") return <OptimizationSummary {...common} preview={step.detail} />;
  if (step.action === "thumbnail-cache") return <TechnicalSummary {...common} preview={step.detail} />;
  return <div>
    {!step.ready && <p role="alert">{t.blocked}</p>}
    {step.action === "trash" ?
      <DeletionSummary {...common} report={step.detail} disabled={common.busy} approved={approved} approve={approve} requireMedia={step.requires_media}
        confirm={step.ready ? confirm : undefined} /> :
      <>
        <TransferSummary language={language} phoneName={phoneName} report={step.detail} running={false}
          disabled={common.busy} confirm={step.ready ? confirm : undefined} reviewScope={{
            requireMediaApproval: step.requires_media, partial: plan.coverage.files !== "complete", uncertain: 0, excluded: plan.excluded.length,
          }} />
        <div className="space-controls">
          <button onClick={cancel}>{files.edit}</button>
          <button onClick={cancel}>{files.cancel}</button>
        </div>
      </>}
  </div>;
}
