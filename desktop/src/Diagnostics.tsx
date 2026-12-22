import { useEffect, useRef, useState } from "react";
import { Battery, BatteryCharging, CalendarDays, ChevronRight, Clock, HardDrive, MemoryStick, Thermometer } from "lucide-react";
import { labels, size, type Language } from "./i18n";
import type { HealthState, Indicator } from "./useHealth";
import { DiagnosticHistory, type Period } from "./DiagnosticHistory";
import type { OptimizationRequest } from "./Optimization";
import { Performance } from "./Performance";
import type { PerformanceState } from "./usePerformance";
import "./diagnostics.css";

const compact: Indicator[] = ["battery_condition", "temperature_c", "available_ram_bytes"];
const indicators: Indicator[] = [...compact, "charge_percent", "free_bytes", "uptime_days", "patch_age_days"];
const icons = {
  battery_condition: Battery, temperature_c: Thermometer, available_ram_bytes: MemoryStick,
  charge_percent: BatteryCharging, free_bytes: HardDrive, uptime_days: Clock, patch_age_days: CalendarDays,
};

const copy = {
  en: {
    title: "Health", measured: "Measured", pending: "Reading…",
    failed: "Read failed. Check the connection. Automatic retry in one minute.",
    stale: "Readings expired. Waiting for the next automatic update.",
    info: "Information", warning: "Check", ok: "Normal", good: "Good", code: "Code",
    day: "day", days: "days", missing: "Check this reading on the phone or wait for the next update.",
    battery_condition: ["Battery condition", "The controller reports normal operation. Check again if runtime drops.", "The controller reports a problem. Check Battery in Settings."],
    temperature_c: ["Battery temperature", "Check again if the phone warms up during use.", "Heat can slow the phone down. Pause heavy tasks and let it cool."],
    available_ram_bytes: ["Available RAM", "Android reuses memory as needed. Check again if apps feel slow."],
    charge_percent: ["Charge", "This is the remaining charge. Recharge when needed."],
    free_bytes: ["Free space", "Keep room for downloads and updates.", "Updates may fail. Open Storage to review large files."],
    uptime_days: ["Since restart", "If the phone feels slow, save your work before restarting it."],
    patch_age_days: ["Android patch", "Check Software update in Settings periodically.", "The patch is over 180 days old. Check Software update in Settings."],
  },
  it: {
    title: "Salute", measured: "Rilevazione", pending: "Lettura…",
    failed: "Lettura non riuscita. Controlla il collegamento. Nuovo tentativo automatico tra un minuto.",
    stale: "Dati scaduti. Attendi il prossimo aggiornamento automatico.",
    info: "Informazione", warning: "Da verificare", ok: "Regolare", good: "Buona", code: "Codice",
    day: "giorno", days: "giorni", missing: "Controlla il dato sul telefono o attendi il prossimo aggiornamento.",
    battery_condition: ["Stato batteria", "Il controller segnala un funzionamento regolare. Ricontrolla se cala l’autonomia.", "Il controller segnala un problema. Controlla Batteria nelle Impostazioni."],
    temperature_c: ["Temperatura batteria", "Ricontrolla se il telefono si scalda durante l’uso.", "Il calore può rallentare il telefono. Sospendi le attività intense e lascialo raffreddare."],
    available_ram_bytes: ["RAM disponibile", "Android riutilizza la memoria quando serve. Ricontrolla se le app rallentano."],
    charge_percent: ["Carica", "Indica la carica residua. Ricarica il telefono quando serve."],
    free_bytes: ["Spazio libero", "Tieni spazio per download e aggiornamenti.", "Gli aggiornamenti potrebbero fallire. In Spazio, controlla i file più grandi."],
    uptime_days: ["Dall’ultimo riavvio", "Se il telefono è lento, salva il lavoro prima di riavviarlo."],
    patch_age_days: ["Patch Android", "Verifica periodicamente gli aggiornamenti software nelle Impostazioni.", "La patch risale a oltre 180 giorni fa. Cerca aggiornamenti software nelle Impostazioni."],
  },
};

type Props = { language: Language; health: HealthState };

function reading({ health: { report }, language }: Props, key: Indicator) {
  const t = copy[language];
  const [name, detail, warning] = t[key];
  const item = report?.[key];
  const value = item?.value;
  const status = value == null ? "unavailable" : item!.status;
  let display = labels[language].unknown;
  if (value != null) {
    switch (key) {
      case "battery_condition": display = status === "ok" ? t.good : t.code + " " + value; break;
      case "temperature_c": display = value.toLocaleString(language, { minimumFractionDigits: 1 }) + " °C"; break;
      case "charge_percent": display = value + "%"; break;
      case "free_bytes": case "available_ram_bytes": display = size(value, language); break;
      default: display = value + " " + (value === 1 ? t.day : t.days);
    }
  }
  if (key === "patch_age_days" && report?.security_patch) display = report.security_patch + " · " + display;
  const advice = status === "unavailable" ? t.missing : status === "warning" ? warning : detail;
  return { name, display, status, advice, Icon: icons[key] };
}

function Header({ language, health: { report, problem } }: Props) {
  const t = copy[language];
  return <header className="health-heading">
    <h3>{t.title}</h3>
    <small>{report ? <time dateTime={report.measured_at}>
      {t.measured} {new Date(report.measured_at).toLocaleTimeString(language)}
    </time> : t[problem ?? "pending"]}</small>
  </header>;
}

export function HealthIndicators(props: Props & { open: (key: Indicator) => void }) {
  return <section className="health-indicators">
    <Header {...props} />
    {props.health.report && compact.map(key => {
      const { name, display, status, Icon } = reading(props, key);
      return <button key={key} onClick={() => props.open(key)} data-status={status}>
        <Icon size={18} /> {name}
        <strong>{display}{status === "warning" && <small>{copy[props.language].warning}</small>}</strong>
        <ChevronRight size={16} />
      </button>;
    })}
  </section>;
}

export function Diagnostics(props: Props & { serial: string; performance: PerformanceState; initial?: OptimizationRequest; focus?: Indicator; historyRange?: Period; initialPage?: "health" | "performance" | "history" }) {
  const { language, health, focus } = props;
  const [page, setPage] = useState<"health" | "performance" | "history">(props.initialPage ?? "health");
  const [initial, setInitial] = useState(props.initial);
  const selected = useRef<HTMLElement>(null);
  useEffect(() => { selected.current?.focus(); }, [focus]);
  return <div className="diagnostics">
    <div className="diagnostic-pages">
      <button aria-pressed={page === "health"} onClick={() => { setInitial(undefined); setPage("health"); }}>{copy[language].title}</button>
      <button aria-pressed={page === "performance"} onClick={() => setPage("performance")}>
        {language === "it" ? "Prestazioni" : "Performance"}
      </button>
      <button aria-pressed={page === "history"} onClick={() => { setInitial(undefined); setPage("history"); }}>
        {language === "it" ? "Storico" : "History"}
      </button>
    </div>
    {page === "history" ? <DiagnosticHistory latestMeasurement={props.performance.report?.measured_at} initialRange={props.historyRange} serial={props.serial} language={language} /> :
    page === "performance" ? <Performance language={language} state={props.performance} initial={initial} /> :
    <section className="surface-card">
      <Header {...props} />
      {health.report && indicators.map(key => {
        const { name, display, advice, status, Icon } = reading(props, key);
        return <article className="health-result" key={key} data-status={status} aria-label={name}
          tabIndex={-1} ref={focus === key ? selected : undefined}>
          <Icon size={20} />
          <div>
            <strong>{name}</strong>
            <small>{status !== "unavailable" && <b>{copy[language][status]} · </b>}{advice}</small>
          </div>
          <strong>{display}</strong>
        </article>;
      })}
    </section>}
  </div>;
}
