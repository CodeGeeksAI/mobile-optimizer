import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { fileLabels } from "./fileLabels";
import { size, type Language } from "./i18n";
import type { FileSelection } from "./useSelection";

interface Props {
  language: Language;
  selection?: FileSelection;
}

const pageSize = 25;

export function SelectionSummary({ language, selection }: Props) {
  const t = fileLabels[language];
  const [offset, setOffset] = useState(0);
  const count = selection?.count ?? 0;
  const scope = selection?.scope;
  const number = count.toLocaleString(language);
  const start = Math.min(offset, Math.floor(Math.max(0, count - 1) / pageSize) * pageSize);
  const page = selection?.files.slice(start, start + pageSize);
  return <section className="file-selection-summary" aria-label={t.selection}>
    <h3>{t.selection}</h3>
    <div role="status">
      <strong>{size(selection?.bytes ?? 0, language)}</strong>
      <small>{number} {count === 1 ? t.oneFile : t.files} {count === 1 ? t.oneSelected : t.selected}</small>
      {scope && scope.status !== "complete" && <small>{t.scope} ({scope.count.toLocaleString(language)})</small>}
      {!!selection?.set_aside?.length && <small>{language === "it"
        ? `Immagini incerte escluse (${selection.set_aside.length}). Verificale e selezionale singolarmente per includerle.`
        : `Uncertain images set aside (${selection.set_aside.length}). Review and mark each one to include it.`}</small>}
    </div>
    {page && page.length > 0 && <details>
      <summary>{t.summary}</summary>
      <ul>
        {page.map(file => <li key={file.id}>{file.path}<small>{size(file.size, language)}</small></li>)}
      </ul>
      {count > pageSize && <div className="file-pager">
        <button aria-label={t.previous} disabled={!start} onClick={() => setOffset(start - pageSize)}><ChevronLeft /></button>
        <small>{start + 1}–{start + page.length} / {number}</small>
        <button aria-label={t.next} disabled={start + pageSize >= count} onClick={() => setOffset(start + pageSize)}><ChevronRight /></button>
      </div>}
    </details>}
  </section>;
}
