import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { size, type Language } from "./i18n";
import "./diagnosticHistory.css";

const labels = {
  en: {
    title: "History", offline: "Disconnected · Saved readings only", days: "days",
    from: "From date", to: "Through date", show: "Show readings", invalid: "Check the date range.",
    waiting: "Reading local history…", error: "Cannot access local history. Check storage and retry.",
    empty: "No readings for these dates. Connect the phone and measure performance to add one.",
    policy: "Days to keep", save: "Save retention", keeping: "Diagnostic retention",
    warning: "Saving permanently removes older diagnostics for this phone. Trash, Activity, conversations and storage reports are independent.",
    evidence: "Local dates. Each point is a measurement. A dash means unavailable. Differences alone cannot establish a cause.",
    time: "Measured (local time)", source: "Check", free_bytes: "Free space", temperature_c: "Battery temperature",
    available_ram_bytes: "Available RAM", cpu_percent: "Overall CPU", cores: "cores",
    incomplete: "A matching reading is missing from this period or has expired.",
    mismatch: "CPU comparison unavailable. Check for a missing reading, different core counts or sample durations.",
    before: "Before", after: "After", health: "Health", performance: "Performance", storage: "Storage",
    "trim-caches": "App caches", "kill-background": "Background apps", compile: "Recompile",
    animations: "Animations", "restore-animations": "Restore animations",
    complete: "Completed", partial: "Partial", refused: "Refused", uncertain: "Uncertain",
  },
  it: {
    title: "Storico", offline: "Disconnesso · Solo letture salvate", days: "giorni",
    from: "Dal giorno", to: "Al giorno", show: "Mostra letture", invalid: "Controlla le date.",
    waiting: "Lettura dello storico locale…", error: "Storico non accessibile. Controlla la memoria e riprova.",
    empty: "Nessuna lettura per queste date. Collega il telefono e misura le prestazioni per aggiungerne una.",
    policy: "Giorni da conservare", save: "Salva durata", keeping: "Conservazione dello storico",
    warning: "Il salvataggio elimina definitivamente le letture precedenti di questo telefono. Cestino, Attività, conversazioni e report dello spazio restano indipendenti.",
    evidence: "Date locali. Ogni punto indica una misura. Il trattino indica un dato assente. Le differenze da sole non dimostrano una causa.",
    time: "Rilevazione (ora locale)", source: "Verifica", free_bytes: "Spazio libero", temperature_c: "Temperatura batteria",
    available_ram_bytes: "RAM disponibile", cpu_percent: "CPU complessiva", cores: "core",
    incomplete: "Una lettura del confronto manca in questo periodo o è scaduta.",
    mismatch: "Confronto CPU non disponibile. Controlla se manca una lettura o se cambiano il numero di core o la durata del campione.",
    before: "Prima", after: "Dopo", health: "Salute", performance: "Prestazioni", storage: "Spazio",
    "trim-caches": "Cache app", "kill-background": "App in background", compile: "Ricompilazione",
    animations: "Animazioni", "restore-animations": "Ripristino animazioni",
    complete: "Completato", partial: "Parziale", refused: "Rifiutato", uncertain: "Incerto",
  },
};

const metrics = ["free_bytes", "temperature_c", "available_ram_bytes", "cpu_percent"] as const;
type Metric = typeof metrics[number];
type Sample = Record<Metric, number | null> & {
  measured_at: string;
  source: "performance" | "health" | "storage" | "animations" | "restore-animations" | "trim-caches" | "kill-background" | "compile";
  pair: number | null;
  phase: "reading" | "before" | "after";
  status: "complete" | "partial" | "refused" | "uncertain" | null;
  cores: number | null;
  sample_seconds: number | null;
  comparable_cpu: boolean | null;
};
type History = { samples: Sample[]; retention_days: number; date_from: string; date_to: string };
export type Period = { days: number } | { dateFrom: string; dateTo: string };

function format(value: number, metric: Metric, language: Language) {
  if (metric === "temperature_c") return value.toLocaleString(language) + " °C";
  if (metric === "cpu_percent") return value.toLocaleString(language) + "%";
  return size(value, language);
}

function Readings({ report, language }: { report: History; language: Language }) {
  const t = labels[language];
  const start = new Date(report.date_from + "T00:00:00").getTime();
  const end = new Date(report.date_to + "T23:59:59.999").getTime();
  if (!report.samples.length) return <p role="status">{t.empty}</p>;
  const pairs = report.samples.flatMap(row => row.pair == null ? [] : [row.pair]);
  return <>
    <small>{t.evidence}</small>
    {pairs.length > 0 && <div className="history-legend">
      <small data-phase="before">■ {t.before}</small>
      <small data-phase="after">● {t.after}</small>
    </div>}
    <div className="history-plots" aria-hidden="true">
      {metrics.map(key => {
        const points = report.samples.flatMap(row => row[key] == null ? [] :
          [{ time: Date.parse(row.measured_at), value: row[key], phase: row.phase }]);
        const values = points.map(p => p.value);
        const low = Math.min(...values);
        const high = Math.max(...values);
        return <div key={key}>
          <strong>{t[key]}</strong>
          <small>{!points.length ? "—" : low === high ? format(low, key, language) :
            format(low, key, language) + " – " + format(high, key, language)}</small>
          <div className="history-track">
            {points.map(({ time, value, phase }, index) =>
              <i key={index} data-phase={phase} style={{
                left: (time - start) / (end - start) * 100 + "%",
                bottom: (low === high ? 50 : (value - low) / (high - low) * 100) + "%",
              }} />)}
          </div>
        </div>;
      })}
    </div>
    {new Set(pairs).size * 2 !== pairs.length && <p><small>{t.incomplete}</small></p>}
    {report.samples.some(row => row.comparable_cpu === false && row.source !== "trim-caches") &&
      <small>{t.mismatch}</small>}
    <div className="history-scroll" tabIndex={0} role="region" aria-label={t.title}>
      <table>
        <thead><tr>{[t.time, t.source, ...metrics.map(key => t[key])].map(name => <th key={name}>{name}</th>)}</tr></thead>
        <tbody>{report.samples.map((row, i) => <tr key={i} data-phase={row.phase}>
          <th scope="row"><time dateTime={row.measured_at}>{new Date(row.measured_at).toLocaleString(language)}</time></th>
          <td>{t[row.source]}
            {row.phase !== "reading" && <strong> #{row.pair} · {t[row.phase]}</strong>}
            {row.status && <small>{t[row.status]}</small>}
          </td>
          {metrics.map(key => {
            const value = row[key];
            return <td key={key}>{value == null ? "—" : format(value, key, language)}
              {key.endsWith("bytes") && value != null && value >= 1024 && <small>{value.toLocaleString(language)} B</small>}
              {key === "cpu_percent" && row.cores != null && <small>{row.cores} {t.cores} · {row.sample_seconds ?? "—"} s</small>}
            </td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
  </>;
}

type Props = { serial: string; language: Language; offline?: boolean; initialRange?: Period; latestMeasurement?: string };

export function DiagnosticHistory({ serial, language, offline, initialRange, latestMeasurement }: Props) {
  const t = labels[language];
  const [range, setRange] = useState<Period>(initialRange ?? { days: 30 });
  const [from, setFrom] = useState(initialRange && "dateFrom" in initialRange ? initialRange.dateFrom : "");
  const [to, setTo] = useState(initialRange && "dateTo" in initialRange ? initialRange.dateTo : "");
  const invalid = !!(from && to && from > to);
  const [retention, setRetention] = useState("");
  const [saving, setSaving] = useState(false);
  const [report, setReport] = useState<History | null>();

  useEffect(() => {
    let current = true;
    setReport(undefined);
    invoke<History>("diagnostic_history", { serial, ...range }).then(result => {
      if (!current) return;
      setReport(result);
      setRetention(String(result.retention_days));
    }).catch(() => { if (current) setReport(null); });
    return () => { current = false; };
  }, [serial, range, latestMeasurement]);

  async function save() {
    setSaving(true);
    try {
      await invoke("set_diagnostic_retention", { serial, days: Number(retention) });
      setRange({ ...range });
    } catch { setReport(null); }
    finally { setSaving(false); }
  }

  return <section className="surface-card diagnostic-history">
    <header className="health-heading"><h3>{t.title}</h3>{offline && <small>{t.offline}</small>}</header>
    <div className="diagnostic-pages">
      {[7, 30, 90].map(days => <button key={days} disabled={saving} aria-pressed={"days" in range && range.days === days}
        onClick={() => setRange({ days })}>{days} {t.days}</button>)}
      <form onSubmit={event => {
        event.preventDefault();
        if (!invalid) setRange({ dateFrom: from, dateTo: to });
      }}>
        <label>{t.from}<input type="date" required value={from} onChange={event => setFrom(event.target.value)} /></label>
        <label>{t.to}<input type="date" required value={to} onChange={event => setTo(event.target.value)} /></label>
        <button disabled={saving || invalid}>{t.show}</button>
      </form>
    </div>
    {invalid && <p role="alert">{t.invalid}</p>}
    {report === null ? <p role="alert">{t.error}</p> : !report ? <p role="status">{t.waiting}</p> : <>
      <header className="health-heading">
        <strong>{report.date_from} – {report.date_to}</strong>
        <details>
          <summary>{t.keeping} · {report.retention_days} {t.days}</summary>
          <form onSubmit={event => { event.preventDefault(); void save(); }}>
            <small>{t.warning}</small>
            <label>{t.policy}<input type="number" min={1} max={3650} required disabled={saving} value={retention}
              onChange={event => setRetention(event.target.value)} /></label>
            <button disabled={saving || Number(retention) === report.retention_days}>{t.save}</button>
          </form>
        </details>
      </header>
      <Readings report={report} language={language} />
    </>}
  </section>;
}
