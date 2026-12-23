import { useAnalysisRunning } from "./ChangeReview";
import { Activity, RefreshCw } from "lucide-react";
import { Optimization, useOptimization, type OptimizationRequest } from "./Optimization";
import { labels, size, type Language } from "./i18n";
import type { PerformanceReport, PerformanceState } from "./usePerformance";

const choices = ["trim-caches", "kill-background", "compile", "animations"] as const;

const copy = {
  en: {
    actions: "Review an action", title: "Performance", measure: "Measure performance", repeat: "Repeat measurement", reading: "Measuring…",
    count: "Processes per list", invalid: "Enter a whole number from 1 to 100.", failed: "Measurement failed. Check the connection and try again.",
    intro: "Read memory and CPU use over two seconds. Process names stay on this computer.",
    sample: "One two-second CPU sample cannot explain a slowdown. Compare readings during the slowdown and at idle.",
    hot: "The battery is warm. Let the phone cool and measure again.",
    low: "Storage is low. Review large files in Storage.",
    available: "Available RAM", swap: "Free swap", overall: "Overall CPU", cores: "cores",
    space: "Free storage", temp: "Battery temperature", load: "Average load · 1 / 5 / 15 min",
    memoryList: "By memory", cpuList: "By CPU", details: "Technical details and animation scales",
    pss: "PSS divides shared memory among processes.", single: "100% means one full core.",
    scales: ["Windows", "Transitions", "Animator duration"],
    notes: "RAM includes memory Android can reuse. Swap holds memory pages outside active RAM. Load counts running or waiting tasks.",
    measured: "Measured", total: "of",
  },
  it: {
    actions: "Esamina un intervento", title: "Prestazioni", measure: "Misura prestazioni", repeat: "Ripeti misurazione", reading: "Misurazione…",
    count: "Processi per elenco", invalid: "Inserisci un numero intero da 1 a 100.", failed: "Misurazione non riuscita. Controlla il collegamento e riprova.",
    intro: "Misura RAM e CPU per due secondi. I nomi dei processi restano su questo computer.",
    sample: "Un campione della CPU di due secondi non spiega il rallentamento. Confronta le misure durante il problema e a riposo.",
    hot: "La batteria è calda. Lascia raffreddare il telefono e ripeti la misurazione.",
    low: "Lo spazio scarseggia. Controlla i file più grandi in Spazio.",
    available: "RAM disponibile", swap: "Swap libero", overall: "CPU complessiva", cores: "core",
    space: "Spazio libero", temp: "Temperatura batteria", load: "Carico medio · 1 / 5 / 15 min",
    memoryList: "Per memoria", cpuList: "Per CPU", details: "Dettagli tecnici e scale delle animazioni",
    pss: "La PSS ripartisce la memoria condivisa tra i processi.", single: "Il 100% equivale a un core intero.",
    scales: ["Finestre", "Transizioni", "Durata animazioni"],
    notes: "La RAM disponibile include quella riutilizzabile da Android. Lo swap conserva pagine di memoria fuori dalla RAM attiva. Il carico indica i processi in esecuzione o in attesa.",
    measured: "Rilevazione", total: "su",
  },
};

function ProcessRow({ name, value }: { name: string; value: string }) {
  return <li><div><span>{name}</span><strong>{value}</strong></div></li>;
}

function Results({ language, report: r }: { language: Language; report: PerformanceReport }) {
  const t = copy[language];
  const unknown = labels[language].unknown;
  const bytes = (value: number | null) => value == null ? unknown : size(value, language);
  function capacity(name: string, value: number | null, total: number | null) {
    return <div>
      <dt>{name}</dt>
      <dd>{bytes(value)} {t.total} {bytes(total)}</dd>
      {value != null && total != null && total > 0 && <progress aria-label={name} value={value} max={total} />}
    </div>;
  }
  const scales = [r.animations.window_animation_scale, r.animations.transition_animation_scale, r.animations.animator_duration_scale];
  return <>
    <time dateTime={r.measured_at}>{t.measured} {new Date(r.measured_at).toLocaleString(language)}</time>
    <dl className="performance-stats">
      {capacity(t.available, r.available_ram_bytes, r.total_ram_bytes)}
      <div>
        <dt>{t.overall}</dt>
        <dd>{r.cpu_percent == null ? unknown : r.cpu_percent.toLocaleString(language) + "%" + (r.cores ? " · " + r.cores + " " + t.cores : "")}</dd>
        {r.cpu_percent != null && <progress aria-label={t.overall} value={r.cpu_percent} max={100} />}
      </div>
      {capacity(t.space, r.free_bytes, r.total_bytes)}
      <div><dt>{t.temp}</dt><dd>{r.temperature_c == null ? unknown : r.temperature_c.toLocaleString(language) + " °C"}</dd></div>
    </dl>
    {r.hot && <p className="performance-warning">{t.hot}</p>}
    {r.low_storage && <p className="performance-warning">{t.low}</p>}
    <small>{t.sample}</small>
    <details>
      <summary>{t.details}</summary>
      <small>{t.notes}</small>
      <dl className="performance-stats">
        {capacity(t.swap, r.swap_free_bytes, r.swap_total_bytes)}
        <div><dt>{t.load}</dt><dd>{r.load?.map(v => v.toLocaleString(language)).join(" / ") ?? unknown}</dd></div>
        {scales.map((value, i) => <div key={i}>
          <dt>{t.scales[i]}</dt><dd>{value == null ? unknown : value + "×"}</dd>
        </div>)}
      </dl>
      <div className="performance-ranks">
        <section>
          <h3>{t.memoryList}</h3>
          <small>{t.pss}</small>
          {r.by_memory ? <ol>{r.by_memory.map((row, i) =>
            <ProcessRow key={i} name={row.name} value={bytes(row.pss_bytes)} />
          )}</ol> : <p>{unknown}</p>}
        </section>
        <section>
          <h3>{t.cpuList}</h3>
          <small>{t.single}</small>
          {r.by_cpu ? <ol>{r.by_cpu.map((row, i) =>
            <ProcessRow key={i} name={row.name} value={row.core_percent.toLocaleString(language) + "%"} />
          )}</ol> : <p>{unknown}</p>}
        </section>
      </div>
    </details>
  </>;
}

export function Performance({ language, state, initial }: { language: Language; state: PerformanceState; initial?: OptimizationRequest }) {
  const t = copy[language];
  const { count, setCount, report, measure, status } = state;
  const analyzing = useAnalysisRunning();
  const busy = status === "reading";
  const valid = Number.isInteger(Number(count)) && Number(count) >= 1 && Number(count) <= 100;
  const running = !!useOptimization()?.running;
  const Icon = report ? RefreshCw : Activity;
  return <section className="surface-card performance">
    <header><h3>{t.title}</h3>
    <small>{t.intro}</small></header>
    <form noValidate onSubmit={event => { event.preventDefault(); if (valid && !analyzing && !running && !busy) void measure(); }}>
      <label>{t.count} <input type="number" min={1} max={100} required disabled={busy}
        aria-invalid={!valid} value={count} onChange={event => setCount(event.target.value)} /></label>
      <button className="primary" type="submit" disabled={!valid || busy || analyzing || running}>
        <Icon size={16} /> {busy ? t.reading : report ? t.repeat : t.measure}
      </button>
    </form>
    {!valid && <p role="alert">{t.invalid}</p>}
    {status === "failed" && <p role="alert">{t.failed}</p>}
    {report && <Results report={report} language={language} />}
    <h3 className="performance-heading">{t.actions}</h3>
    <Optimization measuring={busy} initial={initial} action={choices} language={language} />
  </section>;
}
