import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { FolderOpen } from "lucide-react";
import { size } from "./i18n";
import type { FileIdentity, FileSelection } from "./useSelection";
import { chooseFolder, confirmTransfer, review, savedDestination,
  type Destination, type Mode, type Progress, type Transfer } from "./transferBridge";
import { TransferActions, transferLabels, TransferSummary, type TransferProps } from "./Transfer";
import { confirmDeletion, deletionLabels, DeletionSummary, reviewDeletion, trashBlocked, type Deletion } from "./DeleteActions";

const labels = {
  en: {
    title: "Combined review", overlap: "Screenshots in both groups", undecided: "Choose an action",
    all: "Apply to undecided screenshots", skip: "Leave on phone", review: "Review operations",
    edit: "Change choices", pending: "Awaiting a choice", skipStep: "Skip", skipped: "Skipped",
    stale: "Files or storage changed. Check the phone and disks, then review again.",
    failed: "Check the phone, archive and trash folders. Review activity before retrying.",
    measured: "Overall measured change", results: "Results", none: "No screenshots in this selection.",
  },
  it: {
    title: "Riepilogo operazioni", overlap: "Screenshot in entrambi i gruppi", undecided: "Scegli un’azione",
    all: "Applica agli screenshot ancora da decidere", skip: "Lascia sul telefono", review: "Rivedi operazioni",
    edit: "Modifica le scelte", pending: "Da decidere", skipStep: "Salta", skipped: "Saltata",
    stale: "File o spazio cambiati. Controlla il telefono e i dischi, poi rivedi le operazioni.",
    failed: "Controlla il telefono, l’archivio e il cestino. Verifica le attività prima di riprovare.",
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
type Start = { mode: Mode; folder?: string };

export function FileActions({ hasScreenshot, ...props }: TransferProps & { hasScreenshot: boolean }) {
  const { suggestion } = props;
  const [manual, setManual] = useState<Start | null>();
  const request = suggestion?.delete_category === "screenshot" && suggestion.operation !== "delete"
    ? { mode: suggestion.operation } : undefined;
  const combined = manual === undefined ? request : manual;
  return combined
    ? <CombinedReview {...props} start={combined} close={() => setManual(null)} />
    : <TransferActions {...props} suggestion={request ? undefined : suggestion}
        onCombine={hasScreenshot ? (mode, folder) => setManual({ mode, folder }) : undefined} />;
}

function CombinedReview(props: TransferProps & { start: Start; close: () => void }) {
  const { selection, language, editing, start, close } = props;
  const { serial } = selection;
  const { mode } = start;
  const t = labels[language], transfer = transferLabels[language], deletion = deletionLabels[language];
  const [folder, setFolder] = useState(start.folder);
  const [trashFolder, setTrashFolder] = useState<string>();
  const [saved, setSaved] = useState<Destination>();
  const [choices, setChoices] = useState<Choices>({});
  const [group, setGroup] = useState<{ snapshot: FileSelection; choices: Choices; data: Split }>();
  const [preview, setPreview] = useState<{ group: Split; plans: Plan[] }>();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState(false);
  const split = group?.snapshot === selection ? group.data : undefined;
  const resolving = group?.choices !== choices;
  const disabled = editing || busy;
  const destination = folder ?? saved?.destination;
  const unavailable = !folder && !!saved?.destination && saved.free_bytes === null;

  useEffect(() => {
    let stale = false;
    savedDestination(serial).then(result => { if (!stale) setSaved(result); }).catch(() => {});
    return () => { stale = true; };
  }, [serial]);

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

  async function plan() {
    if (!split?.transfer || !split.trash || split.unresolved || disabled || resolving) return;
    const plans: Plan[] = [];
    if (split.transfer.count) plans.push(await review(split.transfer, mode, folder));
    if (split.trash.count) plans.push(await reviewDeletion(split.trash, "trash", trashFolder));
    if (plans.length) setPreview({ group: split, plans });
  }

  return <section className="transfer-actions combined" aria-label={t.title}>
    <h3>{t.title}</h3>
    {failure && <small role="alert">{t.failed}</small>}
    {((!split || resolving) && !failure || busy) && <small role="status">{transfer.working}</small>}
    {split && (preview?.group === split
      ? <ReviewedSteps {...props} plans={preview.plans} edit={() => setPreview(undefined)} close={close} />
      : <>
        <strong>{transfer[mode]} · {split.transfer_count} / {deletion.trash} · {split.trash_count}</strong>
        <small role="status">{split.count} {transfer.files} · {transfer.estimate} · {size(split.estimate, language)}</small>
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
          <button disabled={disabled} onClick={() => perform(async () => {
            const chosen = await chooseFolder();
            if (chosen) setFolder(chosen);
          })}><FolderOpen />{transfer.folder}</button>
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

function ReviewedSteps({ plans, language, editing, edit, close, onApplying, onPause }: TransferProps & {
  plans: Plan[]; edit: () => void; close: () => void;
}) {
  const t = labels[language], transfer = transferLabels[language], deletion = deletionLabels[language];
  const [approved, approve] = useState(false);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [running, setRunning] = useState<string>();
  const [progress, setProgress] = useState<Progress>();
  const [results, setResults] = useState<Plan[]>([]);
  const [failure, setFailure] = useState<"failed" | "stale">();
  const disabled = editing || !!running;
  const before = results[0]?.phone_free_before;
  const after = results.at(-1)?.phone_free_after;
  const included = plans.filter(plan => !skipped.includes(plan.plan));
  const count = included.reduce((sum, plan) => sum + plan.count, 0);
  const estimate = included.filter(plan => plan.mode !== "copy")
    .reduce((total, plan) => total + plan.items.reduce((sum, item) =>
      item.outcome === "ready" ? sum + item.size : sum, 0), 0);

  async function confirm(plan: Plan) {
    if (disabled || failure || (isTrash(plan) && (!approved || trashBlocked(plan)))) return;
    setRunning(plan.plan);
    approve(false);
    onApplying?.(true);
    try {
      const result = isTrash(plan) ? await confirmDeletion(plan) : await confirmTransfer(plan, setProgress);
      const completed = [...results, result];
      setResults(completed);
      if (result.status === "paused") onPause?.();
      // Recheck the original plan reference, never replace it with a fresh file list.
      const next = plans.find(p => !skipped.includes(p.plan) && !completed.some(row => row.plan === p.plan));
      if (next) {
        const { serial, mode, plan } = next;
        const valid = await invoke<boolean>("recheck_step", { serial, mode, plan }).catch(() => false);
        if (!valid) setFailure("stale");
      }
    } catch {
      setFailure("failed");
    } finally {
      setRunning(undefined);
      onApplying?.(false);
    }
  }

  return <>
    {!results.length && <strong>{count} {transfer.files} · {transfer.estimate} · {size(estimate, language)}</strong>}
    {plans.map(plan => {
      const result = results.find(item => item.plan === plan.plan);
      const report = result ?? plan;
      const title = isTrash(report) ? deletion.trash : transfer[report.mode];
      if (skipped.includes(plan.plan)) return <small key={plan.plan}>{title} · {t.skipped}</small>;
      const blocked = isTrash(report) && trashBlocked(report);
      return <section key={plan.plan} aria-label={title} className="combined-step">
        <h3>{title}{result ? " · " + (result.status === "paused" ? transfer.paused : t.results) : ""}</h3>
        {isTrash(report) ? <>
          <small>{report.serial} → {report.destination}</small>
          {!result && <p className="transfer-explanation">{deletion.keep}</p>}
          <DeletionSummary report={report} language={language} />
        </> : <>
          {!result && <p className="transfer-explanation">{report.mode === "move" ? transfer.warning : transfer.keep}</p>}
          <TransferSummary report={report} language={language} running={!result && running === plan.plan} progress={progress} />
        </>}
        {!result && !failure && <>
          {!blocked && plan.items.some(i => i.outcome === "ready") && <>
            {isTrash(plan) && <label><input type="checkbox" checked={approved} disabled={disabled}
              onChange={event => approve(event.target.checked)} /> {deletion.approve}</label>}
            <button className="primary" disabled={disabled || (isTrash(plan) && !approved)}
              onClick={() => confirm(plan)}>{isTrash(plan) ? deletion.confirm : plan.mode === "move" ? transfer.confirmMove : transfer.confirm}</button>
          </>}
          <button disabled={disabled} onClick={() => { approve(false); setSkipped([...skipped, plan.plan]); }}>
            {t.skipStep} · {title}
          </button>
        </>}
      </section>;
    })}
    {running && <small role="status">{transfer.working}</small>}
    {failure && <small role="alert">{t[failure]}</small>}
    {!!results.length && <strong role="status">{t.measured} · {before == null || after == null ? transfer.unknown : size(after - before, language)}</strong>}
    {!results.length && !failure && <button disabled={disabled} onClick={edit}>{t.edit}</button>}
    <button disabled={disabled} onClick={close}>{results.length || failure ? transfer.close : transfer.cancel}</button>
  </>;
}
