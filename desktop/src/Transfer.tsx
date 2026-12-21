import { useEffect, useRef, useState } from "react";
import { Copy, FolderInput, FolderOpen, ShieldCheck, Trash2 } from "lucide-react";
import { size, type Language } from "./i18n";
import type { FileSelection } from "./useSelection";
import {
  chooseFolder, confirmTransfer, review, savedDestination, pendingTransfers, reviewResume, type Job,
  type Destination, type Mode, type Progress, type Transfer,
} from "./transferBridge";
import { goalAmount, StorageGoal, targetBytes } from "./StorageGoal";
import { DeleteActions } from "./DeleteActions";
import "./transfer.css";

export const transferLabels = {
  en: {
    delete: "Delete", copy: "Copy", review: "Review copy", confirm: "Confirm copy", cancel: "Cancel",
    move: "Move", reviewMove: "Review move", confirmMove: "Confirm move", estimate: "Estimated recovery",
    warning: "Remove each original only after verifying its copy, even when an identical copy already exists.",
    removed: "Removed from phone", retained: "Original retained", uncertain: "Removal unconfirmed",
    refused: "Removal refused", freeAfter: "Free on phone now", observed: "Measured change", unknown: "Unavailable",
    keep: "All originals stay on the phone. Copy frees 0 B.",
    folder: "Choose folder", remember: "Remember for this phone", forget: "Forget saved folder",
    saved: "Saved on this computer", once: "Only this time", available: "available",
    removedDisk: "Saved folder unavailable. Reconnect it or choose another folder.",
    failed: "Check the phone and destination, then review again.", working: "Checking files…",
    files: "files", phone: "Phone", progress: "Transferring…", complete: "Transfer results",
    paused: "Transfer paused", close: "Done", fullWarning: "The copies may not fit in this folder.",
    ready: "Ready", changed: "Changed · skipped", missing: "Missing", copied: "Copied and verified",
    archived: "Identical copy verified", collision: "Name taken · skipped",
    unavailable: "Check the phone and storage", full: "Storage full", unverified: "Verification failed",
    pending: "Pending", resume: "Resume", reviewResume: "Review interrupted transfer",
    confirmResume: "Confirm resume", retry: "Check storage again", interrupted: "Interrupted transfers",
  },
  it: {
    delete: "Elimina", copy: "Copia", review: "Rivedi copia", confirm: "Conferma copia", cancel: "Annulla",
    move: "Sposta", reviewMove: "Rivedi spostamento", confirmMove: "Conferma spostamento", estimate: "Spazio recuperabile stimato",
    warning: "Rimuovi ogni originale solo dopo la verifica della copia, anche se una copia identica era già presente.",
    removed: "Rimosso dal telefono", retained: "Originale conservato", uncertain: "Rimozione non confermata",
    refused: "Rimozione rifiutata", freeAfter: "Spazio libero sul telefono", observed: "Variazione misurata", unknown: "Non disponibile",
    keep: "Gli originali restano sul telefono. La copia libera 0 B.",
    folder: "Scegli cartella", remember: "Ricorda per questo telefono", forget: "Dimentica cartella salvata",
    saved: "Salvata su questo computer", once: "Solo questa volta", available: "disponibili",
    removedDisk: "Cartella salvata non disponibile. Ricollega il disco o scegli un’altra cartella.",
    failed: "Controlla il telefono e la destinazione, poi rivedi il piano.", working: "Verifica dei file…",
    files: "file", phone: "Telefono", progress: "Trasferimento…", complete: "Esito del trasferimento",
    paused: "Trasferimento in pausa", close: "Fine", fullWarning: "Lo spazio potrebbe non bastare per tutte le copie.",
    ready: "Pronto", changed: "Modificato · ignorato", missing: "Assente", copied: "Copiato e verificato",
    archived: "Copia identica verificata", collision: "Nome occupato · ignorato",
    unavailable: "Controlla il telefono e il disco", full: "Disco pieno", unverified: "Verifica fallita",
    pending: "In attesa", resume: "Riprendi", reviewResume: "Rivedi trasferimento interrotto",
    confirmResume: "Conferma ripresa", retry: "Ricontrolla disco", interrupted: "Trasferimenti interrotti",
  },
};

export interface TransferProps {
  language: Language;
  selection: FileSelection;
  editing: boolean;
  suggestion?: {operation: "copy" | "move" | "delete"; target_bytes?: number; delete_category?: "screenshot"};
  onCombine?: (mode: Mode, folder?: string) => void;
  onPause?: () => void;
  onApplying?: (active: boolean) => void;
}

export function TransferActions({ language, selection, editing, suggestion, onPause, onApplying, onCombine }: TransferProps) {
  const t = transferLabels[language];
  const [mode, setMode] = useState<Mode>();
  const [amount, setAmount] = useState("");
  const move = mode === "move";
  const [deleting, setDeleting] = useState(false);
  const reviewLabel = move ? t.reviewMove : t.review;
  const [saved, setSaved] = useState<Destination>();
  const [folder, setFolder] = useState<string>();
  const [failure, setFailure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<Progress>();
  const [running, setRunning] = useState(false);
  const [plan, setPlan] = useState<{ data: Transfer; snapshot: FileSelection }>();
  const report = plan?.data;
  const preview = report?.status === "preview";
  const destination = folder ?? saved?.destination;
  const unavailable = !folder && saved?.destination && saved.free_bytes === null;
  const disabled = busy || editing || !selection.count;
  // A new selection cannot inherit approval, including after an asynchronous preview.
  if (plan && preview && plan.snapshot !== selection && !running) setPlan(undefined);

  async function perform(task: () => Promise<void>) {
    setBusy(true);
    setFailure(false);
    try {
      await task();
    } catch {
      setFailure(true);
      setPlan(undefined);
    } finally {
      setBusy(false);
    }
  }

  function start(next: Mode | "delete") {
    setPlan(undefined);
    setDeleting(next === "delete");
    if (next === "delete") {
      setMode(undefined);
      return;
    }
    setMode(next);
    void perform(async () => setSaved(await savedDestination(selection.serial)));
  }

  const lastSuggestion = useRef<TransferProps["suggestion"]>(undefined);
  useEffect(() => {
    if (!suggestion || lastSuggestion.current === suggestion || running || busy || editing) return;
    lastSuggestion.current = suggestion;
    if (suggestion.target_bytes) setAmount(goalAmount(suggestion.target_bytes));
    start(suggestion.operation);
  }, [suggestion, running, busy, editing]);

  async function confirm() {
    if (disabled || !report || !preview || plan?.snapshot !== selection) return;
    setRunning(true);
    onApplying?.(true);
    setProgress(undefined);
    await perform(async () => {
      const data = await confirmTransfer(report, setProgress);
      setPlan({ snapshot: selection, data });
      if (data.status === "paused") onPause?.();
    });
    setRunning(false);
    onApplying?.(false);
  }

  return <section className="transfer-actions">
    {!running && (!report || preview) && <div className="transfer-choices">
      <button disabled={disabled} aria-pressed={mode === "copy"} onClick={() => start("copy")}><Copy />{t.copy}</button>
      <button disabled={disabled} aria-pressed={move} onClick={() => start("move")}><FolderInput />{t.move}</button>
      <button disabled={disabled} aria-pressed={deleting} onClick={() => start("delete")}><Trash2 />{t.delete}</button>
    </div>}
    {deleting && <DeleteActions language={language} editing={editing} selection={selection} onApplying={onApplying}
      close={() => setDeleting(false)} />}
    {mode && <>
      {suggestion?.target_bytes && !running && (!report || preview) && <StorageGoal
        language={language} amount={amount} operation={mode} disabled={busy || editing}
        selectedBytes={report?.estimate ?? selection.bytes}
        onChange={value => { setAmount(value); setPlan(undefined); }} />}
      {!report && <>
        <button className={!destination || unavailable ? "primary" : undefined} disabled={disabled} onClick={() => perform(async () => {
          const chosen = await chooseFolder();
          if (chosen) setFolder(chosen);
        })}><FolderOpen />{t.folder}</button>
        {onCombine && !suggestion?.target_bytes && <button disabled={disabled} onClick={() => onCombine(mode, folder)}>
          {language === "it" ? "Gestisci gli screenshot a parte" : "Review screenshots separately"}
        </button>}
        {destination && <><strong>{destination}</strong><small>{folder ? t.once : t.saved}</small></>}
        {unavailable && <small role="alert">{t.removedDisk}</small>}
        {folder && <button disabled={disabled} onClick={() => perform(async () => {
          setSaved(await savedDestination(selection.serial, folder));
          setFolder(undefined);
        })}>{t.remember}</button>}
        {saved?.destination && <button disabled={disabled} onClick={() => perform(async () => {
          setSaved(await savedDestination(selection.serial, null));
        })}>{t.forget}</button>}
      </>}
      <p className="transfer-explanation"><ShieldCheck />{move ? t.warning : t.keep}</p>
      {failure && <small role="alert">{t.failed}</small>}
      {busy && !running && <small role="status">{t.working}</small>}
      {!report && <button className={destination && !unavailable ? "primary" : undefined} disabled={disabled || !destination || !!unavailable || (!!suggestion?.target_bytes && !targetBytes(amount))}
        onClick={() => perform(async () => setPlan({ data: await review(selection, mode, folder), snapshot: selection }))}>
        {reviewLabel}
      </button>}
      {report && <>
        <h3>{running ? t.progress : preview ? reviewLabel : report.status === "complete" ? t.complete : t.paused}</h3>
        <TransferSummary report={report} language={language} running={running} progress={progress} />
        {preview && !running && <button className="primary" disabled={disabled || !report.items.some(i => i.outcome === "ready")}
          onClick={confirm}>{move ? t.confirmMove : t.confirm}</button>}
      </>}
      {!running && <button disabled={busy} onClick={() => {
        setPlan(undefined);
        setMode(undefined);
        setFolder(undefined);
      }}>{report && !preview ? t.close : t.cancel}</button>}
    </>}
  </section>;
}

export function TransferSummary({ report, language, running, progress }: {
  report: Transfer; language: Language; running: boolean; progress?: Progress;
}) {
  const t = transferLabels[language];
  const move = report.mode === "move";
  const preview = report.status === "preview" || report.status === "dry_run";
  return <>
        <small>{t.phone} · {report.serial} → {report.destination}</small>
        <strong>{report.count.toLocaleString(language)} {t.files} · {size(report.bytes, language)}</strong>
        {move && preview && <small>{t.estimate} · {size(report.estimate, language)}</small>}
        {!preview && <>
          <small>{t.freeAfter} · {report.phone_free_after === null ? t.unknown : size(report.phone_free_after, language)}</small>
          <small>{t.observed} · {report.measured_change_bytes === null ? t.unknown : size(report.measured_change_bytes, language)}</small>
        </>}
        {report.free_bytes !== null && <small>{size(report.free_bytes, language)} {t.available}</small>}
        {report.free_bytes !== null && report.free_bytes < report.bytes && <small role="alert">{t.fullWarning}</small>}
        {running ? <div role="status">
          <progress value={progress?.done ?? 0} max={report.count} />
          {progress && <small>{progress.done}/{report.count} · {progress.item.path} · {t[progress.item.outcome]}</small>}
        </div> : <ul>{report.items.map(item => <li key={item.id}>
          {item.path}<small>→ {item.target}</small><strong>{t[item.outcome]}</strong>
          {move && item.removal && item.removal !== "missing" && <small>{t[item.removal]}</small>}
        </li>)}</ul>}
  </>;
}

export function PendingTransfers({ serial, language, refresh, editing, onApplying }: {
  serial: string; language: Language; refresh?: number; editing?: boolean; onApplying?: (active: boolean) => void;
}) {
  const t = transferLabels[language];
  const [jobs, setJobs] = useState<Job[]>([]);
  const [retry, setRetry] = useState(0);
  const [checking, setChecking] = useState(false);
  const [failure, setFailure] = useState(false);
  const [progress, setProgress] = useState<Progress>();
  const [report, setReport] = useState<Transfer>();
  const [running, setRunning] = useState(false);
  useEffect(() => {
    let active = true;
    pendingTransfers(serial).then(list => {
      if (active) setJobs(list);
    }).catch(() => { if (active) setFailure(true); });
    return () => { active = false; };
  }, [serial, refresh, retry]);

  if (!jobs.length && !report) return null;
  async function check(job: Job) {
    setFailure(false);
    setChecking(true);
    try {
      setReport(await reviewResume(serial, job));
    } catch {
      setFailure(true);
    } finally {
      setChecking(false);
    }
  }

  async function resume() {
    if (!report || report.status !== "dry_run" || running || editing) return;
    setProgress(undefined);
    setRunning(true);
    onApplying?.(true);
    try {
      setReport(await confirmTransfer(report, setProgress));
    } catch {
      setFailure(true);
      setReport(undefined);
    } finally {
      setRunning(false);
      onApplying?.(false);
      setRetry(n => n + 1);
    }
  }

  return <section className="transfer-actions" aria-label={t.interrupted}>
    <h3>{report?.status === "complete" ? t.complete : t.interrupted}</h3>
    {failure && <small role="alert">{t.failed}</small>}
    {report ? <>
      <strong>{t[report.mode]}</strong>
      <p className="transfer-explanation"><ShieldCheck />{report.mode === "move" ? t.warning : t.keep}</p>
      <TransferSummary report={report} language={language} running={running} progress={progress} />
      {report.status === "dry_run" && <button disabled={running || editing} className="primary" onClick={resume}>{t.confirmResume}</button>}
      <button disabled={running} onClick={() => setReport(undefined)}>{report.status === "dry_run" ? t.cancel : t.close}</button>
    </> : <>
      {jobs.map(job => <div key={job.plan}>
        <strong>{t[job.mode]} · {job.done}/{job.count} · {size(job.bytes, language)}</strong>
        <small>{job.destination}</small>
        {job.available ? <button disabled={checking || editing} onClick={() => check(job)}>{t.resume}</button> :
          <small>{t.removedDisk}</small>}
      </div>)}
      {checking && <small>{t.working}</small>}
      <button disabled={checking} onClick={() => {setFailure(false); setRetry(n => n + 1);}}>{t.retry}</button>
    </>}
  </section>;
}
