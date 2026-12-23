import { useMemo, useState } from "react";
import type { CleanupGroup, CleanupItem, CleanupPlan } from "./cleanupReport";
import { fileCount, size, type Language } from "./i18n";
import { MediaPreview } from "./MediaPreview";
import { PhotoPreview } from "./PhotoPreview";
import { StorageSize } from "./storageDisplay";
import { TransferActions } from "./Transfer";
import type { RemovalResult } from "./RemovalOutcome";
import { Folder, ListChecks } from "lucide-react";
import type { PhoneFile } from "./useFileScan";
import type { useSelection } from "./useSelection";

const text = {
  en: {
    preview: "Inspect", close: "Close", modified: "Modified", selected: "Selected", clear: "Clear selection",
    select: (count: number) => `Select ${count} loaded files`,
    add: (count: number) => `Add ${fileCount(count, "en")}`,
    folders: "Selected files by folder",
    inspectOnly: "Inspection only. Some paths cannot be verified for file operations.",
    failed: "Unable to update the selection. Check the phone and scan again.",
  },
  it: {
    preview: "Esamina", close: "Chiudi", modified: "Ultima modifica", selected: "Selezionati", clear: "Azzera selezione",
    select: (count: number) => `Seleziona ${count} file caricati`,
    add: (count: number) => `Aggiungi ${count} file`,
    folders: "File selezionati per cartella",
    inspectOnly: "Sola consultazione. Alcuni percorsi non sono verificabili per le operazioni sui file.",
    failed: "Impossibile aggiornare la selezione. Controlla il telefono e ripeti la scansione.",
  },
};

export function eligible(item: CleanupItem): item is PhoneFile {
  return !!item.id && !!item.category && item.modified != null;
}

function SelectedFolders({ files, language }: { files: { path: string; size: number }[]; language: Language }) {
  const folders = new Map<string, { count: number; bytes: number }>();
  for (const file of files) {
    const path = file.path.slice(0, file.path.lastIndexOf("/") + 1);
    const total = folders.get(path) ?? { count: 0, bytes: 0 };
    total.count++;
    total.bytes += file.size;
    folders.set(path, total);
  }
  return <details className="cleanup-folders">
    <summary>{text[language].folders} · {folders.size}</summary>
    {[...folders].map(([path, total]) => <div key={path}>
      <Folder size={15} aria-hidden="true" /><span>{path}</span>
      <small>{fileCount(total.count, language)} · {size(total.bytes, language)}</small>
    </div>)}
  </details>;
}

type Props = {
  marks: ReturnType<typeof useSelection>;
  phoneName?: string;
  plan: CleanupPlan;
  group: CleanupGroup;
  items: CleanupItem[];
  language: Language;
  archiveOnly: boolean;
  loading: boolean;
  applying: boolean;
  onApplying: (active: boolean) => void;
  onRemoval: (result: RemovalResult) => void;
  onRescan: () => void;
};

export function CleanupFiles({ marks, phoneName, plan, group, items, language, archiveOnly, loading, applying, onApplying, onRemoval, onRescan }: Props) {
  const { serial } = plan;
  const t = text[language];
  const { selection, selectedIds, busy, failed, toggle, edit } = marks;
  const [inspect, setInspect] = useState<string>();
  const files = items.filter(eligible);
  const excluded = new Set(selection?.excluded);
  const remaining = files.filter(file => !selectedIds.has(file.id) && !excluded.has(file.id));
  const current = files.find(file => file.id === inspect);
  const scope = useMemo(() => ({
    partial: group.coverage !== "complete",
    uncertain: selection?.needs_review?.length ?? 0,
    excluded: selection?.excluded.length ?? 0,
    requireMediaApproval: group.contains_media,
  }), [selection, group]);
  const disabled = loading || busy || applying;

  return <>
    {files.length !== items.length && <p>{t.inspectOnly}</p>}
    <div className="cleanup-selection">
      {group.handling === "review" && files.length > 1 && remaining.length > 0 &&
        <button disabled={disabled} onClick={() => edit({
          action: "add-matching", files: remaining, scan_status: scope.partial ? "partial" : "complete",
        })}><ListChecks size={16} aria-hidden="true" />
          {selection?.count || excluded.size ? t.add(remaining.length) : t.select(remaining.length)}
        </button>}
      {!!selection?.count && <strong>{t.selected} · {fileCount(selection.count, language)} · {size(selection.bytes, language)}</strong>}
      {(!!selection?.count || excluded.size > 0) && <button disabled={disabled}
        onClick={() => edit({ action: "clear" })}>{t.clear}</button>}
    </div>
    {selection && selection.count > 1 && <SelectedFolders files={selection.files} language={language} />}
    <ul className="cleanup-list">{items.map(item => <li key={item.path}>
      {eligible(item) ? <label>
        <input type="checkbox" checked={selectedIds.has(item.id)} disabled={disabled}
          onChange={() => toggle(item)} />
        <span>{item.path}</span>
      </label> : <span>{item.path}</span>}
      <StorageSize bytes={item.size} language={language} />
      {eligible(item) && <button aria-expanded={inspect === item.id} disabled={applying}
        onClick={() => setInspect(inspect === item.id ? undefined : item.id)}>
        {inspect === item.id ? t.close : t.preview}
      </button>}
    </li>)}</ul>
    {current && <div className="cleanup-preview">
      <strong>{current.path}</strong>
      <small>{t.modified} · {new Date(current.modified * 1000).toLocaleString(language)}</small>
      {current.category === "Images"
        ? <PhotoPreview serial={serial} file={current} language={language} fallback={null} navigate={step => {
          const next = files[files.indexOf(current) + step];
          if (next) setInspect(next.id);
        }} />
        : current.path.toLowerCase().endsWith(".pdf") || ["Audio", "Videos"].includes(current.category)
          ? <MediaPreview key={current.id} serial={serial} file={current} language={language}
            kind={current.path.toLowerCase().endsWith(".pdf") ? "pdf" : "media"} />
          : null}
    </div>}
    {failed && <p role="alert">{t.failed}</p>}
    {selection && selection.count > 0 && <>
      <TransferActions archiveOnly={archiveOnly} phoneName={phoneName} selection={selection} language={language} editing={loading || busy}
        reviewScope={scope} onRecheck={() => edit({ action: "for-removal" })}
        onRescan={onRescan} onDeletionResult={onRemoval}
        onResult={result => { if (result.mode === "move") onRemoval(result); }}
        onApplying={active => {
          if (active) setInspect(undefined);
          onApplying(active);
        }} />
    </>}
  </>;
}
