import { useState, type ReactNode } from "react";
import { ShieldCheck, Trash2 } from "lucide-react";
import { eligible } from "./CleanupFiles";
import { readCleanupGroup, type CleanupGroup, type CleanupItem, type CleanupPlan } from "./cleanupReport";
import { DeleteActions, DeletionProgress, deletionLabels, type DeletionMode } from "./DeleteActions";
import { fileCount, size, type Language } from "./i18n";
import type { RemovalResult } from "./RemovalOutcome";
import type { FileSelection, useSelection } from "./useSelection";

const text = {
  en: {
    all: "All temporary files", selected: "Selected only", choose: "Choose individual files",
    partial: "Partial scan. Only the files found are included.",
    failed: "Could not verify the full list. Scan again or select individual files.",
  },
  it: {
    all: "Tutti i file temporanei", selected: "Solo i selezionati", choose: "Scegli singoli file",
    partial: "Scansione parziale. Sono inclusi solo i file trovati.",
    failed: "Impossibile verificare l’intero elenco. Ripeti la scansione o scegli singoli file.",
  },
};

type Props = {
  plan: CleanupPlan; group: CleanupGroup; language: Language; phoneName?: string;
  items: CleanupItem[]; marks: ReturnType<typeof useSelection>; loading: boolean; failed: boolean;
  applying: boolean; onApplying: (active: boolean) => void; onRemoval: (result: RemovalResult) => void;
  onRescan: () => void; children: ReactNode;
};

// Keep the whole-group shortcut separate from individual marks. It must never
// broaden a selection or quietly turn an excluded file back into a candidate.
export function TemporaryFiles({ plan, group, language, phoneName, items, marks, loading, failed,
  applying, onApplying, onRemoval, onRescan, children }: Props) {
  const t = text[language];
  const d = deletionLabels[language];
  const [preparing, setPreparing] = useState<DeletionMode>();
  const [review, setReview] = useState<{ selection: FileSelection; mode: DeletionMode }>();
  const [error, setError] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const selected = marks.selection;
  const manual = !!selected && (selected.count > 0 || selected.excluded.length > 0);
  const count = (manual ? selected.count : group.count) ?? 0;
  const bytes = manual ? selected.bytes : group.bytes;
  const partial = group.coverage !== "complete";
  const disabled = applying || loading || failed || marks.busy || !count;

  async function start(mode: DeletionMode) {
    if (disabled || preparing) return;
    setError(false);
    setPreparing(mode);
    try {
      let selection = selected;
      if (!manual) {
        let files = items;
        if (items.length !== count) {
          const result = await readCleanupGroup(plan, group.id, count);
          if (result.serial !== plan.serial || result.group.id !== group.id) throw new Error();
          files = result.items;
        }
        if (files.length !== count || !files.every(eligible)) throw new Error();
        selection = await marks.prepare({ action: "select-matching", files,
          scan_status: partial ? "partial" : "complete" }, null);
      }
      if (!selection || selection.count !== count || selection.bytes !== bytes || selection.needs_review?.length ||
        !selection.files.every(file => /\.(tmp|temp)$/i.test(file.path))) throw new Error();
      setReview({ selection, mode });
    } catch { setError(true); }
    finally { setPreparing(undefined); }
  }

  if (preparing) return <DeletionProgress language={language} mode={preparing} reviewing
    progress={{ phase: "source", done: 0, count }} />;
  if (review) return <section className="transfer-actions temporary-review">
    <strong>{fileCount(count, language)} · {size(review.selection.bytes, language)}</strong>
    <DeleteActions language={language} phoneName={phoneName} snapshot={review} temporaryMode={review.mode}
      editing={applying} onApplying={onApplying} onResult={onRemoval} rescan={onRescan} close={() => setReview(undefined)}>
      {partial && <small>{t.partial}</small>}
    </DeleteActions>
  </section>;

  return <div className="temporary-files">
    <div className="temporary-actions">
      <strong>{manual ? t.selected : t.all} · {fileCount(count, language)}{bytes != null && <> · {size(bytes, language)}</>}</strong>
      <button disabled={disabled} onClick={() => start("trash")}><ShieldCheck size={16} />{d.trash}…</button>
      <button disabled={disabled} onClick={() => start("permanent")}><Trash2 size={16} />{d.confirmPermanent}…</button>
    </div>
    {(error || failed) && <small role="alert">{t.failed}</small>}
    <details open={expanded} onToggle={event => setExpanded(event.currentTarget.open)}>
      <summary>{t.choose}</summary>
      {children}
    </details>
  </div>;
}
