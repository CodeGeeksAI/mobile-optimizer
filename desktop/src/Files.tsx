import { useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  ChevronLeft, ChevronRight, File, FileAudio, FileImage, FileText, FileVideo,
  Archive, ChartBar, Info, LayoutGrid, List, RefreshCw, Square,
} from "lucide-react";
import { size, type Language } from "./i18n";
import { useFileScan, type PhoneFile } from "./useFileScan";
import { useSelection, type FileIdentity } from "./useSelection";
import { useFileGoals, type Goals } from "./useGoals";
import { SelectionSummary } from "./SelectionSummary";
import type { Transfer } from "./transferBridge";
import { RemovalOutcome, type RemovalResult } from "./RemovalOutcome";
import { PendingTransfers } from "./Transfer";
import { GuidedArchive, archiveLabels } from "./GuidedArchive";
import { FileActions } from "./CombinedReview";
import { MediaPreview } from "./MediaPreview";
import { PhotoPreview, PhotoThumbnail } from "./PhotoPreview";
import { failureReason, gapDescription } from "./fileTotals";
import { fileLabels } from "./fileLabels";
import { FileFilters, FileOrigin, useFileFilters } from "./fileFilters";
import "./files.css";

interface Props { serial: string; phoneName?: string; language: Language; active?: boolean; goals?: Goals; onChanged?: () => void }
const pageSize = 60;

function FileIcon({ file }: { file: PhoneFile }) {
  const Icon = file.category === "Images" ? FileImage :
    file.category === "Videos" ? FileVideo : file.category === "Audio" ? FileAudio :
    file.category === "Documents" ? FileText : File;
  return <span className="file-icon" data-category={file.category} aria-hidden="true"><Icon /></span>;
}

function name(file: FileIdentity) {
  return file.path.slice(file.path.lastIndexOf("/") + 1);
}

export function Files(props: Props) {
  return <FileWorkspace key={props.serial} {...props} />;
}

function FileWorkspace(props: Props) {
  const [generation, restart] = useState(0);
  const [layout, setLayout] = useState<"grid" | "list">();
  const selection = useSelection(props.serial, props.goals?.editedFiles);
  const [outcome, setOutcome] = useState<RemovalResult>();
  function refresh() {
    props.goals?.editedFiles();
    restart(g => g + 1);
  }
  function listChanged(result?: RemovalResult) {
    selection.restore();
    setOutcome(result);
    props.onChanged?.();
    refresh();
  }
  return <Collection key={generation} {...props} selection={selection} layout={layout} setLayout={setLayout}
    refresh={refresh} listChanged={listChanged} outcome={outcome} dismiss={() => setOutcome(undefined)} />;
}

function Collection({ serial, phoneName, language, active = true, selection, refresh, goals, layout, setLayout, onChanged, listChanged, outcome, dismiss }: Props & {
  selection: ReturnType<typeof useSelection>;
  layout?: "grid" | "list";
  setLayout: (layout?: "grid" | "list") => void;
  refresh: () => void;
  listChanged: (result?: RemovalResult) => void;
  outcome?: RemovalResult;
  dismiss: () => void;
}) {
  const t = fileLabels[language];
  const [transferRefresh, refreshTransfers] = useState(0);
  const [resumedPlan, setResumedPlan] = useState<string>();
  const scanner = useFileScan(serial);
  const { scan, cancel } = scanner;
  const { files, status, sources } = scan;
  const filters = useFileFilters(serial, files, status === "scanning", goals?.editedFiles);
  const matching = goals?.preview ? [] : filters.matching;
  const matchingPending = goals?.preview || filters.pending || filters.failed ||
    status === "failed" || status === "cancelled";
  const finding = goals?.preview || filters.pending || Boolean(filters.applied && status === "scanning" && !matching.length);
  const { selection: current, selectedIds, failed, edit, toggle } = selection;
  const hasScreenshot = useMemo(() => selectedIds.size > 0 &&
    files.some(file => selectedIds.has(file.id) && file.categories?.includes("screenshot")), [files, selectedIds]);
  const [applying, setApplying] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const notifyChange = goals?.setChangingFiles;
  useLayoutEffect(() => {
    notifyChange?.(applying);
    return () => notifyChange?.(false);
  }, [applying, notifyChange]);
  const busy = selection.busy || applying || archiving;
  const goal = useFileGoals(goals, filters, selection, scanner, busy, active, refresh);
  async function dismissResult(report: Transfer) {
    if (report.mode !== "move" || report.serial !== serial) return;
    const removed = new Map(report.items.filter(item => item.removal === "removed").map(item => [item.id, item]));
    if (!removed.size) return;
    onChanged?.();
    // A resumed job may predate the current selection. Keep unrelated marks
    // and replacements at the same path, without an undo to removed files.
    const kept = current?.files.filter(file => {
      const row = removed.get(file.id);
      return !row || row.modified !== file.modified || row.size !== file.size;
    });
    if (current && kept && kept.length !== current.count) {
      if (!kept.length) selection.restore();
      else {
        const next = await edit({ action: "narrow", files: kept, scan_status: current.scope?.status ?? "partial" });
        if (next) selection.restore({ ...next, previous: null });
      }
    }
    refresh();
  }

  // Keep the draft as well as the applied criteria. Typing in the filter
  // editor invalidates a preview even before the next search starts.
  const reviewScope = useMemo(() => {
    const exclusions = new Set(current?.excluded);
    const uncertain = new Set(current?.set_aside);
    // A different search can be open alongside frozen marks. Never count
    // unrelated candidates or count one manual exclusion as uncertain too.
    const inScope = current?.scope && filters.matching.some(file => selectedIds.has(file.id));
    if (inScope) {
      for (const file of filters.uncertain) {
        if (!selectedIds.has(file.id) && !exclusions.has(file.id)) uncertain.add(file.id);
      }
    }
    return {
      archiving, draft: filters.draft, applied: filters.applied, active, conversation: goals?.conversationRevision,
      partial: status !== "complete" || !!current?.scope && current.scope.status !== "complete",
      uncertain: uncertain.size,
      uncertainPaths: uncertain.size ? files.filter(file => uncertain.has(file.id)).map(file => file.path) : [],
      excluded: inScope ? filters.matching.filter(file => exclusions.has(file.id)).length : 0,
    };
  }, [archiving, filters.draft, filters.applied, filters.uncertain, filters.matching, files, active, status, current, selectedIds, goals?.conversationRevision]);
  const matchingBytes = useMemo(() => matching.reduce((total, file) => total + file.size, 0), [matching]);
  const grid = layout ? layout === "grid" :
    ["image", "photo", "chat-photo", "camera-photo", "photo-or-screenshot", "screenshot"].includes(filters.applied?.category ?? "");
  const [comparison, compare] = useState<typeof filters.applied>();
  const maximum = !matchingPending && status !== "scanning" && matching.length > 1
    ? filters.result?.comparisonMax : undefined;
  const comparing = !!maximum && comparison === filters.applied;
  // The same file can appear in two independent searches. An open preview
  // belongs to the result that the owner actually opened.
  const [focused, setFocused] = useState<{ id: string; criteria: typeof filters.applied }>();
  const focusedId = focused?.criteria === filters.applied ? focused?.id : undefined;
  const focus = (id: string) => setFocused({ id, criteria: filters.applied });
  const keyboard = useRef(false);
  const rows = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (keyboard.current) rows.current?.querySelector<HTMLButtonElement>("[aria-current]")?.focus();
    keyboard.current = false;
  }, [focused]);
  const index = Math.max(0, matching.findIndex(file => file.id === focusedId));
  const item = matching[index];
  const mediaKind = item?.path.toLowerCase().endsWith(".pdf") ? "pdf" :
    item?.category === "Audio" || item?.category === "Videos" ? "media" : undefined;
  const start = Math.floor(index / pageSize) * pageSize;
  const page = matching.slice(start, start + pageSize);
  // Names may collide across pages, even with an exact-name filter.
  const ambiguous = useMemo(() => {
    const seen = new Set<string>();
    const repeated = new Set<string>();
    for (const file of matching) {
      const key = name(file).toLowerCase();
      if (seen.has(key)) repeated.add(key);
      seen.add(key);
    }
    return repeated;
  }, [matching]);
  const canNarrow = useMemo(() => {
    const matchingIds = new Set(matching.map(file => file.id));
    return current?.files.some(file => !matchingIds.has(file.id)) ?? false;
  }, [matching, current]);
  const date = new Intl.DateTimeFormat(language, { dateStyle: "medium" });
  const modified = (file: PhoneFile) => file.modified > 0 && file.modified <= 8.64e12
    ? date.format(file.modified * 1000) : "—";
  const matchingDate = new Intl.DateTimeFormat(language, { dateStyle: "medium", timeZone: "UTC" });
  const location = (source: string) => source === "Shared storage" ? t.shared : source;

  return <>
    {archiving && <GuidedArchive applying={applying} setApplying={setApplying} serial={serial} phoneName={phoneName} language={language} scan={scan}
      active={active} onRescan={refresh} onPause={() => refreshTransfers(n => n + 1)}
      close={report => {
        setArchiving(false);
        if (report) void dismissResult(report);
      }} />}
    <div className="file-browser" hidden={archiving}>
    <section className="file-results surface-card" aria-busy={finding}>
      <div className="file-heading">
        <h2>{t.title}</h2>
        <button disabled={busy || goal.waiting || (status !== "complete" && status !== "partial")}
          onClick={() => { goals?.revise(); setArchiving(true); }}>
          <Archive />{archiveLabels[language].title}
        </button>
        <div className="file-views">
          {!!maximum && <button className="compare-sizes" aria-pressed={comparing} title={t.compare}
            aria-label={t.compare} onClick={() => compare(comparing ? undefined : filters.applied)}>
            <ChartBar /><span>{t.compare}</span>
          </button>}
          <div className="file-layout">
            <button aria-pressed={!layout} aria-label={t.auto} title={t.auto} onClick={() => setLayout()}>Auto</button>
            <button aria-pressed={!grid} aria-label={t.list} title={t.list} onClick={() => setLayout("list")}><List /></button>
            <button aria-pressed={grid} aria-label={t.grid} title={t.grid} onClick={() => setLayout("grid")}><LayoutGrid /></button>
          </div>
        </div>
      </div>
      <div className="file-heading">
        <div className="file-counts">
          {finding || status === "failed" || status === "cancelled" ? (scan.count > 0 && <strong>{scan.count.toLocaleString(language)} {t.scanned}</strong>) :
            <strong aria-label={t.matching}>{matching.length.toLocaleString(language)} {matching.length === 1 ? t.oneFile : t.files} · {size(matchingBytes, language)}</strong>}
          {status === "partial" ? <details className="scan-coverage" open={!finding && !matching.length}>
            <summary><Info size={14} />{t.partial}</summary>
            <p>{t.gaps}</p>
            <small>{gapDescription(scan, language)}</small>
          </details> : (!finding || status !== "complete") && <small role="status">{t[status]} {status === "failed" && failureReason(scan.error, language)}</small>}
        </div>
        {status === "scanning"
          ? <button onClick={cancel}><Square />{t.stop}</button>
          : <button disabled={busy} onClick={() => { goals?.stop(); refresh(); }}><RefreshCw />{t.refresh}</button>}
      </div>
      {(goal.question || goals?.previousResults) && <div className="file-request">
        {goals?.previousResults ? <strong>{language === "it" ? "Risultati precedenti" : "Previous results"}</strong>
          : <small>{language === "it" ? "Richiesta" : "Request"}</small>}
        {goal.question && <q title={goal.question}>{goal.question}</q>}
      </div>}
      <FileFilters filters={filters} language={language} completed={status === "complete" || status === "partial"} />
      <div className="file-selection-actions">
        <button disabled={busy || matchingPending || !matching.length}
          onClick={() => edit({ action: "select-matching", files: matching, scan_status: status })}>{t.selectMatching}</button>
        {canNarrow && <button disabled={busy || matchingPending}
          onClick={() => edit({ action: "narrow", files: matching, scan_status: status })}>{t.narrow}</button>}
        {current && Boolean(current.count || current.excluded.length || current.scope) &&
          <button disabled={busy} onClick={() => edit({ action: "clear" })}>{t.clear}</button>}
        {(goal.canUndo || current?.previous) && <button disabled={busy || goal.waiting} onClick={goal.undo}>
          {goal.canUndo ? language === "it" ? "Annulla modifica" : "Undo edit" : t.undo}
        </button>}
        {sources.length > 0 && <details className="file-coverage">
          <summary>{t.sources} ({sources.length})</summary>
          <small>{sources.map(location).join(" · ")}</small>
        </details>}
      </div>
      {failed && <small role="alert">{t.selectionError}</small>}
      {(status === "complete" || status === "partial") && !matchingPending && !matching.length && <p>{status === "partial" ? t.partialEmpty : t.empty}</p>}
      {finding && !item && <div className="file-placeholders" aria-hidden="true">
        <span /><span /><span />
      </div>}
      {item && <>
        {!grid && <div className="file-columns">
          <small>{t.name}</small><small>{item.date?.day ? t.matchedDate : t.modified}</small><small>{t.size}</small>
        </div>}
        <div key={start} ref={rows} className={grid ? "file-page file-grid" : "file-page"}>
          {page.map((file, offset) => {
            const filename = name(file);
            const parent = ambiguous.has(filename.toLowerCase()) ? file.path.slice(0, file.path.lastIndexOf("/")) : "";
            return <div key={file.id} className="file-row">
              <input className="file-mark" type="checkbox" aria-label={`${t.mark} ${filename}${parent ? " · " + parent : ""}`}
                checked={selectedIds.has(file.id)} disabled={busy} onChange={() => toggle(file)} />
              <button data-file-id={file.id} title={file.path} aria-current={file.id === item.id || undefined}
                className="file-entry" onClick={() => focus(file.id)} onKeyDown={event => {
                  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
                  const at = start + offset;
                  const target = event.key === "Home" ? 0 : event.key === "End" ? matching.length - 1 :
                    event.key === "ArrowDown" || grid && event.key === "ArrowRight" ? at + 1 :
                    event.key === "ArrowUp" || grid && event.key === "ArrowLeft" ? at - 1 : undefined;
                  if (target === undefined) return;
                  event.preventDefault();
                  if (matching[target]) {
                    keyboard.current = true;
                    focus(matching[target].id);
                  }
                }}>
                {grid && active && !archiving && file.category === "Images"
                  ? <PhotoThumbnail serial={serial} file={file} fallback={<FileIcon file={file} />} />
                  : <FileIcon file={file} />}
                <span className="file-label">
                  <strong>{filename}</strong>
                  {parent && <span className="file-parent">{parent}</span>}
                </span>
                {!grid && <small>{file.date?.day
                  ? matchingDate.format(new Date(file.date.day + "T00:00:00Z"))
                  : modified(file)}</small>}
                <small>{size(file.size, language)}
                  {comparing && <meter aria-hidden="true" min={0} max={maximum} value={file.size} />}
                </small>
              </button>
            </div>;
          })}
        </div>
        {matching.length > pageSize && <div className="file-pager">
          <button aria-label={t.previous} disabled={!start} onClick={() => focus(matching[start - pageSize].id)}><ChevronLeft /></button>
          <small>{start + 1}–{start + page.length} / {matching.length}</small>
          <button aria-label={t.next} disabled={start + pageSize >= matching.length} onClick={() => focus(matching[start + pageSize].id)}><ChevronRight /></button>
        </div>}
      </>}
    </section>
    <aside className="file-details" onChangeCapture={goals?.revise} onClickCapture={event => {
      // A manual change of operation or destination supersedes a pending proposal.
      if ((event.target as Element).closest(".transfer-actions button")) goals?.revise();
    }}>
      {outcome !== undefined && <RemovalOutcome language={language} result={outcome} close={dismiss} />}
      <div className="surface-card">
        <PendingTransfers phoneName={phoneName} editing={busy} onApplying={setApplying} serial={serial} key={serial} language={language}
          onReviewed={setResumedPlan} onDismissResult={dismissResult} reviewScope={reviewScope} refresh={transferRefresh} />
        <SelectionSummary language={language} selection={current} />
        {current && (!!current.count || !!goal.suggestion?.target_bytes) && <FileActions phoneName={phoneName} onRescan={refresh} key={goal.revision} hasScreenshot={hasScreenshot} suggestion={goal.suggestion} onPlan={goal.setPlan}
          onDeletionResult={listChanged} onListChanged={() => listChanged()}
          onResult={result => {
            if (result.mode === "move" && result.status === "complete" &&
              result.items.every(item => item.removal === "removed")) listChanged(result);
          }}
          resumedPlan={resumedPlan} onDismissResult={dismissResult} initialReview={goal.initialReview} reviewScope={reviewScope}
          onRecheck={() => edit({ action: "for-removal" })}
          onApplying={setApplying} onPause={() => refreshTransfers(n => n + 1)} language={language} selection={current}
          editing={busy || goal.waiting} />}
      </div>
      {item && <section className="surface-card">
        <div className="file-heading">
          <h3>{t.details}</h3>
          <div className="file-pager">
            <button aria-label={t.back} disabled={!index} onClick={() => focus(matching[index - 1].id)}><ChevronLeft /></button>
            <button aria-label={t.forward} disabled={index + 1 >= matching.length} onClick={() => focus(matching[index + 1].id)}><ChevronRight /></button>
          </div>
        </div>
        {active && !archiving && focusedId === item.id && item.category === "Images"
          ? <PhotoPreview serial={serial} file={item}
              language={language} fallback={<FileIcon file={item} />} navigate={step => {
                const target = matching[index + step];
                if (target) focus(target.id);
              }} />
          : active && !archiving && focusedId === item.id && mediaKind
            ? <MediaPreview key={`${item.id}-${item.modified}-${item.size}`} serial={serial} file={item} language={language} kind={mediaKind} />
            : <FileIcon file={item} />}
        <h3>{name(item)}</h3>
        <dl>
          <div><dt>{t.size}</dt><dd>{size(item.size, language)}</dd></div>
          <div><dt>{t.modified}</dt><dd>{modified(item)}</dd></div>
          <FileOrigin file={item} language={language} />
          <dt>{t.path}</dt><dd>{item.path}</dd>
        </dl>
      </section>}
    </aside>
  </div></>;
}
