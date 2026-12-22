import { useMemo, useState } from "react";
import type { CleanupGroup, CleanupItem, CleanupPlan } from "./cleanupReport";
import { fileCount, size, type Language } from "./i18n";
import { MediaPreview } from "./MediaPreview";
import { PhotoPreview } from "./PhotoPreview";
import { StorageSize } from "./storageDisplay";
import { TransferActions } from "./Transfer";
import type { PhoneFile } from "./useFileScan";
import type { useSelection } from "./useSelection";

const text = {
  en: {
    preview: "Inspect", close: "Close", modified: "Modified", select: "Select visible files",
    inspectOnly: "Inspection only. Some paths cannot be verified for file operations.",
    failed: "Unable to update the selection. Check the phone and scan again.",
    refresh: "Scan again to update this list. Check Activity for changes and Files for interrupted transfers.",
  },
  it: {
    preview: "Esamina", close: "Chiudi", modified: "Ultima modifica", select: "Seleziona i file visibili",
    inspectOnly: "Sola consultazione. Alcuni percorsi non sono verificabili per le operazioni sui file.",
    failed: "Impossibile aggiornare la selezione. Controlla il telefono e ripeti la scansione.",
    refresh: "Ripeti la scansione per aggiornare l’elenco. Controlla le modifiche in Attività e i trasferimenti interrotti in File.",
  },
};

function eligible(item: CleanupItem): item is PhoneFile {
  return !!item.id && !!item.category && item.modified != null;
}

type Props = {
  marks: ReturnType<typeof useSelection>;
  phoneName?: string;
  plan: CleanupPlan;
  group: CleanupGroup;
  items: CleanupItem[];
  language: Language;
  applying: boolean;
  onApplying: (active: boolean) => void;
};

export function CleanupFiles({ marks, phoneName, plan, group, items, language, applying, onApplying }: Props) {
  const { serial } = plan;
  const t = text[language];
  const { selection, selectedIds, busy, failed, toggle, edit } = marks;
  const [inspect, setInspect] = useState<string>();
  const [attempted, setAttempted] = useState(false);
  const files = items.filter(eligible);
  const current = files.find(file => file.id === inspect);
  const scope = useMemo(() => ({
    partial: group.coverage !== "complete",
    uncertain: selection?.needs_review?.length ?? 0,
    excluded: selection?.excluded.length ?? 0,
    requireMediaApproval: group.contains_media,
  }), [selection, group]);
  const disabled = busy || applying;

  return <>
    {files.length !== items.length && <p>{t.inspectOnly}</p>}
    {group.handling === "review" && files.length > 1 &&
      <button disabled={disabled} onClick={() => edit({
        action: "add-matching", files, scan_status: scope.partial ? "partial" : "complete",
      })}>{t.select}</button>}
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
    {attempted && !applying && <p>{t.refresh}</p>}
    {selection && selection.count > 0 && <>
      <strong>{fileCount(selection.count, language)} · {size(selection.bytes, language)}</strong>
      <TransferActions phoneName={phoneName} selection={selection} language={language} editing={busy}
        reviewScope={scope} onRecheck={() => edit({ action: "for-removal" })}
        onApplying={active => {
          if (active) {
            setInspect(undefined);
            setAttempted(true);
          }
          onApplying(active);
        }} />
    </>}
  </>;
}
