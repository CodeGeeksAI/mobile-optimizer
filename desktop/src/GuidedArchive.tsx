import { invoke } from "@tauri-apps/api/core";
import { ArrowLeft, CalendarDays } from "lucide-react";
import { useMemo, useState } from "react";
import { gapDescription } from "./fileTotals";
import { fileCount, size, type Language } from "./i18n";
import { SelectionSummary } from "./SelectionSummary";
import { TransferActions } from "./Transfer";
import type { Transfer } from "./transferBridge";
import type { Scan } from "./useFileScan";
import { useSelection, type FileSelection } from "./useSelection";
import "./guidedArchive.css";

export const archiveLabels = {
  en: {
    title: "Archive by year", back: "Back to Files", sources: "Source folders, one per line",
    scope: "Includes subfolders. Chat media is included only within these folders. This archive is separate from your marks in Files.",
    type: "Media", image: "Images", video: "Videos", all: "Images and videos",
    before: "Before year (exclusive)", minimum: "Minimum size (MB)", calculate: "Show yearly totals",
    dating: "Uses the date in the filename, then the modification date if needed.",
    waiting: "Checking media…", failed: "Check the shared folders and filters, then try again.",
    empty: "No matches in the scanned folders.", incomplete: "Some folders could not be checked. Totals cover accessible files only.",
    choose: "Review the totals before choosing Copy or Move.",
    uncertain: "To move these images of uncertain origin, review and mark each one. Copying keeps all originals.",
    paused: "Choose Done to return to interrupted transfers in Files.",
  },
  it: {
    title: "Archivia per anno", back: "Torna ai file", sources: "Cartelle di origine, una per riga",
    scope: "Include le sottocartelle e solo i media delle chat presenti in queste cartelle. L’archivio è separato dalla selezione in File.",
    type: "Contenuti", image: "Immagini", video: "Video", all: "Immagini e video",
    before: "Prima dell’anno (escluso)", minimum: "Dimensione minima (MB)", calculate: "Mostra totali per anno",
    dating: "Usa la data nel nome del file o, se manca, quella di modifica.",
    waiting: "Verifica dei contenuti…", failed: "Controlla le cartelle condivise e i filtri, poi riprova.",
    empty: "Nessuna corrispondenza nelle cartelle esaminate.", incomplete: "Alcune cartelle non sono state verificate. I totali includono solo i file accessibili.",
    choose: "Verifica i totali prima di scegliere Copia o Sposta.",
    uncertain: "Per spostare queste immagini di origine incerta, controllale e selezionale una alla volta. La copia conserva tutti gli originali.",
    paused: "Scegli Fine per tornare ai trasferimenti interrotti in File.",
  },
};

type Year = { year: string; count: number; bytes: number };
interface Props {
  serial: string; language: Language; scan: Scan; phoneName?: string; active: boolean;
  applying: boolean; setApplying: (running: boolean) => void;
  onRescan: () => void; onPause: () => void; close: (report?: Transfer) => void;
}

export function GuidedArchive({ applying, setApplying, serial, language, scan, phoneName, active, onRescan, onPause, close }: Props) {
  const t = archiveLabels[language];
  const [roots, setRoots] = useState("/sdcard/DCIM/\n/sdcard/Pictures/\n/sdcard/Movies/");
  const [kind, setKind] = useState("all");
  const [before, setBefore] = useState("");
  const [minimum, setMinimum] = useState("0");
  const [years, setYears] = useState<Year[]>();
  const [checking, setChecking] = useState(false);
  const [failed, setFailed] = useState(false);
  const [outcome, setOutcome] = useState<Transfer>();
  const marks = useSelection(serial);
  const current = marks.selection;
  const disabled = applying || checking || marks.busy || !!outcome;
  const reviewScope = useMemo(() => ({
    active, partial: scan.status !== "complete", uncertain: 0, excluded: 0,
  }), [active, scan.status]);

  function invalidate() {
    setYears(undefined);
    marks.restore();
    setFailed(false);
  }

  async function summarize() {
    if (disabled) return;
    invalidate();
    setChecking(true);
    try {
      const request = { serial, status: scan.status, files: scan.files, kind,
        roots: roots.split("\n").map(root => root.trim()).filter(Boolean),
        before_year: before ? Number(before) : null, min_size_mb: Number(minimum) };
      const result = await invoke<{ selection: FileSelection; years: Year[] }>("archive_by_year", { request });
      if (result.selection.serial !== serial || result.selection.scope?.status !== scan.status) throw new Error("invalid_report");
      marks.restore(result.selection);
      setYears(result.years);
    } catch {
      setFailed(true);
    } finally {
      setChecking(false);
    }
  }

  const maximum = years?.reduce((max, row) => Math.max(max, row.bytes), 1);
  const uncertain = new Set(current?.needs_review);
  return <div className="file-browser">
    <section className="file-results surface-card guided-archive">
      <div className="file-heading">
        <h2>{t.title}</h2>
        <button disabled={disabled} onClick={() => close()}><ArrowLeft />{t.back}</button>
      </div>
      <form onSubmit={event => { event.preventDefault(); void summarize(); }} onChange={invalidate}>
        <fieldset disabled={disabled}>
          <label>{t.sources}
            <textarea required rows={3} value={roots} spellCheck={false} onChange={event => setRoots(event.target.value)} />
          </label>
          <small>{t.scope}</small>
          <div className="archive-filters">
            <label>{t.type}
              <select value={kind} onChange={event => setKind(event.target.value)}>
                {(["all", "image", "video"] as const).map(type => <option key={type} value={type}>{t[type]}</option>)}
              </select>
            </label>
            <label>{t.before}
              <input type="number" min={1000} max={9999} value={before} onChange={event => setBefore(event.target.value)} />
            </label>
            <label>{t.minimum}
              <input type="number" min={0} required value={minimum} onChange={event => setMinimum(event.target.value)} />
            </label>
          </div>
          <small>{t.dating}</small>
          <button className="primary" type="submit"><CalendarDays />{t.calculate}</button>
        </fieldset>
      </form>
      {checking && <small role="status">{t.waiting}</small>}
      {(failed || marks.failed) && <small role="alert">{t.failed}</small>}
      {reviewScope.partial && <div className="scan-coverage">{t.incomplete}<br />{gapDescription(scan, language)}</div>}
      {years?.length === 0 && <small role="status">{t.empty}</small>}
      {!!years?.length && <div className="archive-years">
        {years.map(row => <div className="archive-year" key={row.year}>
          <strong>{row.year}</strong><meter aria-hidden="true" min={0} max={maximum} value={row.bytes} />
          <span>{fileCount(row.count, language)}</span><strong>{size(row.bytes, language)}</strong>
        </div>)}
      </div>}
      {!!uncertain.size && <>
        <p>{t.uncertain}</p>
        {current?.files.filter(file => uncertain.has(file.id)).map(file =>
          <label key={file.id}><input type="checkbox" disabled={disabled}
            onChange={() => marks.edit({ action: "mark", id: file.id, files: [file] })} /> {file.path}</label>)}
      </>}
    </section>
    <aside className="file-details">
      <div className="surface-card">
        {current?.count ? <>
          <SelectionSummary selection={current} language={language} />
          <TransferActions archiveOnly language={language} phoneName={phoneName} selection={current} reviewScope={reviewScope}
            editing={marks.busy || applying || !active} onApplying={setApplying} onPause={onPause}
            onRescan={onRescan} onResult={setOutcome} onDismissResult={close} />
          {outcome?.status === "paused" && <small>{t.paused}</small>}
        </> : <small>{t.choose}</small>}
      </div>
    </aside>
  </div>;
}
