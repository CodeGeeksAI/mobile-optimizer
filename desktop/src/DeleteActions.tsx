import { useEffect, useRef, useState, type ReactNode } from "react";
import { FolderOpen, ShieldCheck, Trash2, TriangleAlert } from "lucide-react";
import { fileCount, size, type Language } from "./i18n";
import type { FileIdentity, FileSelection } from "./useSelection";
import { usePlanStage, type PlanListener } from "./useGoals";
import { ChangeReview, useAnalysisRunning } from "./ChangeReview";
import { reviewSource } from "./ReviewRoute";
import { chooseFolder, stream, type ProgressState } from "./transferBridge";
import { TransferProgress } from "./TransferProgress";

export type DeletionMode = "trash" | "permanent";
type Outcome = "removed" | "refused" | "ready" | "changed" | "missing" | "copied" | "trashed" | "collision"
  | "unavailable" | "full" | "unverified" | "pending";
type Removal = "retained" | "removed" | "missing" | "uncertain" | "refused";
export type Deletion = {
  phone_free_before: number | null; phone_free_after: number | null; measured_change_bytes?: number | null;
  serial: string; mode: DeletionMode; plan: string; status: "preview" | "complete" | "partial";
  after_transfer?: string | null;
  count: number; bytes: number; removed: number; outstanding: number;
  destination: string | null; retention_days: string | null; free_bytes: number | null;
  items: (FileIdentity & { outcome: Outcome; removal?: Removal; record?: string })[];
};

export const deletionLabels = {
  en: {
    retention: "Retention", days: "days", manual: "Manual only",
    trash: "Local trash", default: "On this computer", change: "Change trash folder", review: "Review deletion",
    permanent: "Permanent deletion", irreversible: "This cannot be undone. No recovery copy will be saved.",
    confirmPermanent: "Delete permanently",
    check: "Review checks the files on the phone. Nothing is deleted until you confirm.",
    nothing: "Nothing was deleted", missingFiles: "Not found on the phone",
    stale: "These files may have been moved or deleted since the last scan.",
    retry: "Scan again to update the list.", scan: "Refresh list", details: "Details",
    deleting: "Deleting files…", trashing: "Moving files to local trash…",
    uncertainResult: "Could not confirm the result. Check Activity before trying again.",
    keep: "Each original is removed only after its trash copy is verified.",
    ready: "Ready", changed: "Changed", missing: "Missing", copied: "Copy verified", trashed: "In trash",
    collision: "Name taken", unavailable: "Check the phone and trash disk", full: "Not enough space in trash",
    unverified: "Verification failed", pending: "Pending", removed: "Removed", refused: "Removal refused",
    retained: "Original retained", uncertain: "Removal unconfirmed", outstanding: "Outstanding",
    observed: "Measured change in free space", unknown: "Unavailable", incomplete: "Deletion incomplete",
    approve: "I approve removal of these files, including media.", confirm: "Move to local trash", skipped: "Skipped",
    cancel: "Cancel", close: "Done", free: "Free on computer", working: "Checking files…",
    failure: "Check the phone and trash folder, then review again.", results: "Deletion results",
  },
  it: {
    retention: "Conservazione", days: "giorni", manual: "Solo manuale",
    trash: "Cestino locale", default: "Su questo computer", change: "Cambia cartella del cestino", review: "Rivedi eliminazione",
    permanent: "Eliminazione definitiva", irreversible: "Eliminazione irreversibile, senza copia di recupero.",
    confirmPermanent: "Elimina definitivamente",
    check: "La revisione controlla i file sul telefono. Nessun file viene eliminato finché non confermi.",
    nothing: "Nessun file eliminato", missingFiles: "File non trovati sul telefono",
    stale: "Questi file potrebbero essere stati spostati o eliminati dopo la scansione.",
    retry: "Ripeti la scansione per aggiornare l’elenco.", scan: "Aggiorna elenco", details: "Dettagli",
    deleting: "Eliminazione dei file…", trashing: "Spostamento nel cestino locale…",
    uncertainResult: "Esito non confermato. Controlla Attività prima di riprovare.",
    keep: "Rimozione solo dopo la verifica della copia nel cestino.",
    ready: "Pronto", changed: "Modificato", missing: "Assente", copied: "Copia verificata", trashed: "Nel cestino",
    collision: "Nome occupato", unavailable: "Controlla il telefono e il disco del cestino", full: "Spazio insufficiente nel cestino",
    unverified: "Verifica fallita", pending: "In attesa", removed: "Rimossi", refused: "Rimozione rifiutata",
    retained: "Originale conservato", uncertain: "Rimozione non confermata", outstanding: "Da completare",
    observed: "Variazione misurata dello spazio libero", unknown: "Non disponibile", incomplete: "Eliminazione incompleta",
    approve: "Approvo la rimozione anche dei file multimediali.", confirm: "Sposta nel cestino locale", skipped: "Esclusi",
    cancel: "Annulla", close: "Fine", free: "Spazio libero sul computer", working: "Verifica dei file…",
    failure: "Controlla il telefono e la cartella del cestino, poi rivedi il piano.", results: "Esito dell’eliminazione",
  },
};

export function trashBlocked(report: Deletion) {
  return report.mode === "trash" && (report.free_bytes === null || report.free_bytes < report.bytes);
}

type SummaryProps = {
  language: Language;
  report: Deletion;
  phoneName?: string;
  approved?: boolean;
  requireMedia?: boolean;
  approve?: (value: boolean) => void;
  disabled?: boolean;
  confirm?: () => void;
  rescan?: () => void;
  edit?: () => void;
  cancel?: () => void;
  children?: ReactNode;
};

export function DeletionSummary({ language, report, phoneName, approved, approve, requireMedia = true, disabled, confirm, edit, cancel, rescan,
  children }: SummaryProps) {
  const analyzing = useAnalysisRunning();
  const emptyReview = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (cancel) emptyReview.current?.scrollIntoView?.({ block: "nearest" });
  }, [report, !!cancel]);
  const t = deletionLabels[language];
  const permanent = report.mode === "permanent";
  const retention = report.retention_days;
  const policy = retention && <small>{t.retention} · {retention === "manual" ? t.manual : retention + " " + t.days}</small>;
  const items = <ul>{report.items.map(item => <li key={item.id}>
    {item.path}<small>{size(item.size, language)} · {t[item.outcome]}</small>
    {item.removal && item.removal !== "removed" && item.removal !== item.outcome && <strong>{t[item.removal]}</strong>}
  </li>)}</ul>;

  if (report.status !== "preview") return <>
    {report.destination && <strong>{report.destination}</strong>}
    {policy}
    <strong>{t.removed} · {report.removed} / {t.outstanding} · {report.outstanding}</strong>
    {report.status === "partial" && <small role="alert">{t.incomplete}</small>}
    <small>{t.observed} · {report.measured_change_bytes == null ? t.unknown : size(report.measured_change_bytes, language)}</small>
    {items}
  </>;

  const ready = report.items.filter(item => item.outcome === "ready");
  const skipped = report.items.filter(item => item.outcome !== "ready");
  if (!ready.length) {
    const missing = skipped.filter(item => item.outcome === "missing").length;
    const reasons = [...new Set(skipped.filter(item => item.outcome !== "missing").map(item => t[item.outcome]))];
    return <div className="change-review transfer-review" ref={emptyReview}>
      <strong role="status">{t.nothing}</strong>
      {missing > 0 && <span>{t.missingFiles} · {missing} / {report.count}. {t.stale}</span>}
      {reasons.length > 0 && <span>{t.skipped} · {fileCount(skipped.length - missing, language)} · {reasons.join(" · ")}</span>}
      <details><summary>{t.details}</summary>{items}</details>
      {!rescan && <small>{t.retry}</small>}
      <div className="change-review-buttons">
        {rescan && <button className="primary" disabled={disabled || analyzing} onClick={rescan}>{t.scan}</button>}
        {edit && <button disabled={disabled} onClick={edit}>{language === "it" ? "Modifica" : "Edit"}</button>}
        {cancel && <button disabled={disabled} onClick={cancel}>{t.cancel}</button>}
      </div>
    </div>;
  }
  const blocked = trashBlocked(report);
  const reviewable = !blocked && !!confirm && !!approve;
  const source = reviewSource(ready, language);
  const action = permanent ? t.confirmPermanent : t.confirm;
  return <ChangeReview language={language} from={`${phoneName ?? report.serial} · ${source}`}
    to={report.destination ?? undefined} To={Trash2} danger={permanent} consequence={permanent ? t.irreversible : t.keep}
    details={<>
      <small>{report.serial} · {size(report.bytes, language)}</small>
      {!permanent && report.free_bytes !== null && <small>{t.free} · {size(report.free_bytes, language)}</small>}
      {items}
    </>}
    action={`${action} · ${fileCount(ready.length, language)}`} confirm={reviewable ? confirm : undefined}
    disabled={disabled} confirmDisabled={requireMedia && !approved} edit={edit} cancel={cancel}>
    {policy}
    {blocked && <small role="alert">{report.free_bytes === null ? t.unavailable : t.full}</small>}
    {!!skipped.length && <small role="alert">{t.skipped} · {fileCount(skipped.length, language)} · {
      [...new Set(skipped.map(item => item.outcome === "missing" ? t.missingFiles : t[item.outcome]))].join(" · ")}</small>}
    {children}
    {reviewable && requireMedia && <label><input type="checkbox" checked={approved} disabled={disabled}
      onChange={event => approve(event.target.checked)} />{t.approve}</label>}
  </ChangeReview>;
}

export async function reviewDeletion(selection: FileSelection, mode: DeletionMode, folder?: string, afterTransfer?: string, progress?: (state: ProgressState) => void) {
  const { serial } = selection;
  const permanent = mode === "permanent";
  const result = await stream<Deletion>("delete_plan", {
    serial, mode, selection, destination: permanent ? null : folder, afterTransfer,
  }, selection.count, 0, progress);
  if (result.serial !== serial || result.mode !== mode || result.status !== "preview" || (result.after_transfer ?? undefined) !== afterTransfer ||
    !result.plan || result.count !== selection.count || result.bytes !== selection.bytes ||
    (permanent ? result.destination !== null : !result.destination) ||
    result.items.length !== selection.count || result.items.some((item, index) => {
      const file = selection.files[index];
      return item.id !== file.id || item.path !== file.path || item.modified !== file.modified || item.size !== file.size;
    })) throw new Error("invalid_plan");
  return result;
}

export async function confirmDeletion(report: Deletion, progress?: (state: ProgressState) => void) {
  const { serial, mode } = report;
  const result = await stream<Deletion>("delete_run", {
    serial, mode, plan: report.plan, confirm: true, allowMedia: true,
  }, report.count, 0, progress);
  if (result.serial !== serial || result.mode !== mode || result.plan !== report.plan ||
      result.status === "preview") throw new Error("invalid_result");
  return result;
}

export function DeletionProgress({ language, progress, mode, reviewing }: {
  language: Language; progress: ProgressState; mode: DeletionMode; reviewing: boolean;
}) {
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => { panel.current?.scrollIntoView?.({ block: "nearest" }); }, []);
  const t = deletionLabels[language];
  return <div ref={panel} className="deletion-progress">
    <TransferProgress language={language} progress={progress}
      label={reviewing ? t.working : mode === "permanent" ? t.deleting : t.trashing} />
  </div>;
}

export function DeleteActions({ language, phoneName, snapshot, editing, close, onApplying, onPlan, autoReview, temporaryMode, onResult, rescan, children }: {
  temporaryMode?: DeletionMode;
  onResult?: (report: Deletion | null) => void;
  rescan?: () => void;
  phoneName?: string;
  children?: ReactNode;
  autoReview?: boolean;
  language: Language; snapshot: { selection: FileSelection }; editing: boolean; close: () => void;
  onApplying?: (active: boolean) => void;
  onPlan?: PlanListener;
}) {
  const t = deletionLabels[language];
  const { selection } = snapshot;
  const [mode, setMode] = useState<DeletionMode>(temporaryMode ?? "trash");
  const permanent = mode === "permanent";
  const [folder, setFolder] = useState<string>();
  const [plan, setPlan] = useState<{ report: Deletion; snapshot: typeof snapshot }>();
  const [approved, approve] = useState(false);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<ProgressState>();
  const [failure, setFailure] = useState(false);
  const report = plan?.report;
  const preview = report?.status === "preview";
  const disabled = editing || busy;
  usePlanStage(onPlan, preview ? "review" : !report ? "draft" : undefined);
  const blocked = report && trashBlocked(report);
  if (preview && plan?.snapshot !== snapshot) {
    setPlan(undefined);
    approve(false);
  }

  async function perform(task: () => Promise<void>) {
    setBusy(true);
    setFailure(false);
    approve(false);
    try {
      await task();
    } catch {
      setFailure(true);
      setPlan(undefined);
    } finally {
      setProgress(undefined);
      setBusy(false);
    }
  }

  function review(target = folder) {
    void perform(async () => {
      const result = await reviewDeletion(selection, mode, target, undefined, setProgress);
      setPlan({ report: result, snapshot });
    });
  }

  // A direct choice opens a read-only review. Only the final button can apply it.
  const initialReview = useRef(autoReview || !!temporaryMode);
  useEffect(() => {
    if (!initialReview.current) return;
    initialReview.current = false;
    review();
  }, []);

  async function confirm() {
    if ((!temporaryMode && !approved) || !preview || plan?.snapshot !== snapshot || blocked || disabled) return;
    onApplying?.(true);
    let result: Deletion | null = null;
    await perform(async () => {
      result = await confirmDeletion(report, setProgress);
      if (!onResult) setPlan({ report: result, snapshot });
    });
    onApplying?.(false);
    onResult?.(result);
  }

  function edit() {
    setPlan(undefined);
    approve(false);
  }

  if (progress) return <>
    <DeletionProgress {...{ language, progress, mode }} reviewing={!preview} />
    {!preview && <button className="cancel-check" onClick={close}>{t.cancel}</button>}
  </>;

  if (temporaryMode && !report) return failure ? <>
    <small role="alert">{t.failure}</small>
    <button onClick={close}>{t.cancel}</button>
  </> : <small role="status">{t.working}</small>;

  return <>
    {failure && <small role="alert">{t.failure}</small>}
    {!report ? <>
      {(["trash", "permanent"] as const).map(choice => <label key={choice}>
        <input type="radio" name="deletion-mode" checked={mode === choice} disabled={disabled}
          onChange={() => { setMode(choice); setFailure(false); }} /> {t[choice]}
      </label>)}
      {permanent ? <p className="transfer-explanation danger"><TriangleAlert />{t.irreversible}</p> : <>
        <p className="transfer-explanation"><ShieldCheck />{t.keep}</p>
        <strong>{folder ?? t.default}</strong>
        <button disabled={disabled} onClick={() => perform(async () => {
          const chosen = await chooseFolder();
          if (chosen) setFolder(chosen);
        })}><FolderOpen />{t.change}</button>
      </>}
      <small>{t.check}</small>
      <button disabled={disabled} className="primary" onClick={() => review()}>{t.review}</button>
      <button disabled={disabled} onClick={close}>{t.cancel}</button>
    </> : preview ? <DeletionSummary language={language} report={report} phoneName={phoneName} disabled={disabled}
      requireMedia={!temporaryMode} approved={approved} approve={approve} confirm={confirm} rescan={rescan}
      edit={temporaryMode ? undefined : edit} cancel={close}>
      {children}
      {temporaryMode === "trash" && <button className="change-trash" disabled={disabled} onClick={async () => {
        try {
          const chosen = await chooseFolder();
          if (chosen) review(chosen);
        } catch { setFailure(true); }
      }}><FolderOpen />{t.change}</button>}
    </DeletionSummary> : <>
      <h3>{t.results}</h3>
      <DeletionSummary language={language} report={report} />
      <button disabled={disabled} onClick={close}>{t.close}</button>
    </>}
  </>;
}
