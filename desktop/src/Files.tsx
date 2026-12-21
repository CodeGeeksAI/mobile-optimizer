import { useMemo, useState } from "react";
import {
  ChevronLeft, ChevronRight, File, FileAudio, FileImage, FileText, FileVideo,
  Info, LayoutGrid, List, RefreshCw, Square,
} from "lucide-react";
import { size, type Language } from "./i18n";
import { useFileScan, type PhoneFile } from "./useFileScan";
import { useSelection, type FileIdentity } from "./useSelection";
import { useFileGoals, type Goals } from "./useGoals";
import { SelectionSummary } from "./SelectionSummary";
import { PendingTransfers } from "./Transfer";
import { FileActions } from "./CombinedReview";
import { MediaPreview } from "./MediaPreview";
import { PhotoPreview, PhotoThumbnail } from "./PhotoPreview";
import { fileLabels } from "./fileLabels";
import { FileFilters, FileOrigin, useFileFilters } from "./fileFilters";
import "./files.css";

interface Props { serial: string; language: Language; active?: boolean; goals?: Goals }
const pageSize = 60;

function FileIcon({ file }: { file: PhoneFile }) {
  const Icon = file.category === "Images" ? FileImage :
    file.category === "Videos" ? FileVideo : file.category === "Audio" ? FileAudio :
    file.category === "Documents" ? FileText : File;
  return <span className="file-icon" aria-hidden="true"><Icon /></span>;
}

function name(file: FileIdentity) {
  return file.path.split("/").at(-1);
}

export function Files(props: Props) {
  return <FileWorkspace key={props.serial} {...props} />;
}

function FileWorkspace(props: Props) {
  const [generation, restart] = useState(0);
  const selection = useSelection(props.serial);
  return <Collection key={generation} {...props} selection={selection} refresh={() => restart(g => g + 1)} />;
}

function Collection({ serial, language, active = true, selection, refresh, goals }: Props & {
  selection: ReturnType<typeof useSelection>;
  refresh: () => void;
}) {
  const t = fileLabels[language];
  const [transferRefresh, refreshTransfers] = useState(0);
  const { scan, cancel } = useFileScan(serial);
  const { files, status, gaps, sources } = scan;
  const filters = useFileFilters(serial, files, status === "scanning");
  const { matching } = filters;
  const matchingPending = filters.pending || filters.failed;
  const finding = filters.pending || Boolean(filters.applied && status === "scanning" && !matching.length);
  const { selection: current, selectedIds, failed, edit, toggle } = selection;
  const hasScreenshot = useMemo(() => selectedIds.size > 0 &&
    files.some(file => selectedIds.has(file.id) && file.categories?.includes("screenshot")), [files, selectedIds]);
  const [applying, setApplying] = useState(false);
  const busy = selection.busy || applying;
  const goal = useFileGoals(goals, filters, selection, status, busy, active);
  const matchingBytes = useMemo(() => matching.reduce((total, file) => total + file.size, 0), [matching]);
  const [grid, setGrid] = useState(false);
  const [focusedId, focus] = useState<string>();
  const index = Math.max(0, matching.findIndex(file => file.id === focusedId));
  const item = matching[index];
  const mediaKind = item?.path.toLowerCase().endsWith(".pdf") ? "pdf" :
    item?.category === "Audio" || item?.category === "Videos" ? "media" : undefined;
  const start = Math.floor(index / pageSize) * pageSize;
  const page = matching.slice(start, start + pageSize);
  const canNarrow = useMemo(() => {
    const matchingIds = new Set(matching.map(file => file.id));
    return current?.files.some(file => !matchingIds.has(file.id)) ?? false;
  }, [matching, current]);
  const date = new Intl.DateTimeFormat(language, { dateStyle: "medium" });
  const modified = (file: PhoneFile) => file.modified > 0 && file.modified <= 8.64e12
    ? date.format(file.modified * 1000) : "—";
  const matchingDate = new Intl.DateTimeFormat(language, { dateStyle: "medium", timeZone: "UTC" });
  const skipped = gaps.filter(path => path !== "Shared storage");
  const location = (source: string) => source === "Shared storage" ? t.shared : source;

  return <div className="file-browser">
    <section className="file-results" aria-busy={finding}>
      <div className="file-heading">
        <h2>{t.title}</h2>
        <div className="file-layout">
          <button aria-pressed={!grid} aria-label={t.list} onClick={() => setGrid(false)}><List /></button>
          <button aria-pressed={grid} aria-label={t.grid} onClick={() => setGrid(true)}><LayoutGrid /></button>
        </div>
      </div>
      <div className="file-heading">
        <div className="file-counts">
          {finding ? (scan.count > 0 && <strong>{scan.count.toLocaleString(language)} {t.scanned}</strong>) :
            <strong aria-label={t.matching}>{matching.length.toLocaleString(language)} {matching.length === 1 ? t.oneFile : t.files} · {size(matchingBytes, language)}</strong>}
          {status === "partial" ? <details className="scan-coverage">
            <summary><Info size={14} />{t.partial}</summary>
            <p>{t.gaps}</p>
            {skipped.length > 0 && <small>{skipped.join(" · ")}</small>}
          </details> : (!finding || status !== "complete") && <small role="status">{t[status]}</small>}
        </div>
        {status === "scanning"
          ? <button onClick={cancel}><Square />{t.stop}</button>
          : <button disabled={busy} onClick={refresh}><RefreshCw />{t.refresh}</button>}
      </div>
      {goal.question && <div className="file-request">
        <small>{language === "it" ? "Richiesta" : "Request"}</small>
        <q>{goal.question}</q>
      </div>}
      <FileFilters filters={filters} language={language} />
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
      {(status === "complete" || status === "partial") && !matchingPending && !matching.length && <p>{t.empty}</p>}
      {finding && !item && <div className="file-placeholders" aria-hidden="true">
        <span /><span /><span />
      </div>}
      {item && <>
        {!grid && <div className="file-columns">
          <small>{t.name}</small><small>{item.date?.day ? t.matchedDate : t.modified}</small><small>{t.size}</small>
        </div>}
        <div key={start} className={grid ? "file-page file-grid" : "file-page"}>
          {page.map(file => <div key={file.id} className="file-row">
            <input className="file-mark" type="checkbox" aria-label={`${t.mark} ${name(file)}`}
              checked={selectedIds.has(file.id)} disabled={busy} onChange={() => toggle(file)} />
            <button data-file-id={file.id} title={file.path} aria-current={file.id === item.id || undefined}
              className="file-entry" onClick={() => focus(file.id)}>
              {grid && active && file.category === "Images"
                ? <PhotoThumbnail serial={serial} file={file} fallback={<FileIcon file={file} />} />
                : <FileIcon file={file} />}
              <strong>{name(file)}</strong>
              {!grid && <small>{file.date?.day
                ? matchingDate.format(new Date(file.date.day + "T00:00:00Z"))
                : modified(file)}</small>}
              <small>{size(file.size, language)}</small>
            </button>
          </div>)}
        </div>
        {matching.length > pageSize && <div className="file-pager">
          <button aria-label={t.previous} disabled={!start} onClick={() => focus(matching[start - pageSize].id)}><ChevronLeft /></button>
          <small>{start + 1}–{start + page.length} / {matching.length}</small>
          <button aria-label={t.next} disabled={start + pageSize >= matching.length} onClick={() => focus(matching[start + pageSize].id)}><ChevronRight /></button>
        </div>}
      </>}
    </section>
    <aside className="file-details">
      <PendingTransfers editing={busy} onApplying={setApplying} serial={serial} key={serial} language={language} refresh={transferRefresh} />
      <SelectionSummary language={language} selection={current} />
      {current && (!!current.count || !!goal.suggestion?.target_bytes) && <FileActions key={goal.revision} hasScreenshot={hasScreenshot} suggestion={goal.suggestion}
        onApplying={setApplying} onPause={() => refreshTransfers(n => n + 1)} language={language} selection={current}
        editing={busy || goal.waiting} />}
      {item && <>
        <div className="file-heading">
          <h3>{t.details}</h3>
          <div className="file-pager">
            <button aria-label={t.back} disabled={!index} onClick={() => focus(matching[index - 1].id)}><ChevronLeft /></button>
            <button aria-label={t.forward} disabled={index + 1 >= matching.length} onClick={() => focus(matching[index + 1].id)}><ChevronRight /></button>
          </div>
        </div>
        {active && focusedId === item.id && item.category === "Images"
          ? <PhotoPreview serial={serial} file={item}
              language={language} fallback={<FileIcon file={item} />} navigate={step => {
                const target = matching[index + step];
                if (target) focus(target.id);
              }} />
          : active && focusedId === item.id && mediaKind
            ? <MediaPreview key={`${item.id}-${item.modified}-${item.size}`} serial={serial} file={item} language={language} kind={mediaKind} />
            : <FileIcon file={item} />}
        <h3>{name(item)}</h3>
        <dl>
          <div><dt>{t.size}</dt><dd>{size(item.size, language)}</dd></div>
          <div><dt>{t.modified}</dt><dd>{modified(item)}</dd></div>
          <FileOrigin file={item} language={language} />
          <dt>{t.path}</dt><dd>{item.path}</dd>
        </dl>
      </>}
    </aside>
  </div>;
}
