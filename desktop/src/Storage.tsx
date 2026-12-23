import type { MaintenanceProposal } from "./Maintenance";
import type { AnalysisState } from "./Analysis";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { Brush, Clock, RefreshCw } from "lucide-react";
import { labels, type Language } from "./i18n";
import { StorageCached } from "./StorageCached";
import { StorageCapacity } from "./StorageCapacity";
import { StorageMeasured } from "./StorageMeasured";
import { LargestFiles, StorageRankings } from "./StorageRankings";
import { defaultStorageScope, readSavedStorage, readStorage, type StorageReport } from "./storageReport";
import { useOptimization } from "./Optimization";
import { Cleanup } from "./Cleanup";
import { useCleanup } from "./cleanupReport";
import "./storage.css";

const text = {
  en: {
    cleanup: "Cleanup", refresh: "Refresh", measuring: "Measuring storage…",
    failed: "Could not measure storage. Check your phone connection and retry.",
    offline: "Phone disconnected · Saved storage report", loading: "Opening saved report…",
    noReport: "Connect this phone and open Storage to save its first measurement.",
    savedError: "Could not open the saved report. Check local storage.",
    measured: "Measured",
    folder: "Files to measure", custom: "Other folder…", root: "Folder path",
    device: "Entire device", pending: "Choose Refresh to apply your changes. The results below are from the previous scan.",
    folders: ["All shared files", "Camera", "Pictures", "Downloads", "Documents", "Videos", "Music", "App media"],
    top: "Largest files to show",
    invalidRoot: "Choose /sdcard/ or /storage/ or a folder inside them. Avoid .. and control characters.",
    invalidTop: "Enter a whole number of zero or more.",
  },
  it: {
    cleanup: "Pulizia", refresh: "Aggiorna", measuring: "Misurazione dello spazio…",
    failed: "Impossibile misurare lo spazio. Controlla la connessione del telefono e riprova.",
    offline: "Telefono disconnesso · Report dello spazio salvato", loading: "Apertura del report salvato…",
    noReport: "Collega questo telefono e apri Spazio per salvare la prima misurazione.",
    savedError: "Impossibile aprire il report salvato. Controlla la memoria locale.",
    measured: "Misurato",
    folder: "File da misurare", custom: "Altra cartella…", root: "Percorso cartella",
    device: "Intero dispositivo", pending: "Premi Aggiorna per applicare le modifiche. I risultati sotto si riferiscono alla scansione precedente.",
    folders: ["Tutti i file condivisi", "Fotocamera", "Immagini", "Download", "Documenti", "Video", "Musica", "Contenuti multimediali delle app"],
    top: "File più grandi da mostrare",
    invalidRoot: "Usa /sdcard/, /storage/ o una loro sottocartella. Evita .. e i caratteri di controllo.",
    invalidTop: "Inserisci un numero intero maggiore o uguale a zero.",
  },
};

const folders = ["", "DCIM/Camera/", "Pictures/", "Download/", "Documents/", "Movies/", "Music/", "Android/media/"];

function ReportCards({ report, language }: { report: StorageReport; language: Language }) {
  const hasRankings = report.files.categories.length > 0 || report.files.folders.length > 0;
  const capacity = <StorageCapacity report={report} language={language} />;
  const cached = <StorageCached report={report} language={language} />;
  const measured = <StorageMeasured report={report} language={language} />;
  const rankings = hasRankings && <div className="storage-tables">
    <StorageRankings report={report} language={language} />
  </div>;
  const largest = <LargestFiles report={report} language={language} />;
  if (report.root !== defaultStorageScope.root) return <>
    {measured}
    {rankings}
    {largest}
    <details className="storage-device">
      <summary>{text[language].device}</summary>
      <div className="storage-summary">{capacity}{cached}</div>
    </details>
  </>;
  return <>
    <div className="storage-summary">{capacity}{measured}</div>
    <div className={hasRankings ? "storage-detail" : undefined}>{rankings}{cached}</div>
    {largest}
  </>;
}

interface Props {
  serial: string;
  language: Language;
  connected?: boolean;
  analysis?: AnalysisState;
  openCleanup?: boolean;
  cleanupRequest?: Extract<MaintenanceProposal, { action: "cleanup" }>;
  phoneName?: string;
  onCleanupChanged?: () => void;
  onReport?: (report?: StorageReport) => void;
}

export function Storage(props: Props) {
  return <StorageView key={JSON.stringify([props.serial, props.connected ?? true])} {...props} />;
}

function StorageView({ serial, language, phoneName, onReport, onCleanupChanged, connected = true, analysis, openCleanup, cleanupRequest }: Props) {
  const t = text[language];
  const cleanup = useCleanup(serial, analysis?.reports.cleanup ?? undefined, analysis?.invalidate);
  const trim = useOptimization()?.results["trim-caches"];
  const [showCleanup, setShowCleanup] = useState(!!openCleanup || !!cleanupRequest);
  const opened = useRef<typeof cleanupRequest>(undefined);
  useEffect(() => {
    if (!cleanupRequest || opened.current === cleanupRequest) return;
    opened.current = cleanupRequest;
    setShowCleanup(true);
    if (!cleanup.plan) void cleanup.measure();
  }, [cleanupRequest, cleanup]);
  const [scope, setScope] = useState(defaultStorageScope);
  const [custom, setCustom] = useState(false);
  const [root, setRoot] = useState(scope.root);
  const [top, setTop] = useState(String(scope.top));
  const validRoot = /^\/(sdcard|storage)(\/|$)/.test(root)
    && !root.split("/").includes("..") && !/\p{Cc}/u.test(root);
  const validTop = /^\d+$/.test(top) && Number.isSafeInteger(Number(top));
  const [report, setReport] = useState<StorageReport | null>();
  const [failed, setFailed] = useState(false);
  const publish = useEffectEvent((result?: StorageReport) => onReport?.(result));

  const reuse = !!analysis && analysis.phase !== "idle" && scope === defaultStorageScope;
  const snapshot = reuse ? analysis.reports.storage : undefined;
  const waiting = reuse && analysis.running && snapshot === undefined;
  // Opening one cleanup group does not require the storage rankings.
  const deferStorage = showCleanup && !reuse && report === undefined;
  useEffect(() => {
    if (deferStorage) return;
    let current = true;
    setReport(undefined);
    setFailed(false);
    if (reuse) {
      if (snapshot) {
        setReport(snapshot);
        publish(snapshot);
      } else if (!waiting) {
        setFailed(true);
      }
      return;
    }
    const read = connected ? readStorage(serial, scope) : readSavedStorage(serial);
    read.then(result => {
      if (!current) return;
      if (result !== null && result.serial !== serial) {
        setFailed(true);
        return;
      }
      setReport(result);
      publish(result ?? undefined);
    }, () => {
      if (current) setFailed(true);
    });
    return () => { current = false; };
  }, [serial, scope, connected, trim, reuse, waiting, snapshot, deferStorage]);

  const measurement = report?.serial === serial ? report : undefined;
  const loading = report === undefined && !failed;
  const busy = analysis?.running || loading || cleanup.status === "loading";
  const canRefresh = !busy && validRoot && validTop;
  const pending = root !== scope.root || Number(top) !== scope.top;

  function scan(path: string) {
    cleanup.invalidate();
    setReport(undefined);
    onReport?.();
    setFailed(false);
    setScope({ root: path, top: Number(top) });
  }

  function cleanupChanged() {
    setReport(undefined);
    setFailed(false);
    onReport?.();
    onCleanupChanged?.();
  }

  if (showCleanup) return <Cleanup onChanged={cleanupChanged} request={cleanupRequest} phoneName={phoneName} state={cleanup} language={language} back={() => setShowCleanup(false)} />;

  return <div className="storage">
    <form className="storage-controls" onSubmit={event => {
      event.preventDefault();
      if (!connected || !canRefresh) return;
      scan(root);
    }}>
      <header className="storage-header">
        <h2>{labels[language].internal}</h2>
        <div className="storage-actions">
          {measurement && <time dateTime={measurement.measured_at}>
            <Clock size={16} aria-hidden="true" />
            {t.measured} {new Date(measurement.measured_at).toLocaleString(language)}
          </time>}
          {connected && <button type="submit" disabled={!canRefresh}>
            <RefreshCw size={17} aria-hidden="true" />{t.refresh}
          </button>}
          {connected && <button type="button" disabled={loading || (analysis?.running && !cleanup.plan)} onClick={() => {
            setShowCleanup(true);
            if (!cleanup.plan) void cleanup.measure();
          }}><Brush size={17} aria-hidden="true" />{t.cleanup}</button>}
        </div>
      </header>
      {connected ? <div className="storage-scope">
        <label>{t.folder}
          <select value={custom ? "custom" : root} disabled={busy} onChange={event => {
            const path = event.target.value;
            setCustom(path === "custom");
            if (path === "custom") return;
            setRoot(path);
            if (validTop) scan(path);
          }}>
            {folders.map((folder, i) => <option key={folder} value={"/sdcard/" + folder}>{t.folders[i]}</option>)}
            <option value="custom">{t.custom}</option>
          </select>
        </label>
        {custom && <label className="storage-custom">{t.root}
          <input value={root} disabled={busy} spellCheck={false} aria-invalid={!validRoot}
            onChange={event => setRoot(event.target.value)} />
        </label>}
        <label>{t.top}
          <input type="number" min={0} step={1} value={top} disabled={busy} aria-invalid={!validTop}
            onChange={event => setTop(event.target.value)} />
        </label>
        {pending && canRefresh && measurement && <small>{t.pending}</small>}
        {!validRoot && <p role="alert">{t.invalidRoot}</p>}
        {!validTop && <p role="alert">{t.invalidTop}</p>}
      </div> : <p>{t.offline}</p>}
    </form>
    {loading && <p role="status">{connected ? t.measuring : t.loading}</p>}
    {failed && <p role="alert">{connected ? t.failed : t.savedError}</p>}
    {report === null && <p>{t.noReport}</p>}
    {measurement && <ReportCards report={measurement} language={language} />}
  </div>;
}
