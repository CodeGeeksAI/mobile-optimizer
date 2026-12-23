import { useEffect, useRef } from "react";
import { DeletionSummary, deletionLabels, type Deletion } from "./DeleteActions";
import { TransferSummary, transferLabels } from "./Transfer";
import type { Transfer } from "./transferBridge";
import type { Language } from "./i18n";

export type RemovalResult = Deletion | Transfer | null;

const text = {
  en: { deleted: "Permanently deleted", trashed: "Moved to local trash", moved: "Moved from phone", details: "Details" },
  it: { deleted: "Eliminati definitivamente", trashed: "Spostati nel cestino locale", moved: "Spostati dal telefono", details: "Dettagli" },
};

export function RemovalOutcome({ result, language, close }: {
  result: RemovalResult; language: Language; close: () => void;
}) {
  const panel = useRef<HTMLElement>(null);
  useEffect(() => { panel.current?.scrollIntoView?.({ block: "nearest" }); }, [result]);
  const t = text[language];
  const d = deletionLabels[language];
  return <section className="surface-card transfer-actions removal-outcome" ref={panel}>
    {!result ? <p role="alert">{d.uncertainResult}</p> : "removed" in result ? <>
      <h3 role="status">{result.mode === "trash" ? t.trashed : t.deleted} · {result.removed} / {result.count}</h3>
      {result.status === "partial" && <small role="alert">{d.incomplete} · {result.outstanding}</small>}
      <details><summary>{t.details}</summary><DeletionSummary report={result} language={language} /></details>
    </> : <>
      <h3 role="status">{result.status === "paused" ? transferLabels[language].paused : t.moved} · {
        result.items.filter(item => item.removal === "removed").length} / {result.count}</h3>
      {result.status === "partial" && <small role="alert">{transferLabels[language].incomplete}</small>}
      <details><summary>{t.details}</summary><TransferSummary report={result} language={language} running={false} /></details>
    </>}
    <button onClick={close}>{d.close}</button>
  </section>;
}
