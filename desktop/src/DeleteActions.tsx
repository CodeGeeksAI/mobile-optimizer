import { useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { FolderOpen, ShieldCheck, TriangleAlert } from "lucide-react";
import { size, type Language } from "./i18n";
import type { FileIdentity, FileSelection } from "./useSelection";
import { usePlanStage, type PlanListener } from "./useGoals";
import { chooseFolder } from "./transferBridge";

type Mode = "trash" | "permanent";
type Outcome = "removed" | "refused" | "ready" | "changed" | "missing" | "copied" | "trashed" | "collision"
  | "unavailable" | "full" | "unverified" | "pending";
type Removal = "retained" | "removed" | "missing" | "uncertain" | "refused";
export type Deletion = {
  phone_free_before: number | null; phone_free_after: number | null; measured_change_bytes?: number | null;
  serial: string; mode: Mode; plan: string; status: "preview" | "complete" | "partial";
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
    confirmPermanent: "Delete permanently", approvePermanent: "I approve permanent deletion of these files, including media.",
    keep: "Store a verified, recoverable copy of each file before removing it from the phone.",
    ready: "Ready", changed: "Changed · skipped", missing: "Missing", copied: "Copy verified", trashed: "In trash",
    collision: "Name taken", unavailable: "Check the phone and trash disk", full: "Not enough space in trash",
    unverified: "Verification failed", pending: "Pending", removed: "Removed", refused: "Removal refused",
    retained: "Original retained", uncertain: "Removal unconfirmed", outstanding: "Outstanding",
    observed: "Measured change in free space", unknown: "Unavailable", incomplete: "Deletion incomplete",
    approve: "I approve removal of these files, including media.", confirm: "Move to local trash",
    cancel: "Cancel", close: "Done", files: "files", free: "Free on computer", working: "Checking files…",
    failure: "Check the phone and trash folder, then review again.", results: "Deletion results",
  },
  it: {
    retention: "Conservazione", days: "giorni", manual: "Solo manuale",
    trash: "Cestino locale", default: "Su questo computer", change: "Cambia cartella del cestino", review: "Rivedi eliminazione",
    permanent: "Eliminazione definitiva", irreversible: "Questa operazione è irreversibile. Nessuna copia di recupero verrà salvata.",
    confirmPermanent: "Elimina definitivamente", approvePermanent: "Approvo l’eliminazione definitiva di questi file, inclusi quelli multimediali.",
    keep: "Conserva una copia verificata e recuperabile di ogni file prima di rimuoverlo dal telefono.",
    ready: "Pronto", changed: "Modificato · ignorato", missing: "Assente", copied: "Copia verificata", trashed: "Nel cestino",
    collision: "Nome occupato", unavailable: "Controlla il telefono e il disco del cestino", full: "Spazio insufficiente nel cestino",
    unverified: "Verifica fallita", pending: "In attesa", removed: "Rimossi", refused: "Rimozione rifiutata",
    retained: "Originale conservato", uncertain: "Rimozione non confermata", outstanding: "Da completare",
    observed: "Variazione misurata dello spazio libero", unknown: "Non disponibile", incomplete: "Eliminazione incompleta",
    approve: "Approvo la rimozione di questi file, inclusi quelli multimediali.", confirm: "Sposta nel cestino locale",
    cancel: "Annulla", close: "Fine", files: "file", free: "Spazio libero sul computer", working: "Verifica dei file…",
    failure: "Controlla il telefono e la cartella del cestino, poi rivedi il piano.", results: "Esito dell’eliminazione",
  },
};

export function trashBlocked(report: Deletion) {
  return report.mode === "trash" && (report.free_bytes === null || report.free_bytes < report.bytes);
}

export function DeletionSummary({ language, report }: { language: Language; report: Deletion }) {
  const t = deletionLabels[language];
  const permanent = report.mode === "permanent";
  const preview = report.status === "preview";
  const blocked = trashBlocked(report);
  return <>
      <strong>{report.count.toLocaleString(language)} {t.files} · {size(report.bytes, language)}</strong>
      {report.retention_days && <small>{t.retention} · {report.retention_days === "manual" ? t.manual : report.retention_days + " " + t.days}</small>}
      {!permanent && report.free_bytes !== null && <small>{t.free} · {size(report.free_bytes, language)}</small>}
      {blocked && <small role="alert">{report.free_bytes === null ? t.unavailable : t.full}</small>}
      {!preview && <strong>{t.removed} · {report.removed} / {t.outstanding} · {report.outstanding}</strong>}
      {report.status === "partial" && <small role="alert">{t.incomplete}</small>}
      {!preview && <small>{t.observed} · {report.measured_change_bytes == null ? t.unknown : size(report.measured_change_bytes, language)}</small>}
      <ul>{report.items.map(item => <li key={item.id}>
        {item.path}<small>{size(item.size, language)} · {t[item.outcome]}</small>
        {item.removal && item.removal !== "removed" && item.removal !== item.outcome && <strong>{t[item.removal]}</strong>}
      </li>)}</ul>
  </>;
}

export async function reviewDeletion(selection: FileSelection, mode: Mode, folder?: string, afterTransfer?: string) {
  const { serial } = selection;
  const permanent = mode === "permanent";
  const result = await invoke<Deletion>("delete_plan", { serial, mode, selection, destination: permanent ? null : folder, afterTransfer });
  if (result.serial !== serial || result.mode !== mode || result.status !== "preview" || (result.after_transfer ?? undefined) !== afterTransfer ||
    result.items.length !== selection.count || result.items.some((item, index) => {
      const file = selection.files[index];
      return item.id !== file.id || item.path !== file.path || item.modified !== file.modified || item.size !== file.size;
    })) throw new Error("invalid_plan");
  return result;
}

export async function confirmDeletion(report: Deletion) {
  const { serial, mode } = report;
  const result = await invoke<Deletion>("delete_run", {
    serial, mode, plan: report.plan, confirm: true, allowMedia: true,
  });
  if (result.serial !== serial || result.mode !== mode || result.plan !== report.plan ||
      result.status === "preview") throw new Error("invalid_result");
  return result;
}

export function DeleteActions({ language, snapshot, editing, close, onApplying, onPlan, autoReview }: {
  autoReview?: boolean;
  language: Language; snapshot: { selection: FileSelection }; editing: boolean; close: () => void;
  onApplying?: (active: boolean) => void;
  onPlan?: PlanListener;
}) {
  const t = deletionLabels[language];
  const { selection } = snapshot;
  const { serial } = selection;
  const [mode, setMode] = useState<Mode>("trash");
  const permanent = mode === "permanent";
  const [folder, setFolder] = useState<string>();
  const [plan, setPlan] = useState<{ report: Deletion; snapshot: typeof snapshot }>();
  const [approved, approve] = useState(false);
  const [busy, setBusy] = useState(false);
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
      setBusy(false);
    }
  }

  function review() {
    void perform(async () => {
      const result = await reviewDeletion(selection, mode, folder);
      setPlan({ report: result, snapshot });
    });
  }

  // Only the initial request can open a trash preview. An edit
  // invalidates that preview and can never trigger a permanent deletion.
  const initialReview = useRef(autoReview);
  useEffect(() => {
    if (!initialReview.current) return;
    initialReview.current = false;
    review();
  }, []);

  async function confirm() {
    if (!approved || !preview || plan?.snapshot !== snapshot || blocked || disabled) return;
    onApplying?.(true);
    await perform(async () => {
      const result = await confirmDeletion(report);
      setPlan({ report: result, snapshot });
    });
    onApplying?.(false);
  }

  return <>
    {report && !preview ? <h3>{t.results}</h3> : <>
      {(["trash", "permanent"] as const).map(choice => <label key={choice}>
        <input type="radio" name="deletion-mode" checked={mode === choice} disabled={disabled}
          onChange={() => {setMode(choice); setPlan(undefined); approve(false); setFailure(false);}} /> {t[choice]}
      </label>)}
    </>}
    {permanent ? <>
      <p className="transfer-explanation danger"><TriangleAlert />{t.irreversible}</p>
      <strong>{serial} · {t.permanent}</strong>
    </> : <>
      <p className="transfer-explanation"><ShieldCheck />{t.keep}</p>
      <strong>{serial} → {report?.destination ?? folder ?? t.default}</strong>
    </>}
    {!permanent && (!report || preview) && <button disabled={disabled} onClick={() => perform(async () => {
      const chosen = await chooseFolder();
      if (chosen) { setFolder(chosen); setPlan(undefined); }
    })}><FolderOpen />{t.change}</button>}
    {busy && <small role="status">{t.working}</small>}
    {failure && <small role="alert">{t.failure}</small>}
    {!report && <button disabled={disabled} className="primary" onClick={review}>{t.review}</button>}
    {report && <>
      <DeletionSummary language={language} report={report} />
      {preview && !blocked && report.items.some(i => i.outcome === "ready") && <>
        <label><input type="checkbox" checked={approved} disabled={disabled}
          onChange={event => approve(event.target.checked)} /> {permanent ? t.approvePermanent : t.approve}</label>
        <button className={permanent ? "primary danger" : "primary"} disabled={!approved || disabled} onClick={confirm}>
          {permanent ? t.confirmPermanent : t.confirm}
        </button>
      </>}
    </>}
    <button disabled={disabled} onClick={close}>{report && !preview ? t.close : t.cancel}</button>
  </>;
}
