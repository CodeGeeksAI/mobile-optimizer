import { CalendarDays, History } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { size, type Language } from "./i18n";
import { TransferTimings, type Timings } from "./TransferTimings";
import { AppRestore, type Removal } from "./AppRestore";
import { animationCopy, AnimationValues, type Scales } from "./Animations";
import { compilation, Optimization, OptimizationOutcome, useOptimization } from "./Optimization";
import type { AppsState } from "./useApps";
import "./activity.css";

const labels = {
  en: {
    all: "All dates", from: "From date", to: "Through date", apply: "Show activity", invalid: "Check the date range.",
    waiting: "Reading local activity…", error: "Cannot read this phone’s local journal. Check storage and retry.",
    empty: "No activity recorded for these dates.", more: "Show more", records: "Records",
    result: { complete: "Completed", partial: "Partial", failed: "Failed", unknown: "Unknown" },
    complete: "Completed", partial: "Partial", failed: "Failed", unknown: "Unknown",
    selected: "Selected", change: "Measured change in free space", recovery: "Recoverable now",
    yes: "Yes", no: "No", removal: "Original", recorded: "Recorded values only",
    access: "Restore app access only. Deleted data stays lost.",
    checkAccess: "Review app access restoration", restoreRefused: "Restoration refused",
    resetRefused: "Reset refused",
    names: { "restore-access": "Restore app access", "clear-data": "Reset app data (irreversible)", cleared: "Data cleared", uninstall: "Uninstall app", "uninstall-profile": "Remove app from primary profile", offload: "Offload", paused: "Paused", copy: "Copy", move: "Move", trash: "Trash", delete: "Delete", restore: "Restore",
      animations: "Change animation duration", "restore-animations": "Restore animations",
      "kill-background": "Close cached background apps", compile: "Recompile apps",
      "trim-caches": "Clear app caches (irreversible)", "app-caches": "Clear app caches (irreversible)",
      "thumbnail-cache": "Clear generated thumbnails", "empty-folders": "Remove empty folders",
      expired: "Expired", emptied: "Emptied", trashed: "In trash", retention: "Retention", expire: "Remove expired", empty: "Empty trash",
      expired_copy: "Expired copy", emptied_copy: "Copy removed", corrupt: "Invalid copy",
      recover: "Recover to computer", recovered: "Recovered", restored: "Restored",
      phone_unavailable: "Phone unavailable", folder_unavailable: "Original folder unavailable",
      copied: "Copied", archived: "Already archived", collision: "Name conflict", full: "Disk full",
      missing: "Missing", refused: "Removal refused", retained: "Kept", removed: "Removed",
      uncertain: "Uncertain", changed: "Changed", unavailable: "Unavailable", unverified: "Unverified", pending: "Pending" },
  },
  it: {
    all: "Tutte le date", from: "Dal giorno", to: "Al giorno", apply: "Mostra attività", invalid: "Controlla le date.",
    waiting: "Lettura del registro locale…", error: "Impossibile leggere il registro del telefono. Controlla la memoria e riprova.",
    empty: "Nessuna attività registrata in queste date.", more: "Mostra altro", records: "Voci",
    result: { complete: "Operazione completata", partial: "Esito parziale", failed: "Operazione non riuscita", unknown: "Esito sconosciuto" },
    complete: "Completate", partial: "Parziali", failed: "Fallite", unknown: "Dato assente",
    selected: "Selezione", change: "Variazione misurata dello spazio libero", recovery: "Recuperabile ora",
    yes: "Sì", no: "No", removal: "Originale", recorded: "Solo valori registrati",
    access: "Puoi ripristinare solo l’accesso all’app. I dati eliminati restano persi.",
    checkAccess: "Esamina ripristino accesso all’app", restoreRefused: "Ripristino rifiutato",
    resetRefused: "Azzeramento rifiutato",
    names: { "restore-access": "Ripristino accesso all’app", "clear-data": "Azzeramento dati app (irreversibile)", cleared: "Dati eliminati", uninstall: "Disinstalla app", "uninstall-profile": "Rimuovi app dal profilo principale", offload: "Archiviazione", paused: "In pausa", copy: "Copia", move: "Spostamento", trash: "Cestino", delete: "Eliminazione", restore: "Ripristino",
      animations: "Modifica durata animazioni", "restore-animations": "Ripristino animazioni",
      "kill-background": "Chiusura app in cache in background", compile: "Ricompilazione app",
      "trim-caches": "Pulizia cache app (irreversibile)", "app-caches": "Pulizia cache app (irreversibile)",
      "thumbnail-cache": "Rimozione miniature generate", "empty-folders": "Rimozione cartelle vuote",
      expired: "Scaduto", emptied: "Eliminato", trashed: "Nel cestino", retention: "Conservazione", expire: "Rimozione scaduti", empty: "Svuotamento",
      expired_copy: "Copia scaduta", emptied_copy: "Copia eliminata", corrupt: "Copia danneggiata",
      recover: "Recupero sul computer", recovered: "Recuperato", restored: "Ripristinato",
      phone_unavailable: "Telefono non disponibile", folder_unavailable: "Cartella originale non disponibile",
      copied: "Copiato", archived: "Già archiviato", collision: "Nome in conflitto", full: "Disco pieno",
      missing: "Mancante", refused: "Rimozione rifiutata", retained: "Conservato", removed: "Rimosso",
      uncertain: "Incerto", changed: "Modificato", unavailable: "Non disponibile", unverified: "Non verificato", pending: "In attesa" },
  },
};

type Status = "complete" | "partial" | "failed" | "unknown";
type Totals = { selected_bytes: number | null; measured_change_bytes: number | null };
interface Entry extends Totals {
  time: string;
  action: string;
  status: Status;
  outcome: string | null;
  removal: string | null;
  detail: string;
  recovery: boolean | null;
  timings?: Timings | null;
  app_restore?: Removal | null;
  animation_restore?: string | null;
  current?: Scales | null;
  observed?: Scales | null;
}

type ActivityReport = {
  serial: string;
  date_from: string | null;
  date_to: string | null;
  entries: Entry[];
  summary: Totals & Record<Status | "records" | "selected_bytes_records" | "measured_change_bytes_records", number>;
};

type Props = {
  serial: string;
  language: Language;
  phoneName?: string;
  apps?: AppsState;
  restoreRecord?: string;
  animationRecord?: string;
};

export function Activity({ serial, language, apps, phoneName, restoreRecord, animationRecord }: Props) {
  const t = labels[language];
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const invalid = Boolean(from && to && from > to);
  const [query, setQuery] = useState({ from, to });
  const [result, setResult] = useState<ActivityReport | null>();
  const [limit, setLimit] = useState(50);
  const [restore, setRestore] = useState<Removal>();
  const connected = apps?.serial === serial;
  const optimization = useOptimization();
  const canOptimize = optimization?.serial === serial;
  const [animation, setAnimation] = useState<string>();
  const restoring = optimization?.running === "restore-animations";
  const openedAnimation = useRef<string | undefined>(undefined);

  useEffect(() => {
    if (!animationRecord || !canOptimize || openedAnimation.current === animationRecord || result?.serial !== serial) return;
    openedAnimation.current = animationRecord;
    if (result.entries.some(row => row.animation_restore === animationRecord && row.recovery)) {
      setAnimation(animationRecord);
    }
  }, [animationRecord, canOptimize, result, serial]);
  const opened = useRef<string | undefined>(undefined);

  useEffect(() => {
    if (!restoreRecord || opened.current === restoreRecord || !connected || result?.serial !== serial) return;
    opened.current = restoreRecord;
    const target = result.entries.find(row => row.app_restore?.record === restoreRecord)?.app_restore;
    if (target) setRestore(target);
  }, [restoreRecord, connected, serial, result]);

  useEffect(() => {
    let current = true;
    const dateFrom = query.from || null;
    const dateTo = query.to || null;
    invoke<ActivityReport>("phone_activity", { serial, dateFrom, dateTo }).then(report => {
      if (!current) return;
      if (report.serial !== serial || report.date_from !== dateFrom || report.date_to !== dateTo) {
        setResult(null);
        return;
      }
      setResult(report);
    }).catch(() => { if (current) setResult(null); });
    return () => { current = false; };
  }, [serial, query, restoring]);

  const name = (key: string) => Object.hasOwn(t.names, key) ? t.names[key as keyof typeof t.names] : key;
  const outcomeName = (action: string, outcome: string) =>
    (["kill-background", "compile", "animations", "restore-animations"].includes(action)) && outcome === "refused" ?
      (language === "it" ? "Richiesta rifiutata" : "Request refused") :
    action === "restore-access" && outcome === "refused" ? t.restoreRefused :
    action === "clear-data" && outcome === "refused" ? t.resetRefused : name(outcome);
  const amount = (bytes: number | null) => bytes === null ? t.unknown : size(bytes, language);
  const stats = result?.serial === serial ? result.summary : undefined;
  return <section className="activity">
    <form className="surface-card" onSubmit={event => {
      event.preventDefault();
      if (invalid || apps?.changing) return;
      setRestore(undefined);
      setAnimation(undefined);
      setResult(undefined);
      setLimit(50);
      setQuery({ from, to });
    }}>
      <CalendarDays size={22} aria-hidden="true" />
      <label>{t.from}<input type="date" value={from} onChange={event => setFrom(event.target.value)} /></label>
      <label>{t.to}<input type="date" value={to} onChange={event => setTo(event.target.value)} /></label>
      <button className="primary" disabled={invalid || apps?.changing}>{t.apply}</button>
    </form>
    {connected && apps && restore && <AppRestore key={restore.record} serial={serial}
      phoneName={phoneName || serial} language={language} apps={apps} target={restore}
      close={() => setRestore(undefined)} refresh={() => setQuery({ ...query })} />}
    {canOptimize && animation && <Optimization key={animation} action="restore-animations" language={language}
      initial={{ action: "restore-animations", record: animation }} close={() => setAnimation(undefined)} />}
    {canOptimize && !animation && <OptimizationOutcome language={language} action="restore-animations" />}
    {invalid && <p role="alert">{t.invalid}</p>}
    {result === null ? <p role="alert">{t.error}</p> :
      !result || !stats ? <p role="status">{t.waiting}</p> :
      !stats.records ? <p className="surface-card empty-state"><History size={30} aria-hidden="true" />{t.empty}</p> : <>
        <div className="activity-summary surface-card">
          <strong>{t.records} · {stats.records} · {query.from || query.to ? [query.from || "…", query.to || "…"].join(" – ") : t.all}</strong>
          <span>{t.complete} {stats.complete} · {t.partial} {stats.partial} · {t.failed} {stats.failed} · {t.unknown} {stats.unknown}</span>
          <small>{t.recorded} · {t.selected} {amount(stats.selected_bytes)} ({stats.selected_bytes_records}/{stats.records})</small>
          <small>{t.change} {amount(stats.measured_change_bytes)} ({stats.measured_change_bytes_records}/{stats.records})</small>
        </div>
        {result.entries.slice(0, limit).map((row, i) => <article className="surface-card" key={i} data-status={row.status}>
          <div><h3>{name(row.action)}</h3><time>{row.time}</time></div>
          {row.action === "compile" && row.outcome && Object.hasOwn(compilation[language], row.outcome) ?
            <strong>{compilation[language][row.outcome as keyof typeof compilation.en]}</strong> :
          <strong>{t.result[row.status]}{row.outcome && row.outcome !== row.status && " · " + outcomeName(row.action, row.outcome)}</strong>}
          {row.removal && <span>{t.removal} · {name(row.removal)}</span>}
          {row.timings && <TransferTimings language={language} timings={row.timings} />}
          {row.current && row.observed && <AnimationValues language={language} from={row.current} to={row.observed} />}
          {row.detail && <p>{row.detail}</p>}
          {row.selected_bytes !== null && <small>{t.selected} · {amount(row.selected_bytes)}</small>}
          <small>{t.change} · {amount(row.measured_change_bytes)}</small>
          {row.action === "uninstall-profile" && row.recovery ?
            <small>{t.access}</small> :
            <small>{t.recovery} · {row.recovery === null ? t.unknown : row.recovery ? t.yes : t.no}</small>}
          {canOptimize && row.recovery && row.animation_restore &&
            <button disabled={!!animation || !!optimization.running || !!restore || apps?.changing}
              onClick={() => setAnimation(row.animation_restore!)}>{animationCopy[language]["restore-animations"].review}</button>}
          {connected && row.action === "uninstall-profile" && row.recovery && row.app_restore &&
            <button disabled={!!animation || restoring || apps?.changing || apps?.status === "reading" || restore?.record === row.app_restore.record}
              onClick={() => setRestore(row.app_restore!)}>{t.checkAccess}</button>}
        </article>)}
        {limit < stats.records && <button onClick={() => setLimit(limit + 50)}>{t.more}</button>}
      </>}
  </section>;
}
