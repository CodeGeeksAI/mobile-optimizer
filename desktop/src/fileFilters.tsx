import { invoke } from "@tauri-apps/api/core";
import { CalendarDays, ChevronDown, FileText, HardDrive, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { size, type Language } from "./i18n";
import type { PhoneFile } from "./useFileScan";
import "./fileFilters.css";

const labels = {
  en: {
    from: "From date", to: "Through date", basis: "Date basis", date: "Date used", exclude: "Exclude month", excludeYear: "Exclude year",
    dateError: "Check the date range. The first day must precede or equal the last.",
    dateWarning: "A file date cannot prove when a message was received. Timestamps use local time.",
    photoCriteria: "How photos are identified", imageEvidence: "Image evidence", review: "Set uncertain images aside", browseImages: "Browse all images",
    photoNote: "Photos use JPEG, HEIC, HEIF or DNG with camera or chat evidence. Elsewhere both a camera filename and capture metadata are required. No visual content is recognized.",
    photoEvidence: {
      "camera-name": "Camera folder and camera filename", "camera-capture": "Camera folder and capture metadata",
      "chat-folder": "Chat image folder and photo format", "chat-name": "WhatsApp media folder and app filename",
      "capture-name": "Capture metadata and camera filename", "screen-folder": "Screenshots folder",
      "screen-hint": "Screenshot hint outside a Screenshots collection", unknown: "Insufficient evidence of photo origin",
    },
    undated: "Files without a reliable date", ambiguous: "Uncertain dates or classification",
    bases: { auto: "By file type", capture: "Capture", acquisition: "Acquisition", "app-file": "App file",
      download: "Download", modified: "Modified", filename: "Filename" },
    evidence: { capture: "Capture metadata", acquisition: "Acquisition metadata", modified: "Modified",
      "download-record": "Download record", "app-modified": "App file modification",
      "capture-filename": "Capture from filename", "app-file-filename": "App filename",
      "acquisition-filename": "Acquisition from filename", filename: "Filename",
      "invalid-filename": "Invalid or ambiguous filename date", missing: "Date unavailable" },
    results: "Show", all: "All matches", latest: "Most recent", count: "How many", dates: "Dates", sizes: "File size", anyDate: "Any date",
    largest: "Largest files", filters: "Filters", source: "Source", category: "Category", any: "Any",
    name: "File name", exact: "Exact name", min: "Min. size", max: "Max. size", unit: "Size unit",
    extensions: "File extensions", breakdown: "Totals by extension", within: "Within previous results",
    invalidExtension: "Enter final extensions separated by commas, such as pdf, zip.",
    relax: { source: "Any source", size: "Any size", name: "Any name", date: "Any date", format: "Any extension", category: "Any category" },
    alternatives: "Try a different filter",
    apply: "Apply filters", clear: "Clear filters", active: "Active filters",
    error: "Could not apply the filters. Check the size range and try again.",
    uncertain: "Uncertain classification", more: "Show more", atLeast: "at least",
    atMost: "at most", sources: {
      camera: "Camera", screenshots: "Screenshots", "screen-recordings": "Screen recordings",
      whatsapp: "WhatsApp", "whatsapp-business": "WhatsApp Business", telegram: "Telegram",
      downloads: "Downloads", shared: "Shared storage",
    }, categories: {
      photo: "Identifiable photos", "chat-photo": "Chat photos", media: "All media", "photo-or-screenshot": "Photos and screenshots",
      image: "Images", "camera-photo": "Camera photos", screenshot: "Screenshots",
      "screen-recording": "Screen recordings", video: "Videos", "messaging-media": "Messaging media",
      download: "Downloads", document: "Documents", audio: "Audio", apk: "APK installers",
      archive: "Archives", other: "Other",
    },
  },
  it: {
    from: "Dal giorno", to: "Al giorno", basis: "Criterio data", date: "Data usata", exclude: "Escludi mese", excludeYear: "Escludi anno",
    dateError: "Controlla le date. La prima deve precedere o coincidere con l’ultima.",
    dateWarning: "La data del file non prova quando è arrivato il messaggio. Gli orari sono locali.",
    photoCriteria: "Come identifichiamo le foto", imageEvidence: "Indizi sull’immagine", review: "Separa le immagini incerte", browseImages: "Sfoglia tutte le immagini",
    photoNote: "Le foto sono JPEG, HEIC, HEIF o DNG riconducibili alla fotocamera o alle chat. Altrove servono sia un nome da fotocamera sia i metadati dello scatto. Il contenuto visivo non viene analizzato.",
    photoEvidence: {
      "camera-name": "Cartella e nome da fotocamera", "camera-capture": "Cartella della fotocamera e metadati dello scatto",
      "chat-folder": "Cartella immagini della chat e formato fotografico", "chat-name": "Cartella multimediale e nome di WhatsApp",
      "capture-name": "Metadati dello scatto e nome da fotocamera", "screen-folder": "Cartella degli screenshot",
      "screen-hint": "Possibile screenshot fuori dalle cartelle di acquisizione", unknown: "Origine fotografica incerta",
    },
    undated: "File senza data certa", ambiguous: "Date o classificazione incerte",
    bases: { auto: "Per tipo di file", capture: "Scatto o ripresa", acquisition: "Acquisizione", "app-file": "File dell’app",
      download: "Download", modified: "Modifica", filename: "Nome file" },
    evidence: { capture: "Metadati dello scatto o della ripresa", acquisition: "Metadati di acquisizione", modified: "Modifica",
      "download-record": "Registro dei download", "app-modified": "Modifica del file dell’app",
      "capture-filename": "Scatto o ripresa dal nome", "app-file-filename": "Nome file dell’app",
      "acquisition-filename": "Acquisizione dal nome", filename: "Nome file",
      "invalid-filename": "Data nel nome non valida o ambigua", missing: "Data non disponibile" },
    results: "Mostra", all: "Tutti i risultati", latest: "Più recenti", count: "Quanti", dates: "Date", sizes: "Dimensioni", anyDate: "Qualsiasi data",
    largest: "File più grandi", filters: "Filtri", source: "Origine", category: "Categoria", any: "Qualsiasi",
    name: "Nome file", exact: "Nome esatto", min: "Dimensione min.", max: "Dimensione max.", unit: "Unità di misura",
    extensions: "Estensioni file", breakdown: "Totali per estensione", within: "Fra i risultati precedenti",
    invalidExtension: "Inserisci le estensioni finali separate da virgole, ad esempio pdf, zip.",
    relax: { source: "Qualsiasi origine", size: "Qualsiasi dimensione", name: "Qualsiasi nome", date: "Qualsiasi data", format: "Qualsiasi estensione", category: "Qualsiasi categoria" },
    alternatives: "Prova un altro filtro",
    apply: "Applica filtri", clear: "Azzera filtri", active: "Filtri attivi",
    error: "Impossibile applicare i filtri. Controlla l’intervallo di dimensioni e riprova.",
    uncertain: "Classificazione incerta", more: "Mostra altro", atLeast: "almeno",
    atMost: "al massimo", sources: {
      camera: "Fotocamera", screenshots: "Screenshot", "screen-recordings": "Registrazioni schermo",
      whatsapp: "WhatsApp", "whatsapp-business": "WhatsApp Business", telegram: "Telegram",
      downloads: "Download", shared: "Memoria condivisa",
    }, categories: {
      photo: "Foto identificabili", "chat-photo": "Foto delle chat", media: "Tutti i media", "photo-or-screenshot": "Foto e screenshot",
      image: "Immagini", "camera-photo": "Foto della fotocamera", screenshot: "Screenshot",
      "screen-recording": "Registrazioni schermo", video: "Video", "messaging-media": "Media delle chat",
      download: "Download", document: "Documenti", audio: "Audio", apk: "Installer APK",
      archive: "Archivi", other: "Altro",
    },
  },
};

type Source = keyof typeof labels.en.sources;
type Category = keyof typeof labels.en.categories;
type DateBasis = keyof typeof labels.en.bases;

function explain(file: PhoneFile, language: Language) {
  const sources = labels[language].evidence;
  if (!file.date) return "";
  const { day, source } = file.date;
  return [day, sources[source as keyof typeof sources] ?? sources.missing]
    .filter(Boolean).join(" · ");
}

export type Criteria = {
  date_from: string | null;
  date_to: string | null;
  date_basis: DateBasis;
  exclude_month?: number | null;
  exclude_year?: number | null;
  largest?: number | null;
  latest?: number | null;
  source: Source | null;
  category: Category | null;
  extensions?: string[];
  review_media?: boolean;
  name: string;
  exact_name: boolean;
  min_bytes: number | null;
  max_bytes: number | null;
};
const units = { B: 1, MB: 1024 ** 2, GB: 1024 ** 3 };
type Alternative = { relax: "source" | "size" | "date" | "name" | "category" | "format"; count: number; criteria: Criteria };
type FormatTotals = Record<string, { count: number; bytes: number }>;
const empty = { order: "", count: "", from: "", to: "", basis: "auto", exclude: "", excludeYear: "", source: "", category: "", extensions: "", name: "", exact: false, min: "", max: "", unit: "MB" };
const noFiles: PhoneFile[] = [];

function parseExtensions(text: string) {
  const values = text.trim().split(/[,\s]+/);
  if (!text.trim()) return [];
  if (values.some(value => !/^\.?[\p{L}\p{N}_][\p{L}\p{N}_+-]{0,254}$/u.test(value))) return null;
  return [...new Set(values.map(value => value.replace(/^\./, "").toLowerCase()))];
}

function bytes(value: string, unit: keyof typeof units, round: (bytes: number) => number) {
  if (value === "") return null;
  const number = Number(value);
  if (number < 0 || (unit === "B" && !Number.isInteger(number))) return NaN;
  return round(number * units[unit]);
}

export function useFileFilters(serial: string, files: PhoneFile[], scanning: boolean, onEdit?: () => void) {
  const [draft, setDraft] = useState(empty);
  const [openEditor, open] = useState(0);
  const [applied, setApplied] = useState<Criteria>();
  const [within, setWithin] = useState<PhoneFile[]>();
  const [invalid, setInvalid] = useState(false);
  const [result, setResult] = useState<{
    files: PhoneFile[];
    criteria: Criteria;
    matching: PhoneFile[];
    comparisonMax?: number;
    formats?: FormatTotals;
    bytes?: number;
    alternatives?: Alternative[];
    uncertain: PhoneFile[];
    failed?: boolean;
  }>();

  function apply(event: FormEvent) {
    event.preventDefault();
    const unit = draft.unit as keyof typeof units;
    const min = bytes(draft.min, unit, Math.ceil), max = bytes(draft.max, unit, Math.floor);
    const wrongSize = (value: number | null) => value !== null && (!Number.isSafeInteger(value) || value < 0);
    const extensions = parseExtensions(draft.extensions);
    const invalid = wrongSize(min) || wrongSize(max) || (min !== null && max !== null && min > max);
    setInvalid(invalid);
    if (!extensions || invalid || (draft.from && draft.to && draft.from > draft.to)) return;
    onEdit?.();
    if (!within && !draft.order && !draft.from && !draft.to && !draft.exclude && !draft.excludeYear && draft.basis === "auto" && !draft.source && !draft.category && !extensions.length && !draft.name && min === null && max === null) {
      setApplied(undefined);
      return;
    }
    setApplied({
      largest: draft.order === "largest" ? Number(draft.count) : null,
      latest: draft.order === "latest" ? Number(draft.count) : null,
      source: draft.source ? draft.source as Source : null,
      category: draft.category ? draft.category as Category : null,
      extensions,
      name: draft.name,
      exact_name: draft.exact,
      date_from: draft.from || null,
      date_to: draft.to || null,
      date_basis: draft.basis as DateBasis,
      exclude_year: draft.excludeYear ? Number(draft.excludeYear) : null,
      exclude_month: draft.exclude ? Number(draft.exclude) : null,
      min_bytes: min,
      max_bytes: max,
    });
  }

  function clear() {
    onEdit?.();
    setDraft(empty);
    setApplied(undefined);
    setWithin(undefined);
    setInvalid(false);
  }

  // Prepare an assistant result off-screen. Commit only after the scan,
  // filter and any proposed selection have all succeeded.
  async function prepare(criteria: Criteria, scope?: PhoneFile[], snapshot = files) {
    // Intersect before ranking. A file outside the frozen results can never
    // take a place vacated by a new filter, including a manual adjustment.
    const candidates = scope ?? snapshot;
    const result = await invoke<{
      serial: string; matching: string[]; uncertain: string[];
      comparison_max_bytes?: number;
      bytes: number; alternatives?: Alternative[];
      dates: Record<string, PhoneFile["date"]>; formats?: FormatTotals;
    }>("filter_files", { serial, criteria, files: candidates });
    if (result.serial !== serial) throw new Error("invalid_filter_result");
    const matches = new Set(result.matching);
    const byId = new Map(candidates.map(file => [file.id, file]));
    const possible = new Set(result.uncertain);
    function annotate(file?: PhoneFile) {
      if (!file) throw new Error("invalid_filter_result");
      const date = result.dates?.[file.id];
      return date ? { ...file, date } : file;
    }
    return {
      files: snapshot, criteria, formats: result.formats, bytes: result.bytes, alternatives: result.alternatives,
      comparisonMax: result.comparison_max_bytes,
      matching: result.matching.map(id => annotate(byId.get(id))),
      uncertain: candidates.filter(file => possible.has(file.id) && !matches.has(file.id)).map(annotate),
    };
  }

  function edit(criteria: Partial<Criteria>) {
    setDraft(draftFor(criteria));
    setInvalid(false);
    open(n => n + 1);
  }

  function draftFor(criteria: Partial<Criteria>) {
    return {
      order: criteria.latest ? "latest" : criteria.largest ? "largest" : "",
      count: (criteria.latest ?? criteria.largest)?.toString() ?? "",
      source: criteria.source ?? "", category: criteria.category ?? "",
      extensions: criteria.extensions?.join(", ") ?? "",
      name: criteria.name ?? "", exact: criteria.exact_name ?? false,
      from: criteria.date_from ?? "", to: criteria.date_to ?? "",
      excludeYear: criteria.exclude_year?.toString() ?? "",
      basis: criteria.date_basis ?? "auto", exclude: criteria.exclude_month?.toString() ?? "",
      min: criteria.min_bytes?.toString() ?? "", max: criteria.max_bytes?.toString() ?? "",
      unit: criteria.min_bytes != null || criteria.max_bytes != null ? "B" : "MB",
    };
  }

  function show(criteria?: Criteria, prepared?: typeof result, scope?: PhoneFile[]) {
    if (!criteria) return clear();
    if (!prepared) onEdit?.();
    const updated = draftFor(criteria);
    setInvalid(false);
    if (prepared) setResult(prepared);
    setWithin(scope);
    setDraft(updated);
    setApplied(criteria);
    return updated;
  }

  useEffect(() => {
    // A later batch can change the ranking. Only rank the final snapshot.
    if (!applied || !files.length || (scanning && (applied.largest || applied.latest))) return;
    if (result?.criteria === applied && result.files === files) return;
    let stale = false;
    const timer = window.setTimeout(async () => {
      try {
        const next = await prepare(applied, within);
        if (!stale) setResult(next);
      } catch {
        if (!stale) setResult({ files, criteria: applied, matching: noFiles, uncertain: noFiles, failed: true });
      }
    }, scanning ? 100 : 0);
    return () => { stale = true; window.clearTimeout(timer); };
  }, [applied, files, serial, scanning, within]);

  const matches = applied && result?.criteria === applied ? result : undefined;
  return {
    draft, setDraft, apply, clear, applied, show, edit, openEditor, prepare, within, result: matches,
    matching: applied ? matches?.matching ?? noFiles : files,
    formats: matches?.formats,
    uncertain: matches?.uncertain ?? noFiles,
    pending: Boolean(applied && files.length && matches?.files !== files),
    failed: Boolean(matches?.failed),
    invalid,
  };
}

export function filterSummary(applied: Partial<Criteria>, language: Language, within?: number) {
  const t = labels[language];
  const month = new Intl.DateTimeFormat(language, { month: "long" });
  return [
    within !== undefined && [t.within, within.toLocaleString(language)].join(" · "),
    applied.date_basis && applied.date_basis !== "auto" && t.bases[applied.date_basis],
    (applied.date_from || applied.date_to) && [applied.date_from ?? "…", "–", applied.date_to ?? "…"].join(" "),
    applied.exclude_year && [t.excludeYear, applied.exclude_year].join(" · "),
    applied.exclude_month && [t.exclude, month.format(new Date(2024, applied.exclude_month - 1, 1))].join(" · "),
    applied.source && t.sources[applied.source],
    applied.category && t.categories[applied.category],
    applied.review_media && t.review,
    applied.extensions?.map(value => "." + value).join(", "),
    applied.largest && [t.largest, applied.largest].join(" · "),
    applied.latest && [t.latest, applied.latest].join(" · "),
    applied.name && (applied.exact_name ? `${t.exact} “${applied.name}”` : `“${applied.name}”`),
    applied.min_bytes != null && `${t.atLeast} ${applied.min_bytes.toLocaleString(language)} B`,
    applied.max_bytes != null && `${t.atMost} ${applied.max_bytes.toLocaleString(language)} B`,
  ].filter(Boolean);
}

export function FileFilters({ filters, language, completed }: {
  completed?: boolean;
  filters: ReturnType<typeof useFileFilters>;
  language: Language;
}) {
  const t = labels[language];
  const { applied, draft, setDraft, apply, clear, failed, invalid, uncertain } = filters;
  const [limit, setLimit] = useState(12);
  const editor = useRef<HTMLDetailsElement>(null);
  const [section, setSection] = useState<"name" | "dates" | "sizes">();
  useEffect(() => {
    if (editor.current) editor.current.open = false;
    setSection(undefined);
    setLimit(12);
  }, [applied]);
  useEffect(() => {
    if (editor.current && filters.openEditor) editor.current.open = true;
  }, [filters.openEditor]);
  function update<Key extends keyof typeof empty>(key: Key, value: (typeof empty)[Key]) {
    setDraft(previous => ({ ...previous, [key]: value }));
  }
  const month = new Intl.DateTimeFormat(language, { month: "long" });
  const months = Array.from({ length: 12 }, (_, i) => month.format(new Date(2024, i, 1)));
  const dated = applied && (applied.date_from || applied.date_to || applied.exclude_month || applied.exclude_year || applied.date_basis !== "auto");
  const messagingPossible = applied && (applied.date_basis === "app-file" ||
    (!applied.source || ["whatsapp", "whatsapp-business", "telegram"].includes(applied.source)) &&
    !["camera-photo", "screenshot", "screen-recording", "download"].includes(applied.category ?? ""));
  const summary = applied && filterSummary(applied, language, filters.within?.length);
  const sections = [
    { id: "name", title: t.name, icon: FileText, used: !!draft.name },
    { id: "dates", title: t.dates, icon: CalendarDays, used: !!(draft.from || draft.to || draft.exclude || draft.excludeYear || draft.basis !== "auto") },
    { id: "sizes", title: t.sizes, icon: HardDrive, used: !!(draft.min || draft.max) },
  ] as const;

  return <section className="file-filters">
    <details ref={editor} className="filter-editor">
      <summary>
        <span><SlidersHorizontal size={15} />{t.filters}<ChevronDown size={14} /></span>
        {summary && <span className="filter-chips" aria-label={t.active}>
          {summary.map((text, index) => <small key={index}>{text}</small>)}
        </span>}
      </summary>
      <form autoComplete="off" onSubmit={apply}>
        <div className="filter-fields">
          <label>{t.category}<select value={draft.category} onChange={event => update("category", event.target.value)}>
            <option value="">{t.any}</option>
            {Object.entries(t.categories).map(([id, title]) => <option key={id} value={id}>{title}</option>)}
          </select></label>
          <label>{t.source}<select value={draft.source} onChange={event => update("source", event.target.value)}>
            <option value="">{t.any}</option>
            {Object.entries(t.sources).map(([id, title]) => <option key={id} value={id}>{title}</option>)}
          </select></label>
          <label>{t.extensions}<input placeholder="pdf, zip, gpx" value={draft.extensions}
            onChange={event => update("extensions", event.target.value)} /></label>
          <label>{t.results}<select value={draft.order} onChange={event =>
            setDraft({ ...draft, order: event.target.value, count: draft.count || "5" })}>
            <option value="">{t.all}</option>
            <option value="latest">{t.latest}</option>
            <option value="largest">{t.largest}</option>
          </select></label>
          {draft.order && <label className="filter-count">{t.count}<input type="number" min="1" max="9999" step="1" required
            value={draft.count} onChange={event => update("count", event.target.value)} /></label>}
        </div>
        <div className="filter-options">
          {sections.map(({ id, title, icon: Icon, used }) =>
            <button type="button" key={id} aria-expanded={section === id} data-used={used}
              onClick={() => setSection(section === id ? undefined : id)}>
              <Icon size={15} />{title}
            </button>)}
          <button type="submit" className="primary">{t.apply}</button>
        </div>
        <div className="filter-fields" hidden={section !== "name"}>
          <label>{t.name}<input value={draft.name} onChange={event => update("name", event.target.value)} /></label>
          <label className="file-exact"><input type="checkbox" checked={draft.exact}
            onChange={event => update("exact", event.target.checked)} />{t.exact}</label>
        </div>
        <div className="filter-fields" hidden={section !== "sizes"} onInvalidCapture={() => setSection("sizes")}>
          <label>{t.min}<input type="number" min="0" step={draft.unit === "B" ? "1" : "any"} value={draft.min}
            onChange={event => update("min", event.target.value)} /></label>
          <label>{t.max}<input type="number" min="0" step={draft.unit === "B" ? "1" : "any"} value={draft.max}
            onChange={event => update("max", event.target.value)} /></label>
          <label>{t.unit}<select value={draft.unit} onChange={event => update("unit", event.target.value)}>
            {Object.keys(units).map(unit => <option key={unit}>{unit}</option>)}
          </select></label>
        </div>
        <div className="filter-fields" hidden={section !== "dates"} onInvalidCapture={() => setSection("dates")}>
          {(["from", "to"] as const).map(key =>
            <label key={key}>{t[key]}<span className="filter-date">
              <input type="date" aria-label={t[key]} value={draft[key]} onChange={event => update(key, event.target.value)} />
              {!draft[key] && <span aria-hidden="true">{t.anyDate}</span>}
            </span></label>)}
          <label>{t.basis}<select value={draft.basis} onChange={event => update("basis", event.target.value)}>
            {Object.entries(t.bases).map(([id, title]) => <option key={id} value={id}>{title}</option>)}
          </select></label>
          <label>{t.excludeYear}<input type="number" min="1" max="9999" step="1" value={draft.excludeYear}
            onChange={event => update("excludeYear", event.target.value)} /></label>
          <label>{t.exclude}<select value={draft.exclude} onChange={event => update("exclude", event.target.value)}>
            <option value="">—</option>
            {months.map((label, index) => <option key={label} value={index + 1}>{label}</option>)}
          </select></label>
        </div>
      </form>
    </details>
    {applied && <button className="filter-clear" type="button" onClick={clear} aria-label={t.clear} title={t.clear}><X size={15} />{t.clear}</button>}
    {draft.from && draft.to && draft.from > draft.to && <small role="alert">{t.dateError}</small>}
    {!parseExtensions(draft.extensions) && <small role="alert">{t.invalidExtension}</small>}
    {dated && messagingPossible && <small>{t.dateWarning}</small>}
    {applied && (applied.review_media || ["photo", "camera-photo", "chat-photo", "photo-or-screenshot", "image", "media", "screenshot"].includes(applied.category ?? "")) &&
      <details className="file-uncertain"><summary>{t.photoCriteria}</summary><small>{t.photoNote}</small></details>}
    {(failed || invalid) && <p role="alert">{t.error}</p>}
    {filters.formats && !filters.pending && Object.keys(filters.formats).length > 1 &&
      <details className="file-uncertain">
        <summary>{t.breakdown}</summary>
        <ul>{Object.entries(filters.formats).map(([suffix, group]) =>
          <li key={suffix}>.{suffix} · {group.count.toLocaleString(language)} · {size(group.bytes, language)}</li>)}</ul>
      </details>}
    {completed && !filters.pending && !failed && filters.result?.alternatives?.length ?
      <div className="filter-options">
        <small>{t.alternatives}</small>
        {filters.result.alternatives.map(({ relax, criteria, count }) =>
          <button key={relax} onClick={() => filters.show(criteria, undefined, filters.within)}>
            {t.relax[relax]} ({count.toLocaleString(language)})
          </button>)}
      </div> : null}
    {uncertain.length > 0 && <details className="file-uncertain">
      <summary>{applied?.latest && uncertain.every(file => !file.date?.day) ? t.undated : dated || applied?.latest ? t.ambiguous : t.uncertain} ({uncertain.length.toLocaleString(language)})</summary>
      <ul>{uncertain.slice(0, limit).map(file => <li key={file.id}>{file.path} {explain(file, language)}
        {file.photo_evidence && <> · {t.photoEvidence[file.photo_evidence as keyof typeof t.photoEvidence]}</>}
      </li>)}</ul>
      {uncertain.some(file => file.uncertain?.includes("photo")) &&
        <button onClick={() => filters.show({ category: "image", source: null, name: "", exact_name: false,
          min_bytes: null, max_bytes: null, date_basis: "auto", date_from: null, date_to: null })}>{t.browseImages}</button>}
      {limit < uncertain.length && <button onClick={() => setLimit(limit + 12)}>{t.more}</button>}
    </details>}
  </section>;
}

export function FileOrigin({ file, language }: { file: PhoneFile; language: Language }) {
  const t = labels[language];
  return <>
    {file.photo_evidence && <div><dt>{t.imageEvidence}</dt><dd>{t.photoEvidence[file.photo_evidence as keyof typeof t.photoEvidence]}</dd></div>}
    {file.date && <div><dt>{t.date}</dt><dd>{explain(file, language)}</dd></div>}
    {file.origin && <div><dt>{t.source}</dt><dd>{t.sources[file.origin as Source] ?? file.origin}</dd></div>}
    {!!file.categories?.length && <div><dt>{t.category}</dt><dd>{file.categories.map(category =>
      t.categories[category as Category] ?? category).join(" · ")}</dd></div>}
    {!!file.uncertain?.length && <div><dt>{t.uncertain}</dt><dd>{file.uncertain.map(category =>
      t.categories[category as Category] ?? category).join(" · ")}</dd></div>}
  </>;
}
