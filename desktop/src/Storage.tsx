import { useEffect, useEffectEvent, useState } from "react";
import { Clock, RefreshCw } from "lucide-react";
import { labels, type Language } from "./i18n";
import { StorageCached } from "./StorageCached";
import { StorageCapacity } from "./StorageCapacity";
import { StorageMeasured } from "./StorageMeasured";
import { LargestFiles, StorageRankings } from "./StorageRankings";
import { readSavedStorage, readStorage, type StorageReport } from "./storageReport";
import "./storage.css";

const text = {
  en: {
    refresh: "Refresh", measuring: "Measuring storage…",
    failed: "Could not measure storage. Check your phone connection and retry.",
    offline: "Phone disconnected · Saved storage report", loading: "Opening saved report…",
    noReport: "Connect this phone and open Storage to save its first measurement.",
    savedError: "Could not open the saved report. Check local storage.",
    measured: "Measured",
  },
  it: {
    refresh: "Aggiorna", measuring: "Misurazione dello spazio…",
    failed: "Impossibile misurare lo spazio. Controlla la connessione del telefono e riprova.",
    offline: "Telefono disconnesso · Report dello spazio salvato", loading: "Apertura del report salvato…",
    noReport: "Collega questo telefono e apri Spazio per salvare la prima misurazione.",
    savedError: "Impossibile aprire il report salvato. Controlla la memoria locale.",
    measured: "Misurato",
  },
};

function ReportCards({ report, language }: { report: StorageReport; language: Language }) {
  const hasRankings = report.files.categories.length > 0 || report.files.folders.length > 0;
  return <>
    <div className="storage-summary">
      <StorageCapacity report={report} language={language} />
      <StorageMeasured report={report} language={language} />
    </div>
    <div className={hasRankings ? "storage-detail" : undefined}>
      {hasRankings && <div className="storage-tables">
        <StorageRankings report={report} language={language} />
      </div>}
      <StorageCached report={report} language={language} />
    </div>
    <LargestFiles report={report} language={language} />
  </>;
}

interface Props {
  serial: string;
  language: Language;
  connected?: boolean;
  onReport?: (report?: StorageReport) => void;
}

export function Storage(props: Props) {
  return <StorageView key={JSON.stringify([props.serial, props.connected ?? true])} {...props} />;
}

function StorageView({ serial, language, onReport, connected = true }: Props) {
  const t = text[language];
  const [refresh, setRefresh] = useState(0);
  const [report, setReport] = useState<StorageReport | null>();
  const [failed, setFailed] = useState(false);
  const publish = useEffectEvent((result?: StorageReport) => onReport?.(result));

  useEffect(() => {
    let current = true;
    const read = connected ? readStorage : readSavedStorage;
    read(serial).then(result => {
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
  }, [serial, refresh, connected]);

  const measurement = report?.serial === serial ? report : undefined;
  const loading = report === undefined && !failed;

  return <div className="storage">
    <header className="storage-header">
      <h2>{labels[language].internal}</h2>
      <div className="storage-actions">
        {measurement && <time dateTime={measurement.measured_at}>
          <Clock size={16} aria-hidden="true" />
          {t.measured} {measurement.measured_at.replace("T", " ").replace(/(\.\d+)?(Z|\+00:00)$/, " UTC")}
        </time>}
        {connected && <button onClick={() => {
          setReport(undefined);
          onReport?.();
          setFailed(false);
          setRefresh(count => count + 1);
        }} disabled={loading}><RefreshCw size={17} aria-hidden="true" />{t.refresh}</button>}
      </div>
    </header>
    {!connected && <p>{t.offline}</p>}
    {loading && <p role="status">{connected ? t.measuring : t.loading}</p>}
    {failed && <p role="alert">{connected ? t.failed : t.savedError}</p>}
    {report === null && <p>{t.noReport}</p>}
    {measurement && <ReportCards report={measurement} language={language} />}
  </div>;
}
