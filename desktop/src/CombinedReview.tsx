import { TransferProgress } from "./TransferProgress";
import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { FolderOpen } from "lucide-react";
import { fileCount, size } from "./i18n";
import type { FileIdentity, FileSelection } from "./useSelection";
import { usePlanStage } from "./useGoals";
import { chooseFolder, confirmTransfer, review, reviewResume, savedDestination,
  type Destination, type DestinationKind, type Layout, type Mode, type ProgressState, type Transfer } from "./transferBridge";
import { DestinationPicker, ScopeWarnings, useDestinationChoice, TransferActions, transferLabels, TransferSummary, type TransferProps } from "./Transfer";
import { confirmDeletion, deletionLabels, DeletionSummary, reviewDeletion, trashBlocked, type Deletion } from "./DeleteActions";

const labels = {
  en: {
    title: "Combined review", overlap: "Screenshots in both groups", undecided: "Choose an action",
    all: "Apply to undecided screenshots", skip: "Leave on phone", review: "Review operations",
    edit: "Change choices", pending: "Awaiting a choice", skipStep: "Skip", skipped: "Skipped",
    stale: "Files or storage changed. Check the phone and disks, then review again.",
    failed: "Check the phone, archive and trash folders. Review activity before retrying.",
    waiting: "Waiting for a successful, verified transfer. Deletion needs separate approval.",
    partial: "Check unconfirmed removals on the phone and in Activity. Review only retained or pending files again.",
    measured: "Overall measured change", results: "Results", none: "No screenshots in this selection.",
  },
  it: {
    title: "Riepilogo operazioni", overlap: "Screenshot in entrambi i gruppi", undecided: "Scegli un’azione",
    all: "Applica agli screenshot ancora da decidere", skip: "Lascia sul telefono", review: "Rivedi operazioni",
    edit: "Modifica le scelte", pending: "Da decidere", skipStep: "Salta", skipped: "Saltata",
    stale: "File o spazio cambiati. Controlla il telefono e i dischi, poi rivedi le operazioni.",
    failed: "Controlla il telefono, l’archivio e il cestino. Verifica le attività prima di riprovare.",
    waiting: "In attesa del trasferimento verificato. L’eliminazione richiede un’approvazione separata.",
    partial: "Verifica le rimozioni incerte sul telefono e in Attività. Rivedi solo i file conservati o in attesa.",
    measured: "Variazione complessiva misurata", results: "Esiti", none: "La selezione non contiene screenshot.",
  },
};

type Choice = "transfer" | "trash" | "skip";
type Choices = Record<string, Choice>;
type Split = {
  serial: string; mode: Mode; count: number; bytes: number; estimate: number;
  transfer_count: number; trash_count: number; conflicts: FileIdentity[]; unresolved: number;
  transfer: FileSelection | null; trash: FileSelection | null;
};
type Plan = Transfer | Deletion;
type Start = { mode: Mode; folder?: string; alias?: string; label?: string; kind?: DestinationKind; layout?: Layout };

export function FileActions({ hasScreenshot, ...props }: TransferProps & { hasScreenshot: boolean }) {
  const { suggestion } = props;
  const [manual, setManual] = useState<Start | null>();
  const request = suggestion?.delete_category === "screenshot" && suggestion.operation !== "delete"
    ? { mode: suggestion.operation, alias: suggestion.destination_alias, kind: suggestion.destination_kind } : undefined;
  const combined = manual === undefined ? request : manual;
  return combined
    ? <CombinedReview {...props} start={combined} close={() => setManual(null)} />
    : <TransferActions {...props} suggestion={request ? undefined : suggestion}
        onCombine={hasScreenshot ? (mode, folder, alias, label, kind, layout) => setManual({ mode, folder, alias, label, kind, layout }) : undefined} />;
}

function CombinedReview(props: TransferProps & { start: Start; close: () => void }) {
  const { selection, language, editing, start, close } = props;
  const { serial } = selection;
  const { mode } = start;
  const t = labels[language], transfer = transferLabels[language], deletion = deletionLabels[language];
  const choice = useDestinationChoice(start.folder, start.alias, start.label, start.kind, start.layout);
  const { folder, alias, archiveLabel } = choice;
  const [trashFolder, setTrashFolder] = useState<string>();
  const [saved, setSaved] = useState<Destination>();
  const [choices, setChoices] = useState<Choices>({});
  const [group, setGroup] = useState<{ snapshot: FileSelection; choices: Choices; data: Split }>();
  const [preview, setPreview] = useState<{ group: Split; plans: Plan[]; scope: TransferProps["reviewScope"] }>();
  const [planning, setPlanning] = useState<ProgressState>();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState(false);
  const split = group?.snapshot === selection ? group.data : undefined;
  const resolving = group?.choices !== choices;
  const disabled = editing || busy;
  // Wait for a running step to finish before dismissing its controls.
  if (!editing && preview && preview.scope !== props.reviewScope) setPreview(undefined);
  usePlanStage(props.onPlan, preview ? "review" : "draft");
  const destination = alias ?? folder ?? saved?.destination;
  const unavailable = alias === undefined && !folder && !!saved?.destination && saved.free_bytes === null;

  useEffect(() => {
    let stale = false;
    if (props.suggestion || alias !== undefined) return;
    savedDestination(serial).then(result => { if (!stale) setSaved(result); }).catch(() => {});
    return () => { stale = true; };
  }, [serial, props.suggestion, alias]);

  useEffect(() => {
    let stale = false;
    setPreview(undefined);
    setFailure(false);
    // Keep choices for all remaining conflicts after a manual exclusion.
    const ids = new Set(selection.files.map(file => file.id));
    const remaining = Object.fromEntries(Object.entries(choices).filter(([id]) => ids.has(id)));
    if (Object.keys(remaining).length !== Object.keys(choices).length) {
      setChoices(remaining);
      return;
    }
    invoke<Split>("combine_files", { serial, mode, selection, choices }).then(data => {
      if (stale) return;
      if (data.serial !== serial || data.mode !== mode || data.count > selection.count ||
          data.conflicts.some(file => !ids.has(file.id))) throw new Error("invalid_report");
      if (!data.unresolved) {
        const { transfer, trash } = data;
        if (transfer?.serial !== serial || trash?.serial !== serial ||
            transfer.count !== data.transfer_count || trash.count !== data.trash_count ||
            [...transfer.files, ...trash.files].some(file => !ids.delete(file.id))) {
          throw new Error("invalid_selection");
        }
      }
      setGroup({ snapshot: selection, choices, data });
    }).catch(() => { if (!stale) setFailure(true); });
    return () => { stale = true; };
  }, [selection, mode, choices, serial]);

  async function perform(task: () => Promise<void>) {
    setBusy(true);
    setFailure(false);
    try { await task(); } catch { setFailure(true); } finally { setBusy(false); }
  }

  function choose(id: string | null, value: string) {
    if (!split) return;
    const updated = { ...choices };
    for (const file of split.conflicts) {
      if (id ? file.id !== id : updated[file.id]) continue;
      if (value) updated[file.id] = value as Choice;
      else delete updated[file.id];
    }
    setChoices(updated);
  }

  function options() {
    return <>
      <option value="">{t.undecided}</option>
      <option value="transfer">{transfer[mode]}</option>
      <option value="trash">{deletion.trash}</option>
      <option value="skip">{t.skip}</option>
    </>;
  }

  async function plan(skipTransfer = false) {
    if (!split?.transfer || !split.trash || split.unresolved || disabled || resolving) return;
    const plans: Plan[] = [];
    if (!skipTransfer && split.transfer.count) {
      try {
        plans.push(await review(split.transfer, mode, folder, alias, archiveLabel, choice.kind, setPlanning, choice.layout));
      } finally {
        setPlanning(undefined);
      }
    }
    if (split.trash.count) {
      // Declining the transfer before it starts creates a new, independent review.
      const { serial, files, count, bytes, excluded, scope } = split.trash;
      const selected = skipTransfer ? { serial, files, count, bytes, excluded, scope, previous: null } : split.trash;
      plans.push(await reviewDeletion(selected, "trash", trashFolder, plans[0]?.plan));
    }
    if (plans.length) setPreview({ group: split, plans, scope: props.reviewScope });
  }

  return <section className="transfer-actions combined" aria-label={t.title}>
    <h3>{t.title}</h3>
    {failure && <small role="alert">{t.failed}</small>}
    {planning ? <TransferProgress language={language} progress={planning} /> :
      ((!split || resolving) && !failure || busy) && <small role="status">{transfer.working}</small>}
    {split && (preview?.group === split
      ? <ReviewedSteps {...props} key={preview.plans[0].plan} editing={disabled} plans={preview.plans}
          edit={() => {
            const first = preview.plans[0];
            if (!isTrash(first)) choice.setReviewedLayout(first.layout ?? undefined);
            setPreview(undefined);
          }} skipTransfer={() => perform(() => plan(true))} close={close} />
      : <>
        <strong>{transfer[mode]} · {split.transfer_count} / {deletion.trash} · {split.trash_count}</strong>
        <small role="status">{fileCount(split.count, language)} · {transfer.estimate} · {size(split.estimate, language)}</small>
        {split.conflicts.length ? <>
          <strong>{t.overlap} · {split.conflicts.length}</strong>
          {split.unresolved > 0 && <small>{t.pending} · {split.unresolved}</small>}
          {split.unresolved > 1 && <label>{t.all}
            <select disabled={disabled} value="" onChange={event => choose(null, event.target.value)}>{options()}</select>
          </label>}
          <ul>{split.conflicts.map(file => <li key={file.id}>
            <label>{file.path}
              <select disabled={disabled} value={choices[file.id] ?? ""} onChange={event => choose(file.id, event.target.value)}>
                {options()}
              </select>
            </label>
          </li>)}</ul>
        </> : <small>{t.none}</small>}
        {split.transfer_count > 0 && <>
          <DestinationPicker serial={serial} language={language} disabled={disabled}
            primary={!destination || unavailable} perform={perform} choice={choice} clearFailure={() => setFailure(false)} />
          {destination && <small>{transfer[mode]} → {destination}</small>}
          {unavailable && <small role="alert">{transfer.removedDisk}</small>}
        </>}
        {split.trash_count > 0 && <>
          <button disabled={disabled} onClick={() => perform(async () => {
            const chosen = await chooseFolder();
            if (chosen) setTrashFolder(chosen);
          })}><FolderOpen />{deletion.change}</button>
          <small>{deletion.trash} → {trashFolder ?? deletion.default}</small>
        </>}
        <button className="primary" disabled={disabled || resolving || !!split.unresolved || !split.count ||
          (!!split.transfer_count && (!destination || unavailable))} onClick={() => perform(plan)}>{t.review}</button>
      </>)}
    {!preview && <button disabled={disabled} onClick={close}>{transfer.cancel}</button>}
  </section>;
}

function isTrash(plan: Plan): plan is Deletion {
  return plan.mode === "trash" || plan.mode === "permanent";
}

function ReviewedSteps({ plans, language, phoneName, reviewScope, onRescan, onListChanged, editing, edit, close, skipTransfer, onApplying, onPause }: TransferProps & {
  plans: Plan[]; edit: () => void; close: () => void; skipTransfer: () => void;
}) {
  const t = labels[language], transfer = transferLabels[language], deletion = deletionLabels[language];
  const [approved, approve] = useState(false);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [running, setRunning] = useState<string>();
  const [progress, setProgress] = useState<ProgressState>();
  const [results, setResults] = useState<Plan[]>([]);
  const [resume, setResume] = useState<Transfer>();
  const [checking, setChecking] = useState(false);
  const [failure, setFailure] = useState<"failed" | "stale">();
  const disabled = editing || !!running || checking;
  const before = results[0]?.phone_free_before;
  const after = results.at(-1)?.phone_free_after;
  const included = plans.filter(plan => !skipped.includes(plan.plan));
  const count = included.reduce((sum, plan) => sum + plan.count, 0);
  const estimate = included.filter(plan => plan.mode !== "copy")
    .reduce((total, plan) => total + plan.items.reduce((sum, item) =>
      item.outcome === "ready" ? sum + item.size : sum, 0), 0);

  function waiting(plan: Plan) {
    return isTrash(plan) && !!plan.after_transfer &&
      !results.some(row => row.plan === plan.after_transfer && row.status === "complete");
  }

  async function recheck(paused: Transfer) {
    setChecking(true);
    setFailure(undefined);
    try { setResume(await reviewResume(paused.serial, paused, setProgress)); }
    catch { setFailure("stale"); }
    finally { setChecking(false); }
  }

  async function confirm(plan: Plan) {
    if (disabled || failure || waiting(plan) || (isTrash(plan) && (!approved || trashBlocked(plan)))) return;
    setRunning(plan.plan);
    setProgress(undefined);
    approve(false);
    onApplying?.(true);
    try {
      const result = isTrash(plan) ? await confirmDeletion(plan, setProgress) : await confirmTransfer(plan, setProgress);
      const completed = [...results.filter(row => row.plan !== plan.plan), result];
      setResults(completed);
      setResume(undefined);
      if (result.status !== "complete") return;
      if (!isTrash(result) && result.items.some(item =>
        !["copied", "archived"].includes(item.outcome) || (result.mode === "move" && item.removal !== "removed"))) {
        setFailure("failed");
        return;
      }
      // Recheck the original plan reference, never replace it with a fresh file list.
      const next = plans.find(p => !skipped.includes(p.plan) && !completed.some(row => row.plan === p.plan));
      if (next) {
        const { serial, mode, plan } = next;
        const valid = await invoke<boolean>("recheck_step", { serial, mode, plan }).catch(() => false);
        if (!valid) setFailure("stale");
      }
    } catch {
      setFailure("failed");
      onPause?.();
    } finally {
      setRunning(undefined);
      onApplying?.(false);
    }
  }

  return <>
    {!results.length && <strong>{fileCount(count, language)} · {transfer.estimate} · {size(estimate, language)}</strong>}
    {plans.map(plan => {
      const result = results.find(item => item.plan === plan.plan);
      const report = resume?.plan === plan.plan ? resume : result ?? plan;
      const title = isTrash(report) ? deletion.trash : transfer[report.mode];
      if (skipped.includes(plan.plan)) return <small key={plan.plan}>{title} · {t.skipped}</small>;
      return <section key={plan.plan} aria-label={title} className="combined-step">
        {result && !resume && <h3>{title} · {result.status === "paused" ? transfer.paused : t.results}</h3>}
        {isTrash(report) ? <>
          <DeletionSummary report={report} language={language} phoneName={phoneName}
            disabled={disabled || waiting(plan)} approved={approved} approve={approve}
            confirm={failure ? undefined : () => confirm(report)}>
            {included.every(isTrash) && <ScopeWarnings language={language} reviewScope={reviewScope}
              onRescan={onRescan} disabled={disabled} />}
            {waiting(plan) && !failure && <small>{t.waiting}</small>}
          </DeletionSummary>
          {report.status === "partial" && <small role="alert">{t.partial}</small>}
        </> : <>
          <TransferSummary report={report} language={language} running={(!result || !!resume) && running === plan.plan}
            phoneName={phoneName} reviewScope={resume ? undefined : reviewScope} onRescan={onRescan} progress={progress}
            disabled={disabled} confirm={failure ? undefined : () => confirm(report)} />
          {checking && progress && <TransferProgress language={language} progress={progress} />}
          {report.status === "paused" &&
            <button disabled={disabled} onClick={() => recheck(report)}>{transfer.reviewResume}</button>}
        </>}
        {!result && !failure && <>
          <button disabled={disabled} onClick={() => {
            approve(false);
            if (!isTrash(plan) && included.some(isTrash)) skipTransfer();
            else setSkipped([...skipped, plan.plan]);
          }}>
            {t.skipStep} · {title}
          </button>
        </>}
      </section>;
    })}
    {running && plans.some(plan => plan.plan === running && isTrash(plan)) && progress &&
      <TransferProgress language={language} progress={progress} label={deletion.trashing} />}
    {failure && <small role="alert">{t[failure]}</small>}
    {!!results.length && <strong role="status">{t.measured} · {before == null || after == null ? transfer.unknown : size(after - before, language)}</strong>}
    {!results.length && !failure && <button disabled={disabled} onClick={edit}>{t.edit}</button>}
    <button disabled={disabled} onClick={() => {
      if (results.some(row => row.status === "paused")) onPause?.();
      close();
      if (results.some(row => row.mode !== "copy")) onListChanged?.();
    }}>{results.length || failure ? transfer.close : transfer.cancel}</button>
  </>;
}
