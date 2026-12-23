import { Channel, invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, CircleAlert, ClipboardList, ScanLine, Square } from "lucide-react";
import { labels, size, type Language } from "./i18n";
import type { CleanupPlan } from "./cleanupReport";
import type { StorageReport } from "./storageReport";
import type { AppInventory, AppsState } from "./useApps";
import type { HealthSummary } from "./useHealth";
import type { PerformanceReport, PerformanceState } from "./usePerformance";
import { useOptimization } from "./Optimization";
import { useSpacePlan } from "./SpacePlan";
import "./analysis.css";

const checks = ["health", "storage", "cleanup", "apps", "performance"] as const;
export type Check = typeof checks[number];
export type FindingKind = "heat" | "low_space" | "low_memory" | "cache" | "idle_apps" | "empty_folders";
type Finding = {
  kind: FindingKind;
  priority: "attention" | "recommended" | "review" | "optional";
  check: Check;
  value: number;
};
export type OpenFinding = (key: Check, kind?: FindingKind) => void;

type Reports = {
  findings?: Finding[];
  health?: HealthSummary | null;
  storage?: StorageReport | null;
  cleanup?: CleanupPlan | null;
  apps?: AppInventory | null;
  performance?: PerformanceReport | null;
  space?: string;
};
type Event = { [K in Check]: { event: K; data: Reports[K] } }[Check] |
  { event: "final"; data: { serial: string; space: string | null; findings: Finding[] } } | { event: "failure" };
type Phase = "idle" | "running" | "stopped" | "failed" | "finished";

// The workspace remounts on disconnect, device switch and operator transitions.
// Retire callbacks synchronously, including a start whose native ID is still pending.
export function useAnalysis(serial: string | undefined, apps: AppsState, performance: PerformanceState) {
  const [reports, setReports] = useState<Reports>({});
  const [expanded, setExpanded] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const cancel = useRef<() => void>(undefined);
  useEffect(() => () => cancel.current?.(), []);

  function start() {
    if (!serial || cancel.current) return;
    setReports({});
    setExpanded(false);
    setPhase("running");
    let index = 0;
    function finish(status: Phase) {
      cancel.current = undefined;
      setPhase(status);
    }
    const events = new Channel<Event>(message => {
      if (cancel.current !== stop) return;
      if (message.event === "failure") return finish("failed");
      if (message.event === "final") {
        if (message.data.serial !== serial || index !== checks.length) return finish("failed");
        setReports(previous => ({ ...previous, space: message.data.space ?? undefined, findings: message.data.findings }));
        return finish("finished");
      }
      const { event, data } = message;
      if (event !== checks[index++] || (data && (data.serial !== serial || !Number.isFinite(Date.parse(data.measured_at))))) {
        stop();
        return finish("failed");
      }
      if (event === "apps" && data) apps.accept(data);
      if (event === "performance" && data) performance.accept(data);
      setReports(previous => ({ ...previous, [event]: data }));
    });
    function stop() {
      cancel.current = undefined;
      void job.then(id => invoke("cancel_scan", { id })).catch(() => {});
    }
    cancel.current = stop;
    const job = invoke<number>("analyze_phone", { serial, events });
    job.catch(() => { if (cancel.current === stop) finish("failed"); });
  }

  function stop() {
    cancel.current?.();
    setPhase("stopped");
  }

  function invalidate() {
    cancel.current?.();
    setReports({});
    setPhase("idle");
  }

  return { phase, reports, expanded, setExpanded, start, stop, invalidate, running: phase === "running",
    busy: apps.changing || apps.status === "reading" || performance.status === "reading" };
}
export type AnalysisState = ReturnType<typeof useAnalysis>;

const copy = {
  en: {
    none: "No priorities identified from the available checks.",
    priorities: "Priorities", more: "Show all findings", less: "Show fewer findings", readings: "All checks",
    attention: "Needs attention", recommended: "Recommended", review: "Worth reviewing", optional: "Optional",
    heat: "High battery temperature. Pause heavy tasks and let the phone cool.",
    low_space: "Little space left for updates. Check storage before downloading.",
    low_memory: "Available RAM was low twice. Check memory use again under normal load.",
    cache: "Check the cache estimate. Apps may open more slowly after cleanup.",
    idle_apps: "These apps appear large and have no recorded use for 60+ days. Check usage and personal data.",
    empty_folders: "Review empty folders for tidiness. Removing them frees no file space.",
    start: "Analyze phone", title: "Phone analysis", hint: "Read-only checks on this computer.",
    results: "Back to results", stop: "Stop", stopped: "Stopped", failed: "Analysis interrupted. Check the connection and wait for active operations to finish.",
    partial: "Partial", unavailable: "Unavailable", current: "Checking", pending: "Pending", skipped: "Skipped",
    health: "Health", storage: "Storage", cleanup: "Cleanup", apps: "Apps", performance: "Performance",
    groups: "groups", free: "free", finishing: "Preparing results",
  },
  it: {
    none: "Nessuna priorità emersa dai controlli disponibili.",
    priorities: "Priorità", more: "Mostra tutti i risultati", less: "Mostra meno risultati", readings: "Tutti i controlli",
    attention: "Richiede attenzione", recommended: "Consigliato", review: "Da valutare", optional: "Facoltativo",
    heat: "Temperatura della batteria elevata. Sospendi le attività intense e lascia raffreddare il telefono.",
    low_space: "Resta poco spazio per gli aggiornamenti. Controlla lo spazio prima di scaricare file.",
    low_memory: "RAM disponibile bassa in due letture. Ricontrolla la memoria durante l’uso normale.",
    cache: "Verifica la stima della cache. Dopo la pulizia le app possono aprirsi più lentamente.",
    idle_apps: "App che sembrano occupare molto spazio, senza uso registrato da almeno 60 giorni. Controlla i dati personali.",
    empty_folders: "Esamina le cartelle vuote per fare ordine. Rimuoverle non libera spazio.",
    start: "Analizza il telefono", title: "Analisi del telefono", hint: "Controlli in sola lettura su questo computer.",
    results: "Torna ai risultati", stop: "Interrompi", stopped: "Analisi interrotta", failed: "Analisi interrotta. Verifica il collegamento e attendi la fine delle operazioni in corso.",
    partial: "Parziale", unavailable: "Non disponibile", current: "In corso", pending: "In attesa", skipped: "Saltato",
    health: "Salute", storage: "Spazio", cleanup: "Pulizia", apps: "Applicazioni", performance: "Prestazioni",
    groups: "gruppi", free: "liberi", finishing: "Preparazione dei risultati",
  },
};

type Props = { analysis: AnalysisState; language: Language };

export function AnalysisProgress({ analysis, language, overview, back }: Props & { overview: boolean; back: () => void }) {
  const t = copy[language];
  const space = useSpacePlan();
  const away = !overview || space?.visible;
  const { phase, running, reports } = analysis;
  if (phase === "idle" || (!running && !away)) return null;
  const done = checks.filter(key => key in reports).length;
  return <section className="analysis-progress" aria-label={t.title}>
    <strong role="status">{t.title} · {done}/{checks.length}
      {running && <> · {checks[done] ? t[checks[done]] : t.finishing}</>}
      {phase === "stopped" && " · " + t.stopped}
    </strong>
    {running && <small>{t.pending} · {Math.max(0, checks.length - done - 1)}</small>}
    {running && <button onClick={analysis.stop}><Square size={14} />{t.stop}</button>}
    {away && <button onClick={() => { space?.close(); back(); }}>{t.results}</button>}
  </section>;
}

function reading(check: Check, r: Reports, language: Language) {
  const t = copy[language];
  const temperature = r.health?.temperature_c.value;
  const cpu = r.performance?.cpu_percent;
  const coverage = (status: string) => status === "complete" ? "" :
    " · " + (status === "partial" ? t.partial : t.unavailable);
  switch (check) {
    case "health": return temperature == null ? labels[language].unknown : temperature.toLocaleString(language) + " °C";
    case "performance": return cpu == null ? labels[language].unknown : cpu.toLocaleString(language) + "% CPU";
    case "apps": return r.apps!.apps.length.toLocaleString(language);
    case "storage": return size(r.storage!.free_bytes, language) + " " + t.free + coverage(r.storage!.files.status);
    case "cleanup": return r.cleanup!.groups.length + " " + t.groups + coverage(r.cleanup!.coverage);
  }
}

function Priorities({ analysis, language, open }: Props & { open: OpenFinding }) {
  const { expanded, setExpanded, reports: { findings = [] } } = analysis;
  const t = copy[language];
  function row({ kind, check, priority, value }: Finding) {
    const Icon = priority === "attention" ? CircleAlert : ClipboardList;
    const reading = kind === "heat" ? value.toLocaleString(language) + " °C" :
      kind === "idle_apps" || kind === "empty_folders" ? value.toLocaleString(language) : size(value, language);
    return <button key={kind} data-priority={priority} onClick={() => open(check, kind)}>
      <Icon aria-hidden size={18} />
      <span><strong>{t[priority]} · {reading}</strong> {t[kind]}</span>
      <small>{t[check]}</small><ArrowRight aria-hidden size={15} />
    </button>;
  }
  return <section className="analysis-priorities" aria-label={t.priorities}>
    {findings.slice(0, 3).map(row)}
    {findings.length > 3 && <button aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
      {expanded ? t.less : t.more + " (" + findings.length + ")"}
    </button>}
    {expanded && findings.slice(3).map(row)}
  </section>;
}

export function AnalysisPanel({ analysis, language, open, blocked }: Props & { open: OpenFinding; blocked: boolean }) {
  const t = copy[language];
  const { phase, running, reports } = analysis;
  const changing = useOptimization()?.running;
  const space = useSpacePlan();
  const current = checks.find(key => !(key in reports));
  return <section className="phone-analysis surface-card" aria-label={t.title}>
    <header>
      <div><h3>{t.title}</h3><small>{phase === "stopped" ? t.stopped : t.hint}</small></div>
      {!running && <button className="primary" disabled={blocked || analysis.busy || !!changing || space?.busy}
        onClick={analysis.start}><ScanLine size={18} />{t.start}</button>}
    </header>
    {phase === "failed" && <p role="alert">{t.failed}</p>}
    {reports.findings?.length === 0 && <p role="status">{t.none}</p>}
    {!!reports.findings?.length && <Priorities analysis={analysis} language={language} open={open} />}
    {phase !== "idle" && <div className="analysis-results" role="group" aria-label={t.readings}>
      {checks.map(key => {
        const report = reports[key];
        const status = report === null ? t.unavailable : !running ? t.skipped : key === current ? t.current : t.pending;
        return <button key={key} disabled={!report} onClick={() => open(key)}>
          <span>{t[key]} <small>{report ? reading(key, reports, language) : status}</small>
            {report && <time dateTime={report.measured_at}>{new Date(report.measured_at).toLocaleTimeString(language)}</time>}
          </span>
          {report && <ArrowRight size={15} />}
        </button>;
      })}
    </div>}
  </section>;
}
