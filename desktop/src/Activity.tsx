import { CalendarDays, History } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { size, type Language } from "./i18n";
import "./activity.css";

const labels = {
  en: {
    all: "All dates", from: "From date", to: "Through date", apply: "Show activity", invalid: "Check the date range.",
    waiting: "Reading local activity…", error: "Cannot read this phone’s local journal. Check storage and retry.",
    empty: "No activity recorded for these dates.", more: "Show more", records: "Records",
    complete: "Completed", partial: "Partial", failed: "Failed", unknown: "Unknown",
    selected: "Selected", change: "Measured change in free space", recovery: "Recoverable now",
    yes: "Yes", no: "No", removal: "Original", recorded: "Recorded values only",
    names: { copy: "Copy", move: "Move", trash: "Trash", delete: "Delete", restore: "Restore",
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
    complete: "Completate", partial: "Parziali", failed: "Fallite", unknown: "Dato assente",
    selected: "Selezione", change: "Variazione misurata dello spazio libero", recovery: "Recuperabile ora",
    yes: "Sì", no: "No", removal: "Originale", recorded: "Solo valori registrati",
    names: { copy: "Copia", move: "Spostamento", trash: "Cestino", delete: "Eliminazione", restore: "Ripristino",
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
}

type ActivityReport = {
  serial: string;
  date_from: string | null;
  date_to: string | null;
  entries: Entry[];
  summary: Totals & Record<Status | "records" | "selected_bytes_records" | "measured_change_bytes_records", number>;
};

export function Activity({ serial, language }: { serial: string; language: Language }) {
  const t = labels[language];
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const invalid = Boolean(from && to && from > to);
  const [query, setQuery] = useState({ from, to });
  const [result, setResult] = useState<ActivityReport | null>();
  const [limit, setLimit] = useState(50);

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
  }, [serial, query]);

  const name = (key: string) => Object.hasOwn(t.names, key) ? t.names[key as keyof typeof t.names] : key;
  const amount = (bytes: number | null) => bytes === null ? t.unknown : size(bytes, language);
  const stats = result?.serial === serial ? result.summary : undefined;
  return <section className="activity">
    <form className="surface-card" onSubmit={event => {
      event.preventDefault();
      if (invalid) return;
      setResult(undefined);
      setLimit(50);
      setQuery({ from, to });
    }}>
      <CalendarDays size={22} aria-hidden="true" />
      <label>{t.from}<input type="date" value={from} onChange={event => setFrom(event.target.value)} /></label>
      <label>{t.to}<input type="date" value={to} onChange={event => setTo(event.target.value)} /></label>
      <button className="primary" disabled={invalid}>{t.apply}</button>
    </form>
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
          <strong>{t[row.status]}{row.outcome && row.outcome !== row.status && " · " + name(row.outcome)}</strong>
          {row.removal && <span>{t.removal} · {name(row.removal)}</span>}
          <p>{row.detail}</p>
          <small>{t.selected} · {amount(row.selected_bytes)}</small>
          <small>{t.change} · {amount(row.measured_change_bytes)}</small>
          <small>{t.recovery} · {row.recovery === null ? t.unknown : row.recovery ? t.yes : t.no}</small>
        </article>)}
        {limit < stats.records && <button onClick={() => setLimit(limit + 50)}>{t.more}</button>}
      </>}
  </section>;
}
