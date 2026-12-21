import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { labels, size, type Language } from "./i18n";
import { readSavedStorage, readStorage, type StorageReport } from "./storageReport";
import "./storage.css";

const text = {
  en: {
    refresh: "Refresh", measuring: "Measuring storage…",
    failed: "Could not measure storage. Check your phone connection and retry.",
    offline: "Phone disconnected · Saved storage report", loading: "Opening saved report…",
    noReport: "Connect this phone and open Storage to save its first measurement.",
    savedError: "Could not open the saved report. Check local storage.",
    measured: "Measured", free: "Free", android: "Cached Android categories",
    cached: "Android updates these estimates about once a day. The exact age and any omitted categories are unavailable.",
    noCategories: "Android did not provide readable cached category estimates.",
    files: "Measured files", fileTypes: "Files by type", heavy: "Heaviest folders",
    largest: "Largest files", empty: "No files found.", count: "Files",
    partial: "Partial scan. The totals cover the files Android could list.",
    unavailable: "Android could not list files in this folder.",
    type: "Type", folder: "Folder", file: "File", modified: "Modified (UTC)", bytes: "Size",
  },
  it: {
    refresh: "Aggiorna", measuring: "Misurazione dello spazio…",
    failed: "Impossibile misurare lo spazio. Controlla la connessione del telefono e riprova.",
    offline: "Telefono disconnesso · Report dello spazio salvato", loading: "Apertura del report salvato…",
    noReport: "Collega questo telefono e apri Spazio per salvare la prima misurazione.",
    savedError: "Impossibile aprire il report salvato. Controlla la memoria locale.",
    measured: "Misurato", free: "Liberi", android: "Categorie memorizzate da Android",
    cached: "Android aggiorna queste stime circa una volta al giorno. L’ora esatta del calcolo e le eventuali categorie omesse non sono disponibili.",
    noCategories: "Android non ha fornito stime leggibili per le categorie.",
    files: "File misurati", fileTypes: "File per tipo", heavy: "Cartelle più pesanti",
    largest: "File più grandi", empty: "Nessun file trovato.", count: "File",
    partial: "Scansione parziale. I totali riguardano i file che Android ha potuto elencare.",
    unavailable: "Android non ha potuto elencare i file in questa cartella.",
    type: "Tipo", folder: "Cartella", file: "File", modified: "Modifica (UTC)", bytes: "Dimensione",
  },
};

const categories: Record<string, string> = {
  App: "App", "App Data": "Dati delle app", "App Cache": "Cache delle app",
  Photos: "Foto", Videos: "Video", Audio: "Audio", Downloads: "Download",
  System: "Sistema", Other: "Altro", Images: "Immagini", Documents: "Documenti",
  Archives: "Archivi", "App installers": "Pacchetti di installazione",
};

function Ranking({ title, headers, rows }: {
  title: string; headers: string[]; rows: { key: string; cells: (string | number)[] }[];
}) {
  if (!rows.length) return null;
  return <section className="storage-card">
    <h3>{title}</h3>
    <table aria-label={title}>
      <thead><tr>{headers.map(header => <th scope="col" key={header}>{header}</th>)}</tr></thead>
      <tbody>{rows.map(({ key, cells }) => <tr key={key}>
        {cells.map((cell, index) => <td key={headers[index]}>{cell}</td>)}
      </tr>)}</tbody>
    </table>
  </section>;
}

export function Storage({ serial, language, onReport, connected = true }: {
  serial: string; language: Language; connected?: boolean; onReport?: (report?: StorageReport) => void;
}) {
  const t = text[language];
  const common = labels[language];
  const [refresh, setRefresh] = useState(0);
  const [report, setReport] = useState<StorageReport | null>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    const read = connected ? readStorage : readSavedStorage;
    read(serial).then(result => {
      if (!current) return;
      if (result === null || result.serial === serial) { setReport(result); onReport?.(result ?? undefined); }
      else setFailed(true);
    }, () => {
      if (current) setFailed(true);
    });
    return () => { current = false; };
  }, [serial, refresh, onReport, connected]);

  const measurement = report?.serial === serial ? report : undefined;
  const loading = report === undefined && !failed;
  const format = (bytes: number) => size(bytes, language);
  const name = (category: string) => language === "it" ? categories[category] ?? category : category;

  return <div className="storage">
    <div className="storage-header">
      <h2>{common.internal}</h2>
      {connected && <button onClick={() => {
        setReport(undefined);
        onReport?.();
        setFailed(false);
        setRefresh(count => count + 1);
      }} disabled={loading}><RefreshCw size={17} />{t.refresh}</button>}
    </div>
    {!connected && <p>{t.offline}</p>}
    {loading && <p role="status">{connected ? t.measuring : t.loading}</p>}
    {failed && <p role="alert">{connected ? t.failed : t.savedError}</p>}
    {report === null && <p>{t.noReport}</p>}
    {measurement && <>
      <section className="storage-card">
        <time dateTime={measurement.measured_at}>{t.measured} {measurement.measured_at.replace("T", " ").replace(/(\.\d+)?\+00:00$/, " UTC")}</time>
        <dl className="storage-capacity">
          <div><dt>{t.free}</dt><dd>{format(measurement.free_bytes)}</dd></div>
          <div><dt>{common.used}</dt><dd>{format(measurement.used_bytes)}</dd></div>
          <div><dt>{common.total}</dt><dd>{format(measurement.total_bytes)}</dd></div>
        </dl>
        <progress aria-label={common.used} value={measurement.used_bytes} max={measurement.total_bytes} />
      </section>
      <div className="storage-columns">
        <div>
          <section className="storage-card">
            <h3>{t.files}</h3>
            <p><code>{measurement.root}</code></p>
            {measurement.files.count !== null && measurement.files.bytes !== null && <dl className="storage-capacity">
              <div><dt>{t.count}</dt><dd>{measurement.files.count}</dd></div>
              <div><dt>{t.bytes}</dt><dd>{format(measurement.files.bytes)}</dd></div>
            </dl>}
            {measurement.files.status === "partial" && <p>{t.partial}</p>}
            {measurement.files.status === "unavailable" && <p>{t.unavailable}</p>}
            {measurement.files.status === "complete" && measurement.files.count === 0 && <p>{t.empty}</p>}
          </section>
          <Ranking title={t.fileTypes} headers={[t.type, t.count, t.bytes]}
            rows={measurement.files.categories.map(row => ({ key: row.name, cells: [name(row.name), row.count, format(row.bytes)] }))} />
          <Ranking title={t.heavy} headers={[t.folder, t.count, t.bytes]}
            rows={measurement.files.folders.map(row => ({ key: row.path, cells: [row.path, row.count, format(row.bytes)] }))} />
          <Ranking title={t.largest} headers={[t.file, t.type, t.modified, t.bytes]}
            rows={measurement.files.largest.map(row => ({ key: row.path, cells: [row.path, name(row.category), row.modified, format(row.bytes)] }))} />
        </div>
        <section className="storage-card storage-categories">
          <h3>{t.android}</h3>
          <p>{measurement.android_categories.status === "cached" ? t.cached : t.noCategories}</p>
          <dl>{measurement.android_categories.rows.map(row => <div key={row.name}>
            <dt>{name(row.name)}</dt><dd>{format(row.bytes)}</dd>
          </div>)}</dl>
        </section>
      </div>
    </>}
  </div>;
}
