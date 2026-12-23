import { useAnalysisRunning } from "./ChangeReview";
import { AppWindow, Boxes, ChevronDown, ChevronRight, RefreshCw, ShieldCheck } from "lucide-react";
import { labels, size, type Language } from "./i18n";
import type { AppEntry, AppSort, AppsState } from "./useApps";
import { AppChange, AppChangeResult } from "./AppChange";
import "./apps.css";

const text = {
  en: {
    title: "Apps on this phone", scan: "List apps", refresh: "Refresh list", reading: "Reading apps…",
    intro: "Compare space and last recorded use in the primary profile. App details stay on this computer.",
    failed: "Unable to list apps. Check USB access and switch to the primary Android profile.",
    estimates: "Android usually updates size estimates daily. Usage history is limited. Missing records cannot establish inactivity.",
    all: "All", unused: "Unused", preinstalled: "Preinstalled", search: "Search by name or package",
    days: "Minimum days since use", invalid: "Enter a whole number of days greater than zero.",
    known: "Recorded use", missing: "Usage unknown", noMatches: "No apps match these filters.",
    installedOnly: "Only apps you installed with a recorded use qualify.",
    sort: "Sort by", total_bytes: "Total size", held: "Data + cache", cache_bytes: "Cache", idle_days: "Longest idle", name: "Name",
    app: "App size", data: "Data", last: "Last recorded use", idle: "Days since use", pkg: "Package",
    installed: "Installed by you", tested: "Removal tested", untested: "Removal untested",
    unclassified: "Unclassified", protected: "Protected",
    warning: "Removal has not been tested. Check dependencies before considering a change.",
    essential: "Android needs this app to work.", family: "This app belongs to a protected system family.",
    keyboard: "This is the active keyboard.", home: "This is the active home screen.",
  },
  it: {
    title: "App sul telefono", scan: "Elenca app", refresh: "Aggiorna elenco", reading: "Lettura app…",
    intro: "Confronta lo spazio e l’ultimo uso registrato nel profilo principale. I dettagli restano su questo computer.",
    failed: "Elenco non disponibile. Controlla l’accesso USB e passa al profilo principale di Android.",
    estimates: "Di solito Android aggiorna le stime dello spazio ogni giorno. Lo storico è limitato. L’assenza di dati non dimostra l’inattività.",
    all: "Tutte", unused: "Inutilizzate", preinstalled: "Preinstallate", search: "Cerca per nome o pacchetto",
    days: "Giorni minimi dall’uso", invalid: "Inserisci un numero intero di giorni maggiore di zero.",
    known: "Uso registrato", missing: "Uso sconosciuto", noMatches: "Nessuna app corrisponde ai filtri.",
    installedOnly: "Il filtro include solo le app installate da te con un uso registrato.",
    sort: "Ordina per", total_bytes: "Spazio totale", held: "Dati + cache", cache_bytes: "Cache", idle_days: "Inattività maggiore", name: "Nome",
    app: "Dimensione app", data: "Dati", last: "Ultimo uso registrato", idle: "Giorni dall’uso", pkg: "Pacchetto",
    installed: "Installata da te", tested: "Rimozione testata", untested: "Rimozione non testata",
    unclassified: "Non classificata", protected: "Protetta",
    warning: "La rimozione non è stata testata. Verifica le dipendenze prima di valutare modifiche.",
    essential: "Android ha bisogno di questa app.", family: "L’app appartiene a una famiglia di sistema protetta.",
    keyboard: "È la tastiera in uso.", home: "È la schermata iniziale in uso.",
  },
};

function metric(row: AppEntry, sort: AppSort) {
  if (sort === "name" || sort === "idle_days") return row.total_bytes;
  if (sort === "held") return row.data_bytes == null || row.cache_bytes == null ? null : row.data_bytes + row.cache_bytes;
  return row[sort];
}

function AppDetails({ row, language }: { row: AppEntry; language: Language }) {
  const t = text[language];
  const unknown = labels[language].unknown;
  const bytes = (value: number | null) => value == null ? unknown : size(value, language);
  return <div className="app-details">
    <strong>{t.pkg} · <bdi>{row.package}</bdi></strong>
    <dl>
      <div><dt>{t.app}</dt><dd>{bytes(row.app_bytes)}</dd></div>
      <div><dt>{t.data}</dt><dd>{bytes(row.data_bytes)}</dd></div>
      <div><dt>{t.cache_bytes}</dt><dd>{bytes(row.cache_bytes)}</dd></div>
      <div><dt>{t.total_bytes}</dt><dd>{bytes(row.total_bytes)}</dd></div>
      <div><dt>{t.last}</dt><dd>{row.last_used ?? unknown}</dd></div>
      <div><dt>{t.idle}</dt><dd>{row.idle_days ?? unknown}</dd></div>
    </dl>
    {row.protection && <p>{t[row.protection]}</p>}
    {row.note && <p>{language === "it" ? row.note_it ?? row.note : row.note}</p>}
    {row.status === "untested" && <p className="app-warning">{t.warning}</p>}
  </div>;
}

export function Apps({ state, language, phoneName }: { state: AppsState; language: Language; phoneName?: string }) {
  const t = text[language];
  const { report, filter, sort, selected, query, days } = state;
  const analyzing = useAnalysisRunning();
  const busy = state.status === "reading" || state.changing;
  const valid = Number.isSafeInteger(Number(days)) && Number(days) > 0;
  const search = query.trim().toLocaleLowerCase(language);
  const number = (row: AppEntry) => (sort === "idle_days" ? row.idle_days : metric(row, sort)) ?? -1;
  const name = (row: AppEntry) => row.name || row.package;
  const rows = (report?.apps ?? []).filter(row => {
    if (filter === "preinstalled" && !row.preinstalled) return false;
    if (filter === "unused" && row.preinstalled) return false;
    return [name(row), row.package].some(value => value.toLocaleLowerCase(language).includes(search));
  }).sort((a, b) => (sort === "name" ? 0 : number(b) - number(a))
    || name(a).localeCompare(name(b), language) || a.package.localeCompare(b.package));
  const known = rows.filter(row => row.idle_days != null && (filter !== "unused" || (valid && row.idle_days >= Number(days))));
  const missing = rows.filter(row => row.idle_days == null);
  const visible = filter === "unused" ? known : known.concat(missing);
  const max = visible.reduce((n, row) => Math.max(n, metric(row, sort) ?? 0), 0);
  const metricLabel = sort === "held" || sort === "cache_bytes" ? t[sort] : t.total_bytes;
  function group(title: string, entries: AppEntry[]) {
    if (!entries.length) return null;
    return <section className="app-group">
      <h4>{title} · {entries.length}</h4>
      {entries.map(row => {
        const open = selected === row.package;
        const Icon = row.protection ? ShieldCheck : row.preinstalled ? Boxes : AppWindow;
        const Chevron = open ? ChevronDown : ChevronRight;
        const amount = metric(row, sort);
        return <div key={row.package}>
          <button type="button" className="app-row" disabled={busy} aria-expanded={open}
            onClick={() => state.setSelected(open ? undefined : row.package)}>
            <Icon size={20} className={row.preinstalled ? "factory" : ""} />
            <span>
              <strong><bdi>{name(row)}</bdi></strong>
              {row.name && <small><bdi>{row.package}</bdi></small>}
              <small>{row.preinstalled ? t.preinstalled + " · " : ""}{t[row.status]}</small>
            </span>
            <span><small>{t.last}</small>{row.last_used?.slice(0, 10) ?? labels[language].unknown}</span>
            <span className="app-size">
              <small>{metricLabel}</small>
              <strong>{amount == null ? labels[language].unknown : size(amount, language)}</strong>
              {amount != null && max > 0 && <progress aria-hidden value={amount} max={max} />}
            </span>
            <Chevron size={16} />
          </button>
          {open && <>
            <AppDetails row={row} language={language} />
            {!row.protection && row.status !== "protected" && state.serial && report?.serial === state.serial &&
              <AppChange serial={state.serial} phoneName={phoneName || state.serial} packageName={row.package}
                language={language} onStart={() => state.setChanging(true)} onFinish={state.changeFinished}
                onCancel={() => state.setSelected(undefined)} />}
          </>}
        </div>;
      })}
    </section>;
  }

  return <section className="surface-card app-inventory">
    <header>
      <h3>{t.title}</h3>
      <button className="primary" disabled={analyzing || busy} onClick={() => void state.scan()}>
        {report ? <RefreshCw size={16} /> : <AppWindow size={16} />}
        {busy ? t.reading : report ? t.refresh : t.scan}
      </button>
    </header>
    {state.change && <AppChangeResult result={state.change} language={language} />}
    {state.status === "failed" && <p role="alert">{t.failed}</p>}
    {!report ? <small>{t.intro}</small> : <>
      <small><time dateTime={report.measured_at}>{new Date(report.measured_at).toLocaleString(language)}</time> · {t.estimates}</small>
      <div className="app-filters">
        {(["all", "unused", "preinstalled"] as const).map(value =>
          <button key={value} disabled={state.changing} aria-pressed={value === filter} onClick={() => {
            state.setFilter(value);
            state.setSelected(undefined);
          }}>{t[value]}</button>)}
        {filter === "unused" && <label>{t.days} <input disabled={state.changing} type="number" min={1} required value={days}
          aria-invalid={!valid} onChange={event => state.setDays(event.target.value)} /></label>}
      </div>
      <div className="app-filters">
        <input disabled={state.changing} type="search" aria-label={t.search} placeholder={t.search} value={query} onChange={event => state.setQuery(event.target.value)} />
        <label>{t.sort} <select disabled={state.changing} value={sort} onChange={event => state.setSort(event.target.value as AppSort)}>
          {(["total_bytes", "held", "cache_bytes", "idle_days", "name"] as const).map(value =>
            <option key={value} value={value}>{t[value]}</option>)}
        </select></label>
      </div>
      {filter === "unused" && <small>{t.installedOnly} {t.missing} · {missing.length}</small>}
      {filter === "unused" && !valid ? <p role="alert">{t.invalid}</p> :
        !visible.length && <p role="status">{t.noMatches}</p>}
      {group(t.known, known)}
      {filter !== "unused" && group(t.missing, missing)}
    </>}
  </section>;
}
