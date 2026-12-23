import { useEffect, useMemo, useRef, useState } from "react";
import { Copy, FolderInput, FolderOpen, ShieldCheck, Trash2 } from "lucide-react";
import { fileCount, size, type Language } from "./i18n";
import type { FileSelection } from "./useSelection";
import type { FileProposal } from "./assistantBridge";
import { usePlanStage, type PlanListener } from "./useGoals";
import {
  chooseFolder, confirmTransfer, review, savedDestination, pendingTransfers, reviewResume, stopTransfer, type Job,
  type Destination, type DestinationKind, type Layout, type Mode, type ProgressState, type Transfer, type Item,
} from "./transferBridge";
import { goalAmount, StorageGoal, targetBytes } from "./StorageGoal";
import { LayoutSelect, layoutNames } from "./FolderLayout";
import { NamedDestinations, namedDestinations } from "./NamedDestinations";
import { useOperator } from "./OperatorSession";
import { DeleteActions, deletionLabels, type Deletion } from "./DeleteActions";
import { ReviewRoute, reviewSource } from "./ReviewRoute";
import { TransferProgress } from "./TransferProgress";
import "./transfer.css";

export const transferLabels = {
  en: {
    delete: "Delete", copy: "Copy", review: "Review copy", cancel: "Cancel",
    edit: "Edit", details: "Details", inspect: "Inspect", rescan: "Scan again", folders: "folders",
    partial: "Partial scan. There may be more files.", excluded: "Manually excluded",
    uncertainFiles: "Excluded for uncertain date or type", none: "No eligible files.",
    stale: "Some files could not be verified. Edit the selection or scan again.",
    move: "Move", reviewMove: "Review move", estimate: "Estimated recovery",
    warning: "Each original is removed only after verifying its copy, even if it already exists.",
    removed: "Removed from phone", retained: "Original retained", uncertain: "Removal unconfirmed",
    refused: "Removal refused", freeAfter: "Free on phone now", observed: "Measured change", unknown: "Unavailable",
    keep: "The originals stay on the phone.", keepOne: "The original stays on the phone.",
    chooseNamed: "Choose folder for", saveNamed: (name: string) => `Save as ${name} and review copy`,
    folder: "Choose folder", remember: "Remember for this phone", forget: "Forget saved folder",
    named: "Named destination", of: "of", useSaved: "Use saved folder",
    ambiguous: "Several folders match. Choose a destination or edit the registrations in Settings.",
    aliasFailure: "Check this name in Settings, reconnect its folder and verify free space before reviewing again.",
    archiveLabel: "Device label for this folder", model: "Phone model",
    archiveFailure: "Check the device label, phone, shared folder and free space. Review again for a new available folder.",
    saved: "Saved on this computer", once: "Only this time", available: "available",
    removedDisk: "Saved folder unavailable. Reconnect it or choose another folder.",
    failed: "Check the phone, destination and free space, then review again.", working: "Checking files…",
    phone: "Phone", complete: "Transfer results",
    paused: "Transfer paused", close: "Done", fullWarning: "The copies may not fit in this folder.",
    incomplete: "Transfer incomplete", copiedBytes: "Verified new copies",
    ready: "Ready", changed: "Changed · skipped", missing: "Missing", copied: "Copied and verified",
    archived: "Identical copy verified", collision: "Name taken · skipped",
    unavailable: "Check the phone and storage", full: "Storage full", unverified: "Verification failed",
    pending: "Pending", resume: "Resume", reviewResume: "Review interrupted transfer",
    stop: "Stop transfer", stopping: "Stopping safely…", stopped: "Stop requested",
    stopFailed: "Could not request a stop. Check the transfer result.",
    retry: "Check storage again", interrupted: "Interrupted transfers",
  },
  it: {
    delete: "Elimina", copy: "Copia", review: "Rivedi copia", cancel: "Annulla",
    edit: "Modifica", details: "Dettagli", inspect: "Esamina", rescan: "Ripeti scansione", folders: "cartelle",
    partial: "Scansione incompleta. Potrebbero esserci altri file.", excluded: "Esclusi manualmente",
    uncertainFiles: "Esclusi per data o tipo incerti", none: "Nessun file idoneo.",
    stale: "Impossibile verificare alcuni file. Modifica la selezione o ripeti la scansione.",
    move: "Sposta", reviewMove: "Rivedi spostamento", estimate: "Spazio recuperabile stimato",
    warning: "Ogni originale verrà rimosso solo dopo la verifica della copia, anche se già presente.",
    removed: "Rimosso dal telefono", retained: "Originale conservato", uncertain: "Rimozione non confermata",
    refused: "Rimozione rifiutata", freeAfter: "Spazio libero sul telefono", observed: "Variazione misurata", unknown: "Non disponibile",
    keep: "Gli originali restano sul telefono.", keepOne: "L’originale resta sul telefono.",
    chooseNamed: "Scegli cartella per", saveNamed: (name: string) => `Salva come ${name} e rivedi la copia`,
    folder: "Scegli cartella", remember: "Ricorda per questo telefono", forget: "Dimentica cartella salvata",
    named: "Destinazione con nome", of: "su", useSaved: "Usa cartella salvata",
    ambiguous: "Più cartelle corrispondono. Scegli una destinazione o modifica le registrazioni nelle Impostazioni.",
    aliasFailure: "Verifica il nome nelle Impostazioni, ricollega la cartella e controlla lo spazio prima di riprovare.",
    archiveLabel: "Etichetta dispositivo per questa cartella", model: "Modello del telefono",
    archiveFailure: "Verifica etichetta, telefono, cartella condivisa e spazio libero. Rivedi il piano per ottenere una nuova cartella disponibile.",
    saved: "Salvata su questo computer", once: "Solo questa volta", available: "disponibili",
    removedDisk: "Cartella salvata non disponibile. Ricollega il disco o scegli un’altra cartella.",
    failed: "Controlla il telefono, la destinazione e lo spazio libero, poi rivedi il piano.", working: "Verifica dei file…",
    phone: "Telefono", complete: "Esito del trasferimento",
    paused: "Trasferimento in pausa", close: "Fine", fullWarning: "Lo spazio potrebbe non bastare per tutte le copie.",
    incomplete: "Trasferimento incompleto", copiedBytes: "Nuove copie verificate",
    ready: "Pronto", changed: "Modificato · ignorato", missing: "Assente", copied: "Copiato e verificato",
    archived: "Copia identica verificata", collision: "Nome occupato · ignorato",
    unavailable: "Controlla il telefono e il disco", full: "Disco pieno", unverified: "Verifica fallita",
    pending: "In attesa", resume: "Riprendi", reviewResume: "Rivedi trasferimento interrotto",
    stop: "Ferma trasferimento", stopping: "Arresto in corso…", stopped: "Arresto richiesto",
    stopFailed: "Impossibile richiedere l’arresto. Controlla l’esito del trasferimento.",
    retry: "Ricontrolla disco", interrupted: "Trasferimenti interrotti",
  },
};

export interface TransferProps {
  language: Language;
  selection: FileSelection;
  editing: boolean;
  initialReview?: Transfer | null;
  phoneName?: string;
  onRescan?: () => void;
  reviewScope?: { partial: boolean; uncertain: number; uncertainPaths?: string[]; excluded: number; requireMediaApproval?: boolean };
  suggestion?: Omit<Extract<FileProposal, { action: "prepare" }>, "action">;
  onCombine?: (mode: Mode, folder?: string, alias?: string, label?: string, kind?: DestinationKind, layout?: Layout) => void;
  onPause?: () => void;
  resumedPlan?: string;
  archiveOnly?: boolean;
  onResult?: (report: Transfer) => void;
  onListChanged?: () => void;
  onDeletionResult?: (report: Deletion | null) => void;
  onDismissResult?: (report: Transfer) => void;
  onRecheck?: () => Promise<FileSelection | undefined>;
  onApplying?: (active: boolean) => void;
  onPlan?: PlanListener;
}

export function useDestinationChoice(folderPath?: string, name?: string, initialLabel = "", initialKind?: DestinationKind, initialLayout?: Layout) {
  const [folder, setFolder] = useState(folderPath);
  const [alias, setAlias] = useState(name);
  const [kind, setKind] = useState(initialKind);
  const [label, setLabel] = useState(initialLabel);
  const [layout, setLayout] = useState(initialLayout);
  // Opening Edit alone must not turn a saved default into an explicit override.
  const [reviewedLayout, setReviewedLayout] = useState<Layout>();
  const professional = useOperator() && !!alias;
  function choose(path?: string, destination?: string, requestedKind?: DestinationKind) {
    setLayout(undefined);
    setReviewedLayout(undefined);
    setFolder(path);
    setAlias(destination);
    setKind(requestedKind);
    setLabel("");
  }
  const archiveLabel = professional && label.trim() ? label.trim() : undefined;
  return { folder, alias, kind, choose, professional, label, setLabel, archiveLabel,
    layout, setLayout, shownLayout: layout ?? reviewedLayout, setReviewedLayout };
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
    {choice.shownLayout && <LayoutSelect language={language} scope="once" layout={choice.shownLayout} disabled={disabled} onChange={choice.setLayout} />}
    {choice.professional && !missing && <label className="archive-label">{t.archiveLabel}
      <input value={choice.label} maxLength={32} placeholder={t.model} disabled={disabled}
        onChange={event => choice.setLabel(event.target.value)} />
    </label>}
  </>;
}

export function TransferActions({ language, selection, editing, suggestion, initialReview, reviewScope, phoneName, onRescan,
  onPause, onApplying, onCombine, onPlan, onRecheck, resumedPlan, archiveOnly, onResult, onDeletionResult, onListChanged, onDismissResult }: TransferProps) {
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
  const [progress, setProgress] = useState<ProgressState>();
  const [running, setRunning] = useState(false);
  const snapshot = useMemo(() => ({ selection, reviewScope }), [selection, reviewScope]);
  const [plan, setPlan] = useState<{ data: Transfer; snapshot: typeof snapshot } | undefined>(
    () => initialReview ? { data: initialReview, snapshot } : undefined);
  const report = plan?.data;
  const preview = report?.status === "preview";
  const destination = alias ?? folder ?? saved?.destination;
  const unavailable = alias === undefined && !folder && saved?.destination && saved.free_bytes === null;
  const disabled = busy || !!checkingName || editing || !selection.count;
  const choosing = mode === "copy" && suggestion?.operation === "copy" &&
    ((!destination && !suggestion.destination_alias) || (!!setup && !folder)) && !suggestion.target_bytes && !busy;
  usePlanStage(onPlan, preview ? "review" : mode && !report ? (choosing ? "choosing" : "draft") : undefined);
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
    setProgress(undefined);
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
    if (disabled || !report || !preview || plan?.snapshot !== snapshot) return;
    setRunning(true);
    onApplying?.(true);
    await perform(async () => {
      const data = await confirmTransfer(report, setProgress);
      setPlan({ snapshot, data });
      onResult?.(data);
      if (data.status === "paused") onPause?.();
    });
    setRunning(false);
    onApplying?.(false);
  }

  return <section className={preview ? "transfer-actions reviewing" : "transfer-actions"}>
    {!running && !report && !deleting && <div className="transfer-choices">
      <button disabled={disabled} aria-pressed={mode === "copy"} onClick={() => start("copy")}><Copy />{t.copy}</button>
      <button disabled={disabled || (archiveOnly && !!selection.needs_review?.length)} aria-pressed={move} onClick={() => start("move")}><FolderInput />{t.move}</button>
      {!archiveOnly && <button disabled={disabled} onClick={() => start("delete")}><Trash2 />{t.delete}</button>}
    </div>}
    {deleting && <DeleteActions onResult={onDeletionResult} rescan={onListChanged ?? onRescan} language={language} editing={editing} snapshot={snapshot} onApplying={onApplying} onPlan={onPlan}
      autoReview={deleting === "review"} phoneName={phoneName} close={() => setDeleting(undefined)}>
      <ScopeWarnings language={language} reviewScope={reviewScope} onRescan={onRescan} disabled={disabled} />
    </DeleteActions>}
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
        {onCombine && !suggestion?.target_bytes && <button disabled={disabled} onClick={() => onCombine(mode, folder, alias, archiveLabel, kind, choice.layout)}>
          {language === "it" ? "Gestisci gli screenshot a parte" : "Review screenshots separately"}
        </button>}
        {destination && !(setup && !folder) && <><strong>{destination}</strong><small>{alias ? t.named : folder ? t.once : t.saved}</small></>}
        {unavailable && <small role="alert">{t.removedDisk}</small>}
        {folder && setup && !operator && <button disabled={disabled} onClick={() => perform(async () => {
          await namedDestinations(selection.serial, { action: "register", name: setup, folder, kind: suggestion?.destination_kind });
          setMissingName(undefined);
          choose(undefined, setup);
          const data = await review(selection, "copy", undefined, setup, undefined, undefined, setProgress);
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
      {!report && <p className="transfer-explanation"><ShieldCheck />{move ? t.warning : selection.count === 1 ? t.keepOne : t.keep}</p>}
      {!checkingName && (ambiguous ? <>
        <small role="alert">{t.ambiguous}</small>
        {matches.map(entry => <button key={entry.id} disabled={disabled || entry.status !== "ready"} onClick={() => {
          choose(undefined, entry.name);
          setFailure(false);
          setMatches([]);
        }}>{entry.name} · {entry.destination}</button>)}
      </> : failure && <small role="alert">{professional ? t.archiveFailure : alias ? t.aliasFailure : t.failed}</small>)}
      {(busy || checkingName) && !running && (busy && progress
        ? <TransferProgress progress={progress} language={language} /> : <small role="status">{t.working}</small>)}
      {!report && !ambiguous && (!setup || folder) && <button className={destination && !unavailable ? "primary" : undefined} disabled={disabled || !destination || !!unavailable || (!!suggestion?.target_bytes && !targetBytes(amount))}
        onClick={() => perform(async () => {
          const data = await review(selection, mode, folder, alias, archiveLabel, kind, setProgress, choice.layout);
          setPlan({ data, snapshot });
        })}>
        {reviewLabel}
      </button>}
      {report && <>
        {!preview && <h3>{report.status === "paused" ? t.paused : t.complete}</h3>}
        <TransferSummary report={report} language={language} running={running} progress={progress}
          phoneName={phoneName} reviewScope={reviewScope} onRescan={onRescan} disabled={disabled} confirm={confirm} />
        {preview && !running && <>
          <button disabled={disabled} onClick={() => {
            setLabel(report.archive_label ?? "");
            if (!operator) choice.setReviewedLayout(report.layout ?? undefined);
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

function targetPath(report: Transfer, item: Item) {
  // A verified copy (including one reused on resume) has an absolute path.
  return item.target.startsWith("/") ? item.target : report.destination.replace(/\/$/, "") + "/" + item.target;
}

function folderOf(path: string) {
  return path.slice(0, path.lastIndexOf("/") + 1);
}

function TransferItems({ report, language }: { report: Transfer; language: Language }) {
  const t = transferLabels[language];
  return <ul>{report.items.map(item => <li key={item.id}>
    {item.path}<small>→ {targetPath(report, item)}</small><strong>{t[item.outcome]}</strong>
    {report.mode === "move" && item.removal && item.removal !== item.outcome && <small>{t[item.removal]}</small>}
  </li>)}</ul>;
}

type SummaryProps = Pick<TransferProps, "language" | "phoneName" | "reviewScope" | "onRescan"> & {
  report: Transfer; running: boolean; progress?: ProgressState; disabled?: boolean; confirm?: () => void;
};

export function ScopeWarnings({ language, reviewScope, onRescan, disabled }:
  Pick<SummaryProps, "language" | "reviewScope" | "onRescan" | "disabled">) {
  const t = transferLabels[language];
  const [inspect, setInspect] = useState(false);
  return <>
    {!!reviewScope?.uncertain && <>
      <small>{t.uncertainFiles} · {fileCount(reviewScope.uncertain, language)}</small>
      {!!reviewScope.uncertainPaths?.length && <>
        <button aria-expanded={inspect} onClick={() => setInspect(!inspect)}>{t.inspect}</button>
        {inspect && <ul>{reviewScope.uncertainPaths.map(path => <li key={path}>{path}</li>)}</ul>}
      </>}
    </>}
    {!!reviewScope?.excluded && <small>{t.excluded} · {fileCount(reviewScope.excluded, language)}</small>}
    {reviewScope?.partial && <>
      <small>{t.partial}</small>
      {onRescan && <button disabled={disabled} onClick={onRescan}>{t.rescan}</button>}
    </>}
  </>;
}

function TransferReview({ report, language, phoneName, reviewScope, onRescan, disabled, confirm }: SummaryProps) {
  const t = transferLabels[language];
  const review = useRef<HTMLDivElement>(null);
  useEffect(() => {
    review.current?.scrollIntoView?.({ block: "nearest" });
  }, []);
  const ready = report.items.filter(item => item.outcome === "ready");
  const warnings = new Set<string>();
  const resumed = report.status === "dry_run";
  let blocked = false;
  for (const item of report.items) {
    if (!["ready", "copied", "archived"].includes(item.outcome)) {
      warnings.add(t[item.outcome]);
      if (resumed || report.alias) blocked = true;
    }
    if (item.removal && !["removed", "retained"].includes(item.removal)) warnings.add(t[item.removal]);
  }
  const files = ready.length ? ready : report.items;
  const targets = new Set(files.map(item => folderOf(targetPath(report, item))));
  const folders = (count: number) => `${count.toLocaleString(language)} ${t.folders}`;
  const source = reviewSource(files, language);
  const target = targets.size === 1 ? folderOf(targetPath(report, files[0])) :
    `${report.destination} · ${folders(targets.size)}`;
  const name = report.destination_name ?? report.alias;
  const from = phoneName ?? t.phone;
  const total = ready.reduce((sum, item) => sum + item.size, 0);
  const lowSpace = report.free_bytes !== null && report.free_bytes < total;
  const [approved, approve] = useState(false);
  const media = reviewScope?.requireMediaApproval && report.mode === "move";
  const action = `${t[report.mode]} ${fileCount(ready.length, language)}`;
  return <div className="transfer-review" ref={review}>
    <ReviewRoute language={language} from={`${from} · ${source}`} to={name ? `${name} · ${target}` : target} />
    {ready.length > 0 && <p className="transfer-explanation"><ShieldCheck />
      {report.mode === "move" ? t.warning : ready.length === 1 ? t.keepOne : t.keep}
    </p>}
    <ScopeWarnings language={language} reviewScope={reviewScope} onRescan={onRescan} disabled={disabled} />
    {warnings.size > 0 && <div role="alert">
      {Array.from(warnings).join(" · ")}
      {blocked && <small>{t.stale}</small>}
    </div>}
    {lowSpace && <small role="alert">{t.fullWarning}</small>}
    {report.free_bytes === null && <small role="alert">{t.removedDisk}</small>}
    {!ready.length && <small role="alert">{t.none}</small>}
    <details>
      <summary>{t.details}</summary>
      <small>{report.serial} · {fileCount(report.count, language)} · {size(report.bytes, language)}</small>
      {report.free_bytes !== null && <small>{size(report.free_bytes, language)}
        {report.capacity_bytes != null && ` ${t.of} ${size(report.capacity_bytes, language)}`} {t.available}</small>}
      {report.layout && <small>{layoutNames[language][report.layout]}</small>}
      {resumed && !!report.copied_bytes && <small>{t.copiedBytes} · {size(report.copied_bytes, language)}</small>}
      <TransferItems report={report} language={language} />
    </details>
    {confirm && !blocked && report.free_bytes !== null && ready.length > 0 &&
      <>
        {media && <label><input type="checkbox" checked={approved} disabled={disabled}
          onChange={event => approve(event.target.checked)} />{deletionLabels[language].approve}</label>}
        <button className="primary" disabled={disabled || (media && !approved)}
          onClick={confirm}>{resumed ? `${t.resume} · ${action}` : action}</button>
      </>}
  </div>;
}

export function TransferSummary(props: SummaryProps) {
  const { report, language, running, progress } = props;
  const t = transferLabels[language];
  if (running) return <>
    <TransferProgress language={language} progress={progress ?? { phase: "destination" }} />
    <StopTransfer report={report} language={language} />
  </>;
  if (report.status === "preview" || report.status === "dry_run") {
    return <TransferReview {...props} key={report.plan} />;
  }
  return <>
    <strong>{fileCount(report.count, language)} · {size(report.bytes, language)}</strong>
    {report.copied_bytes != null && <small>{t.copiedBytes} · {size(report.copied_bytes, language)}</small>}
    {report.status === "partial" && <small role="alert">{t.incomplete}</small>}
    <small>{t.freeAfter} · {report.phone_free_after === null ? t.unknown : size(report.phone_free_after, language)}</small>
    <small>{t.observed} · {report.measured_change_bytes === null ? t.unknown : size(report.measured_change_bytes, language)}</small>
    {report.status === "paused" && report.cause && <small role="status">{t[report.cause]}</small>}
    <TransferItems report={report} language={language} />
  </>;
}

export function PendingTransfers({ serial, phoneName, language, refresh, editing, onApplying, reviewScope, onReviewed, onDismissResult }: {
  phoneName?: string;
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
  const [progress, setProgress] = useState<ProgressState>();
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
      const review = await reviewResume(serial, job, setProgress);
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
      <TransferSummary report={report} language={language} running={running} progress={progress}
        phoneName={phoneName} disabled={editing} confirm={resume} />
      {!running && <button disabled={editing} onClick={() => {
        if (report.status !== "dry_run") onDismissResult?.(report);
        setReport(undefined);
      }}>{report.status === "dry_run" ? t.cancel : t.close}</button>}
    </> : <>
      {jobs.map(job => <div key={job.plan}>
        <strong>{t[job.mode]} · {job.done}/{job.count} · {size(job.bytes, language)}</strong>
        {job.copied_bytes != null && <small>{t.copiedBytes} · {size(job.copied_bytes, language)}</small>}
        <small>{job.destination}</small>
        {job.cause && <small>{t[job.cause]}</small>}
        {job.available ? <button disabled={checking || editing} onClick={() => check(job)}>{t.resume}</button> :
          <small>{t.removedDisk}</small>}
      </div>)}
      {checking && progress && <TransferProgress language={language} progress={progress} />}
      <button disabled={checking} onClick={() => {setFailure(false); setRetry(n => n + 1);}}>{t.retry}</button>
    </>}
  </section>;
}
