import { useEffect, useMemo, useRef, useState } from "react";
import { Copy, FolderInput, FolderOpen, ShieldCheck, Trash2 } from "lucide-react";
import { size, type Language } from "./i18n";
import type { FileSelection } from "./useSelection";
import type { FileProposal } from "./assistantBridge";
import { usePlanStage, type PlanListener } from "./useGoals";
import {
  chooseFolder, confirmTransfer, review, savedDestination, pendingTransfers, reviewResume, stopTransfer, type Job,
  type Destination, type DestinationKind, type Mode, type Progress, type Transfer,
} from "./transferBridge";
import { goalAmount, StorageGoal, targetBytes } from "./StorageGoal";
import { NamedDestinations, namedDestinations } from "./NamedDestinations";
import { useOperator } from "./OperatorSession";
import { DeleteActions } from "./DeleteActions";
import "./transfer.css";

export const transferLabels = {
  en: {
    delete: "Delete", copy: "Copy", review: "Review copy", confirm: "Confirm copy", cancel: "Cancel",
    edit: "Edit", omitted: "Omitted", uncertainFiles: "uncertain date or type", notSelected: "unselected matches",
    partial: "Partial scan. Only the files shown here are included.",
    stale: "Some files could not be verified. Edit the selection or scan again.",
    move: "Move", reviewMove: "Review move", confirmMove: "Confirm move", estimate: "Estimated recovery",
    warning: "Remove each original only after verifying its copy, even when an identical copy already exists.",
    removed: "Removed from phone", retained: "Original retained", uncertain: "Removal unconfirmed",
    refused: "Removal refused", freeAfter: "Free on phone now", observed: "Measured change", unknown: "Unavailable",
    keep: "All originals stay on the phone. Copy frees 0 B.",
    chooseNamed: "Choose folder for", saveNamed: (name: string) => `Save as ${name} and review copy`,
    folder: "Choose folder", remember: "Remember for this phone", forget: "Forget saved folder",
    named: "Named destination", of: "of", useSaved: "Use saved folder",
    ambiguous: "Several folders match. Choose a destination or edit the registrations in Settings.",
    aliasFailure: "Check this name in Settings, reconnect its folder and verify free space before reviewing again.",
    archiveLabel: "Device label for this folder", model: "Phone model",
    archiveFailure: "Check the device label, phone, shared folder and free space. Review again for a new available folder.",
    saved: "Saved on this computer", once: "Only this time", available: "available",
    removedDisk: "Saved folder unavailable. Reconnect it or choose another folder.",
    failed: "Check the phone and destination, then review again.", working: "Checking files…",
    files: "files", phone: "Phone", progress: "Transferring…", complete: "Transfer results",
    paused: "Transfer paused", close: "Done", fullWarning: "The copies may not fit in this folder.",
    incomplete: "Transfer incomplete", copiedBytes: "Verified new copies",
    ready: "Ready", changed: "Changed · skipped", missing: "Missing", copied: "Copied and verified",
    archived: "Identical copy verified", collision: "Name taken · skipped",
    unavailable: "Check the phone and storage", full: "Storage full", unverified: "Verification failed",
    pending: "Pending", resume: "Resume", reviewResume: "Review interrupted transfer",
    stop: "Stop transfer", stopping: "Stopping safely…", stopped: "Stop requested",
    stopFailed: "Could not request a stop. Check the transfer result.",
    confirmResume: "Confirm resume", retry: "Check storage again", interrupted: "Interrupted transfers",
  },
  it: {
    delete: "Elimina", copy: "Copia", review: "Rivedi copia", confirm: "Conferma copia", cancel: "Annulla",
    edit: "Modifica", omitted: "File esclusi", uncertainFiles: "data o tipo incerto", notSelected: "risultati non selezionati",
    partial: "Scansione parziale. Sono inclusi solo i file indicati qui.",
    stale: "Impossibile verificare alcuni file. Modifica la selezione o ripeti la scansione.",
    move: "Sposta", reviewMove: "Rivedi spostamento", confirmMove: "Conferma spostamento", estimate: "Spazio recuperabile stimato",
    warning: "Rimuovi ogni originale solo dopo la verifica della copia, anche se una copia identica era già presente.",
    removed: "Rimosso dal telefono", retained: "Originale conservato", uncertain: "Rimozione non confermata",
    refused: "Rimozione rifiutata", freeAfter: "Spazio libero sul telefono", observed: "Variazione misurata", unknown: "Non disponibile",
    keep: "Gli originali restano sul telefono. La copia libera 0 B.",
    chooseNamed: "Scegli cartella per", saveNamed: (name: string) => `Salva come ${name} e rivedi la copia`,
    folder: "Scegli cartella", remember: "Ricorda per questo telefono", forget: "Dimentica cartella salvata",
    named: "Destinazione con nome", of: "su", useSaved: "Usa cartella salvata",
    ambiguous: "Più cartelle corrispondono. Scegli una destinazione o modifica le registrazioni nelle Impostazioni.",
    aliasFailure: "Verifica il nome nelle Impostazioni, ricollega la cartella e controlla lo spazio prima di riprovare.",
    archiveLabel: "Etichetta dispositivo per questa cartella", model: "Modello del telefono",
    archiveFailure: "Verifica etichetta, telefono, cartella condivisa e spazio libero. Rivedi il piano per ottenere una nuova cartella disponibile.",
    saved: "Salvata su questo computer", once: "Solo questa volta", available: "disponibili",
    removedDisk: "Cartella salvata non disponibile. Ricollega il disco o scegli un’altra cartella.",
    failed: "Controlla il telefono e la destinazione, poi rivedi il piano.", working: "Verifica dei file…",
    files: "file", phone: "Telefono", progress: "Trasferimento…", complete: "Esito del trasferimento",
    paused: "Trasferimento in pausa", close: "Fine", fullWarning: "Lo spazio potrebbe non bastare per tutte le copie.",
    incomplete: "Trasferimento incompleto", copiedBytes: "Nuove copie verificate",
    ready: "Pronto", changed: "Modificato · ignorato", missing: "Assente", copied: "Copiato e verificato",
    archived: "Copia identica verificata", collision: "Nome occupato · ignorato",
    unavailable: "Controlla il telefono e il disco", full: "Disco pieno", unverified: "Verifica fallita",
    pending: "In attesa", resume: "Riprendi", reviewResume: "Rivedi trasferimento interrotto",
    stop: "Ferma trasferimento", stopping: "Arresto in corso…", stopped: "Arresto richiesto",
    stopFailed: "Impossibile richiedere l’arresto. Controlla l’esito del trasferimento.",
    confirmResume: "Conferma ripresa", retry: "Ricontrolla disco", interrupted: "Trasferimenti interrotti",
  },
};

export interface TransferProps {
  language: Language;
  selection: FileSelection;
  editing: boolean;
  initialReview?: Transfer | null;
  reviewScope?: { partial: boolean; uncertain: number; excluded: number };
  suggestion?: Omit<Extract<FileProposal, { action: "prepare" }>, "action">;
  onCombine?: (mode: Mode, folder?: string, alias?: string, label?: string, kind?: DestinationKind) => void;
  onPause?: () => void;
  resumedPlan?: string;
  onDismissResult?: (report: Transfer) => void;
  onRecheck?: () => Promise<FileSelection | undefined>;
  onApplying?: (active: boolean) => void;
  onPlan?: PlanListener;
}

export function useDestinationChoice(folderPath?: string, name?: string, initialLabel = "", initialKind?: DestinationKind) {
  const [folder, setFolder] = useState(folderPath);
  const [alias, setAlias] = useState(name);
  const [kind, setKind] = useState(initialKind);
  const [label, setLabel] = useState(initialLabel);
  const professional = useOperator() && !!alias;
  function choose(path?: string, destination?: string, requestedKind?: DestinationKind) {
    setFolder(path);
    setAlias(destination);
    setKind(requestedKind);
    setLabel("");
  }
  const archiveLabel = professional && label.trim() ? label.trim() : undefined;
  return { folder, alias, kind, choose, professional, label, setLabel, archiveLabel };
}

export function DestinationPicker({ serial, language, disabled, primary, perform, choice, clearFailure, missing }: {
  serial: string; language: Language; disabled: boolean; primary: boolean;
  perform: (task: () => Promise<void>) => Promise<void>;
  choice: ReturnType<typeof useDestinationChoice>; clearFailure: () => void; missing?: string;
}) {
  const t = transferLabels[language];
  return <>
    <button className={primary ? "primary" : undefined} disabled={disabled} onClick={() => perform(async () => {
      const chosen = await chooseFolder();
      if (chosen) choice.choose(chosen);
    })}><FolderOpen />{missing ? `${t.chooseNamed} ${missing}` : t.folder}</button>
    <NamedDestinations serial={serial} language={language} disabled={disabled} onChoose={name => {
      choice.choose(undefined, name);
      clearFailure();
    }} />
    {choice.professional && !missing && <label className="archive-label">{t.archiveLabel}
      <input value={choice.label} maxLength={32} placeholder={t.model} disabled={disabled}
        onChange={event => choice.setLabel(event.target.value)} />
    </label>}
  </>;
}

export function TransferActions({ language, selection, editing, suggestion, initialReview, reviewScope,
  onPause, onApplying, onCombine, onPlan, onRecheck, resumedPlan, onDismissResult }: TransferProps) {
  const t = transferLabels[language];
  const [mode, setMode] = useState<Mode | undefined>(initialReview?.mode);
  const [amount, setAmount] = useState("");
  const move = mode === "move";
  const [deleting, setDeleting] = useState<"draft" | "review">();
  const reviewLabel = move ? t.reviewMove : t.review;
  const [saved, setSaved] = useState<Destination>();
  const choice = useDestinationChoice(undefined, suggestion?.destination_alias, "", suggestion?.destination_kind);
  const { folder, alias, kind, professional, archiveLabel, choose, setLabel } = choice;
  const operator = useOperator();
  const [failure, setFailure] = useState(initialReview === null);
  const [missingName, setMissingName] = useState<string>();
  const [checkingName, setCheckingName] = useState(initialReview === null ? suggestion?.destination_alias : undefined);
  const [matches, setMatches] = useState<Awaited<ReturnType<typeof namedDestinations>>>([]);
  // A failed preview can also mean an existing disk is offline or full.
  // Offer first-time setup only if the active registry confirms the name is absent.
  useEffect(() => {
    if (!checkingName) return;
    let cancelled = false;
    namedDestinations(selection.serial).then(entries => {
      if (cancelled) return;
      const candidates = entries.filter(entry => entry.name.toLowerCase() === checkingName.toLowerCase() ||
        (kind && entry.kind === kind));
      if (candidates.length > 1) {
        setMatches(candidates);
      } else if (!candidates.length && suggestion?.operation === "copy") {
        setMissingName(checkingName);
        setFailure(false);
      }
    }).catch(() => { /* Keep the original error if the registry is unavailable. */ }).finally(() => {
      if (!cancelled) setCheckingName(undefined);
    });
    return () => { cancelled = true; };
  }, [selection.serial, checkingName, kind, suggestion?.operation]);
  const setup = mode === "copy" && missingName && (alias === missingName || folder) ? missingName : undefined;
  const ambiguous = matches.length > 1 && alias === suggestion?.destination_alias;
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<Progress>();
  const [running, setRunning] = useState(false);
  const snapshot = useMemo(() => ({ selection, reviewScope }), [selection, reviewScope]);
  const [plan, setPlan] = useState<{ data: Transfer; snapshot: typeof snapshot } | undefined>(
    () => initialReview ? { data: initialReview, snapshot } : undefined);
  const report = plan?.data;
  const preview = report?.status === "preview";
  const notice = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (preview) notice.current?.scrollIntoView?.({ block: "start" });
  }, [preview, report]);
  const destination = alias ?? folder ?? saved?.destination;
  const unavailable = alias === undefined && !folder && saved?.destination && saved.free_bytes === null;
  const disabled = busy || !!checkingName || editing || !selection.count;
  const choosing = mode === "copy" && suggestion?.operation === "copy" &&
    ((!destination && !suggestion.destination_alias) || (!!setup && !folder)) && !suggestion.target_bytes && !busy;
  usePlanStage(onPlan, preview ? "review" : mode && !report ? (choosing ? "choosing" : "draft") : undefined);
  const stale = preview && alias && report.items.some(item => item.outcome !== "ready");
  if (plan && preview && plan.snapshot !== snapshot && !running) setPlan(undefined);
  // Once the same plan has a fresh resume review, PendingTransfers owns
  // its progress and outcome. Leave unrelated drafts alone.
  if (report?.status === "paused" && report.plan === resumedPlan) {
    setPlan(undefined);
    setMode(undefined);
  }
  // Bulk edits or Undo can bring back uncertain images while a draft is open.
  // Require another operation choice before reviewing the changed set.
  if (!running && selection.needs_review?.length && (move || deleting)) {
    setMode(undefined);
    setDeleting(undefined);
  }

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

  async function start(next: Mode | "delete", autoReview = false) {
    setPlan(undefined);
    if (next !== "copy" && selection.needs_review?.length) {
      const eligible = await onRecheck?.();
      if (!eligible?.count || eligible.needs_review?.length) return;
    }
    setDeleting(next === "delete" ? (autoReview ? "review" : "draft") : undefined);
    if (next === "delete") {
      setMode(undefined);
      return;
    }
    setMode(next);
    if (!suggestion && alias === undefined) {
      void perform(async () => setSaved(await savedDestination(selection.serial)));
    }
  }

  const lastSuggestion = useRef<TransferProps["suggestion"]>(initialReview ? suggestion : undefined);
  useEffect(() => {
    if (!suggestion || lastSuggestion.current === suggestion || running || busy || editing) return;
    lastSuggestion.current = suggestion;
    if (suggestion.target_bytes) setAmount(goalAmount(suggestion.target_bytes));
    choose(undefined, suggestion.destination_alias, suggestion.destination_kind);
    setSaved(undefined);
    start(suggestion.operation, !!suggestion.scope || !!suggestion.criteria);
  }, [suggestion, running, busy, editing]);

  async function confirm() {
    if (disabled || stale || !report || !preview || plan?.snapshot !== snapshot) return;
    setRunning(true);
    onApplying?.(true);
    setProgress(undefined);
    await perform(async () => {
      const data = await confirmTransfer(report, setProgress);
      setPlan({ snapshot, data });
      if (data.status === "paused") onPause?.();
    });
    setRunning(false);
    onApplying?.(false);
  }

  return <section className={preview ? "transfer-actions reviewing" : "transfer-actions"}>
    {!running && (!report || preview) && <div className="transfer-choices">
      <button disabled={disabled} aria-pressed={mode === "copy"} onClick={() => start("copy")}><Copy />{t.copy}</button>
      <button disabled={disabled} aria-pressed={move} onClick={() => start("move")}><FolderInput />{t.move}</button>
      <button disabled={disabled} aria-pressed={!!deleting} onClick={() => start("delete")}><Trash2 />{t.delete}</button>
    </div>}
    {deleting && <DeleteActions language={language} editing={editing} snapshot={snapshot} onApplying={onApplying} onPlan={onPlan}
      autoReview={deleting === "review"} close={() => setDeleting(undefined)} />}
    {mode && <>
      {suggestion?.target_bytes && !running && (!report || preview) && <StorageGoal
        language={language} amount={amount} operation={mode} disabled={busy || editing}
        selectedBytes={report?.estimate ?? selection.bytes}
        onChange={value => { setAmount(value); setPlan(undefined); }} />}
      {!report && <>
        <DestinationPicker serial={selection.serial} language={language} disabled={disabled}
          missing={setup && !folder ? setup : undefined} primary={(!!setup && !folder) || !destination || !!unavailable}
          perform={perform} choice={choice} clearFailure={() => { setMissingName(undefined); setMatches([]); setFailure(false); }} />
        {suggestion && !destination && alias === undefined && <button disabled={disabled} onClick={() => perform(async () => {
          const result = await savedDestination(selection.serial);
          if (!result.destination) throw new Error("no_preference");
          setSaved(result);
        })}>{t.useSaved}</button>}
        {onCombine && !suggestion?.target_bytes && <button disabled={disabled} onClick={() => onCombine(mode, folder, alias, archiveLabel, kind)}>
          {language === "it" ? "Gestisci gli screenshot a parte" : "Review screenshots separately"}
        </button>}
        {destination && !(setup && !folder) && <><strong>{destination}</strong><small>{alias ? t.named : folder ? t.once : t.saved}</small></>}
        {unavailable && <small role="alert">{t.removedDisk}</small>}
        {folder && setup && !operator && <button disabled={disabled} onClick={() => perform(async () => {
          await namedDestinations(selection.serial, { action: "register", name: setup, folder, kind: suggestion?.destination_kind });
          setMissingName(undefined);
          choose(undefined, setup);
          const data = await review(selection, "copy", undefined, setup);
          setPlan({ data, snapshot });
        })}>{t.saveNamed(setup)}</button>}
        {folder && !setup && <button disabled={disabled} onClick={() => perform(async () => {
          setSaved(await savedDestination(selection.serial, folder));
          choose();
        })}>{t.remember}</button>}
        {!alias && saved?.destination && <button disabled={disabled} onClick={() => perform(async () => {
          setSaved(await savedDestination(selection.serial, null));
        })}>{t.forget}</button>}
      </>}
      <p ref={notice} className="transfer-explanation"><ShieldCheck />{move ? t.warning : t.keep}</p>
      {!checkingName && (ambiguous ? <>
        <small role="alert">{t.ambiguous}</small>
        {matches.map(entry => <button key={entry.id} disabled={disabled || entry.status !== "ready"} onClick={() => {
          choose(undefined, entry.name);
          setFailure(false);
          setMatches([]);
        }}>{entry.name} · {entry.destination}</button>)}
      </> : failure && <small role="alert">{professional ? t.archiveFailure : alias ? t.aliasFailure : t.failed}</small>)}
      {(busy || checkingName) && !running && <small role="status">{t.working}</small>}
      {!report && !ambiguous && (!setup || folder) && <button className={destination && !unavailable ? "primary" : undefined} disabled={disabled || !destination || !!unavailable || (!!suggestion?.target_bytes && !targetBytes(amount))}
        onClick={() => perform(async () => {
          const data = await review(selection, mode, folder, alias, archiveLabel, kind);
          setPlan({ data, snapshot });
        })}>
        {reviewLabel}
      </button>}
      {report && <>
        <h3>{running ? t.progress : preview ? reviewLabel : report.status === "paused" ? t.paused : t.complete}</h3>
        <TransferSummary report={report} language={language} running={running} progress={progress} />
        {preview && !running && <>
          {reviewScope && <small>{t.omitted} · {reviewScope.uncertain + reviewScope.excluded}
            {!!reviewScope.uncertain && ` · ${reviewScope.uncertain} ${t.uncertainFiles}`}
            {!!reviewScope.excluded && ` · ${reviewScope.excluded} ${t.notSelected}`}</small>}
          {reviewScope?.partial && <small>{t.partial}</small>}
          {stale ? <small role="alert">{t.stale}</small> :
            <button className="primary" disabled={disabled || !report.items.some(i => i.outcome === "ready")}
              onClick={confirm}>{move ? t.confirmMove : t.confirm}</button>}
          <button disabled={disabled} onClick={() => {
            setLabel(report.archive_label ?? "");
            setPlan(undefined);
          }}>{t.edit}</button>
        </>}
      </>}
      {!running && <button disabled={busy || editing} onClick={() => {
        if (report && !preview) onDismissResult?.(report);
        setPlan(undefined);
        setMode(undefined);
        setCheckingName(undefined);
        setMissingName(undefined);
        setMatches([]);
        setFailure(false);
        choose();
      }}>{report && !preview ? t.close : t.cancel}</button>}
    </>}
  </section>;
}

function StopTransfer({ report, language }: { report: Transfer; language: Language }) {
  const t = transferLabels[language];
  const [stopping, setStopping] = useState(false);
  const [failed, setFailed] = useState(false);
  async function stop() {
    setStopping(true);
    setFailed(false);
    try { await stopTransfer(report); } catch { setFailed(true); setStopping(false); }
  }
  return <>
    <button disabled={stopping} onClick={stop}>{stopping ? t.stopping : t.stop}</button>
    {failed && <small role="alert">{t.stopFailed}</small>}
  </>;
}

export function TransferSummary({ report, language, running, progress }: {
  report: Transfer; language: Language; running: boolean; progress?: Progress;
}) {
  const t = transferLabels[language];
  const move = report.mode === "move";
  const preview = report.status === "preview" || report.status === "dry_run";
  const compact = preview && report.items.every(item => item.outcome === "ready" && !item.removal);
  const items = running ? null : <ul>{report.items.map(item => <li key={item.id}>
    {item.path}<small>→ {item.target}</small><strong>{t[item.outcome]}</strong>
    {move && item.removal && item.removal !== item.outcome && <small>{t[item.removal]}</small>}
  </li>)}</ul>;
  return <>
        <small>{report.destination_name ?? report.alias ?? t.phone} · {report.serial} → {report.destination}</small>
        <strong>{report.count.toLocaleString(language)} {report.count === 1 ? "file" : t.files} · {size(report.bytes, language)}</strong>
        {move && preview && <small>{t.estimate} · {size(report.estimate, language)}</small>}
        {report.status !== "preview" && report.copied_bytes != null &&
          <small>{t.copiedBytes} · {size(report.copied_bytes, language)}</small>}
        {!preview && <>
          {report.status === "partial" && <small role="alert">{t.incomplete}</small>}
          <small>{t.freeAfter} · {report.phone_free_after === null ? t.unknown : size(report.phone_free_after, language)}</small>
          <small>{t.observed} · {report.measured_change_bytes === null ? t.unknown : size(report.measured_change_bytes, language)}</small>
        </>}
        {report.free_bytes !== null && <small>{size(report.free_bytes, language)}
          {report.capacity_bytes != null && ` ${t.of} ${size(report.capacity_bytes, language)}`} {t.available}</small>}
        {report.free_bytes !== null && report.free_bytes < report.items.reduce((sum, item) =>
          sum + (item.outcome === "ready" ? item.size : 0), 0) && <small role="alert">{t.fullWarning}</small>}
        {report.status === "paused" && report.cause && <small role="status">{t[report.cause]}</small>}
        {running ? <div role="status">
          <StopTransfer report={report} language={language} />
          <progress value={progress?.done ?? 0} max={report.count} />
          {progress && <small>{progress.done}/{report.count} · {progress.item.path} · {t[progress.item.outcome]}</small>}
        </div> : compact ? <details key={report.plan}>
          <summary>{language === "it" ? "Controlla i percorsi dei file" : "Check file paths"}</summary>
          {items}
        </details> : items}
  </>;
}

export function PendingTransfers({ serial, language, refresh, editing, onApplying, reviewScope, onReviewed, onDismissResult }: {
  onReviewed?: (plan: string) => void;
  onDismissResult?: TransferProps["onDismissResult"];
  reviewScope?: TransferProps["reviewScope"];
  serial: string; language: Language; refresh?: number; editing?: boolean; onApplying?: (active: boolean) => void;
}) {
  const t = transferLabels[language];
  const [jobs, setJobs] = useState<Job[]>([]);
  const [retry, setRetry] = useState(0);
  const [checking, setChecking] = useState(false);
  const [failure, setFailure] = useState(false);
  const [progress, setProgress] = useState<Progress>();
  const [report, setReport] = useState<Transfer>();
  const [reviewedScope, setReviewedScope] = useState<TransferProps["reviewScope"]>();
  const [running, setRunning] = useState(false);
  if (!running && report?.status === "dry_run" && reviewedScope !== reviewScope) setReport(undefined);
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
      const review = await reviewResume(serial, job);
      onReviewed?.(review.plan);
      setReport(review);
      setReviewedScope(reviewScope);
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
    <h3>{report?.status === "complete" || report?.status === "partial" ? t.complete : t.interrupted}</h3>
    {failure && <small role="alert">{t.failed}</small>}
    {report ? <>
      <strong>{t[report.mode]}</strong>
      <p className="transfer-explanation"><ShieldCheck />{report.mode === "move" ? t.warning : t.keep}</p>
      <TransferSummary report={report} language={language} running={running} progress={progress} />
      {report.status === "dry_run" && <button disabled={running || editing} className="primary" onClick={resume}>{t.confirmResume}</button>}
      <button disabled={running || editing} onClick={() => {
        if (report.status !== "dry_run") onDismissResult?.(report);
        setReport(undefined);
      }}>{report.status === "dry_run" ? t.cancel : t.close}</button>
    </> : <>
      {jobs.map(job => <div key={job.plan}>
        <strong>{t[job.mode]} · {job.done}/{job.count} · {size(job.bytes, language)}</strong>
        {job.copied_bytes != null && <small>{t.copiedBytes} · {size(job.copied_bytes, language)}</small>}
        <small>{job.destination}</small>
        {job.cause && <small>{t[job.cause]}</small>}
        {job.available ? <button disabled={checking || editing} onClick={() => check(job)}>{t.resume}</button> :
          <small>{t.removedDisk}</small>}
      </div>)}
      {checking && <small>{t.working}</small>}
      <button disabled={checking} onClick={() => {setFailure(false); setRetry(n => n + 1);}}>{t.retry}</button>
    </>}
  </section>;
}
