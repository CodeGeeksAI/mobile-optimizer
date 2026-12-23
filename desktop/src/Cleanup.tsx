import type { MaintenanceProposal } from "./Maintenance";
import { useAnalysisRunning } from "./ChangeReview";
import { useEffect, useId, useRef, useState } from "react";
import { ArrowLeft, ChevronDown, ChevronRight, Files, Folder, Image, Layers, RefreshCw } from "lucide-react";
import { Optimization, OptimizationOutcome } from "./Optimization";
import { fileCount, labels, type Language } from "./i18n";
import { storageCount, StorageSize } from "./storageDisplay";
import { readCleanupGroup, type CleanupGroup, type CleanupItem, type CleanupPlan, type CleanupState } from "./cleanupReport";
import { TechnicalButton, TechnicalOutcome, TechnicalReview, type TechnicalResult } from "./TechnicalReview";
import { CleanupFiles } from "./CleanupFiles";
import { TemporaryFiles } from "./TemporaryFiles";
import { RemovalOutcome, type RemovalResult } from "./RemovalOutcome";
import { useSelection } from "./useSelection";
import "./cleanup.css";

const copy = {
  en: {
    title: "Cleanup", back: "Storage report", refresh: "Scan again",
    loading: "Looking for cleanup groups…", failed: "Unable to read cleanup results. Check the connection and scan again.",
    complete: "Shared storage scanned", partial: "Partial scan of shared storage. Some files could not be read.",
    unavailable: "Shared storage could not be read.", estimate: "Estimate", items: "Items",
    regenerable: "Regenerable items", review: "Files to review", personal: "Personal content", folders: "Folder organization",
    media: "Contains media", noMedia: "No media identified", more: "Show more", reading: "Reading items…",
    cache: "Android provides a single estimate across apps, without individual files. Actual savings can vary.",
    folderGap: "Android could not list all empty folders.", largest: "Largest first",
    loaded: (n: number, total: number) => `${n} of ${fileCount(total, "en")} loaded`,
    loadAll: (total: number) => `Load all ${total} files`,
    personalWarning: "Some files may be the only copy. Inspect them before choosing anything.",
  },
  it: {
    title: "Pulizia", back: "Report dello spazio", refresh: "Ripeti scansione",
    loading: "Ricerca dei gruppi di pulizia…", failed: "Impossibile leggere i risultati. Controlla la connessione e ripeti la scansione.",
    complete: "Memoria condivisa analizzata", partial: "Scansione parziale della memoria condivisa. Alcuni file non sono leggibili.",
    unavailable: "Impossibile leggere la memoria condivisa.", estimate: "Stima", items: "Elementi",
    regenerable: "Elementi rigenerabili", review: "File da esaminare", personal: "Contenuti personali", folders: "Organizzazione delle cartelle",
    media: "Contiene file multimediali", noMedia: "Nessun file multimediale identificato", more: "Mostra altri", reading: "Lettura degli elementi…",
    cache: "Android fornisce una stima complessiva per tutte le app, senza un elenco dei file. Lo spazio recuperabile può variare.",
    folderGap: "Android non ha potuto elencare tutte le cartelle vuote.", largest: "Dal più grande",
    loaded: (n: number, total: number) => `${n} file ${n === 1 ? "caricato" : "caricati"} su ${total}`,
    loadAll: (total: number) => `Carica tutti i ${total} file`,
    personalWarning: "Alcuni file potrebbero essere l’unica copia. Controllali prima di scegliere.",
  },
};

const italian: Record<string, [string, string]> = {
  "temp-files": ["File temporanei", "Residui di download e modifiche interrotti."],
  "thumbnail-cache": ["Miniature", "La galleria ricrea le anteprime quando servono."],
  "gallery-bin": ["Cestino della galleria", "File già spostati nel cestino della galleria."],
  "samsung-gallery-bin": ["Cestino di Galleria Samsung", "File spostati nel cestino di Galleria Samsung."],
  "app-installers": ["Pacchetti di installazione", "File usati per installare app. Controlla se servono ancora."],
  "whatsapp-sent": ["File inviati con WhatsApp", "WhatsApp conserva una copia dei file inviati. L’originale potrebbe non esserci più."],
  "app-caches": ["Cache delle app", "Le app ricreano la cache quando serve. Il primo avvio può essere più lento."],
  "empty-folders": ["Cartelle vuote", "Rimuoverle riordina le cartelle senza liberare spazio."],
};

function describe(group: CleanupGroup, language: Language) {
  if (language === "it" && group.id === "thumbnail-cache" && group.handling !== "regenerable") {
    return ["Possibili miniature", "Alcuni nomi non corrispondono alle anteprime generate. Controlla ogni file."];
  }
  return (language === "it" && italian[group.id]) || [group.title, group.note];
}

type Request = Extract<MaintenanceProposal, { action: "cleanup" }>;
type GroupProps = {
  request?: Request;
  plan: CleanupPlan; group: CleanupGroup; language: Language; phoneName?: string;
  onRemoval: (result: RemovalResult) => void; onRescan: () => void;
  applying: boolean; onApplying: (active: boolean) => void;
};

function GroupItems({ plan, group, language, phoneName, applying, onApplying, onRemoval, onRescan, open }: GroupProps & { open: boolean }) {
  const t = copy[language];
  const marks = useSelection(plan.serial);
  const [limit, setLimit] = useState(50);
  const [items, setItems] = useState<CleanupItem[]>([]);
  const [failed, setFailed] = useState(false);
  const total = group.count ?? 0;
  const loading = items.length < Math.min(limit, total);
  useEffect(() => {
    if (!open || !loading) return;
    let current = true;
    readCleanupGroup(plan, group.id, limit).then(result => {
      if (!current) return;
      if (result.serial !== plan.serial || result.group.id !== group.id ||
        result.items.length !== Math.min(limit, group.count ?? 0)) {
        setFailed(true);
        return;
      }
      setItems(result.items);
    }, () => { if (current) setFailed(true); });
    return () => { current = false; };
  }, [plan, group, limit, open, loading]);

  // Keep the marks and exclusions across collapse, but drop previews and approvals.
  if (!open) return null;
  const temporary = group.id === "temp-files" && group.action === "delete-files" &&
    group.handling === "review" && !group.contains_media;
  const list = <div className="cleanup-items">
    {group.action === "delete-files" && <div className="cleanup-load">
      <small>{t.loaded(items.length, total)} · {t.largest}</small>
      {group.handling === "review" && !loading && items.length < total && <>
        <button disabled={applying || marks.busy} onClick={() => setLimit(limit + 50)}>{t.more}</button>
        {items.length + 50 < total && <button disabled={applying || marks.busy}
          onClick={() => setLimit(total)}>{t.loadAll(total)}</button>}
      </>}
    </div>}
    {group.handling === "review" || group.handling === "personal"
      ? <CleanupFiles archiveOnly={temporary} loading={loading} {...{ plan, group, language, phoneName, items, marks, applying, onApplying, onRemoval, onRescan }} />
      : <ul className="cleanup-list">{items.map(item => <li key={item.path}>
          <span>{item.path}</span><StorageSize bytes={item.size} language={language} />
        </li>)}</ul>}
    {failed ? <p role="alert">{t.failed}</p> : loading ? <p role="status">{t.reading}</p> :
      group.handling !== "review" && items.length < (group.count ?? 0) && <button disabled={applying} onClick={() => setLimit(limit + 50)}>{t.more}</button>}
  </div>;
  return temporary ? <TemporaryFiles {...{ plan, group, language, phoneName, items, marks, applying, onApplying, onRemoval, onRescan }}
    loading={loading} failed={failed}>{list}</TemporaryFiles> : list;
}

const icons = { regenerable: Layers, review: Files, personal: Image, folders: Folder };

function GroupRow({ request, group, plan, language, phoneName, maximum, review, applying, onApplying, onRemoval, onRescan }: GroupProps & {
  maximum: number; review: () => void;
}) {
  const t = copy[language];
  const [title, note] = describe(group, language);
  const id = useId();
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (request?.group !== group.id) return;
    setOpen(!!group.count || group.action === "trim-caches");
    toggle.current?.focus();
  }, [request, group]);
  const Icon = icons[group.handling];
  const Chevron = open ? ChevronDown : ChevronRight;
  const measured = group.action === "delete-files";
  const cache = group.action === "trim-caches";

  return <div className="cleanup-group">
    <button ref={toggle} aria-expanded={open} aria-label={title} aria-describedby={id + "-summary " + id + "-size " + id + "-note"}
      disabled={applying || (!cache && !group.count)} onClick={() => setOpen(!open)}>
      <Icon aria-hidden="true" size={20} />
      <span>{title}
        <small id={id + "-summary"}>{group.count !== null && <>{t.items} · {storageCount(group.count, language)}</>}
          {measured && <> · {group.contains_media ? t.media : t.noMedia}</>}
          {cache && t.estimate}
        </small>
      </span>
      <span className="cleanup-comparison" aria-hidden="true">
        {measured && maximum > 0 && <span style={{ width: ((group.bytes ?? 0) / maximum * 100) + "%" }} />}
      </span>
      <span className="cleanup-size" id={id + "-size"}>
        {group.bytes === null ? labels[language].unknown : <StorageSize bytes={group.bytes} language={language} />}
      </span>
      {cache || group.count ? <Chevron aria-hidden="true" size={17} /> : <span />}
    </button>
    <p id={id + "-note"}>{note}</p>
    {group.action === "remove-folders" && group.coverage !== "complete" && <p>{t.folderGap}</p>}
    {open && !!group.count && !group.contains_media && (
      (group.handling === "regenerable" && group.id === "thumbnail-cache") ||
      (group.handling === "folders" && group.id === "empty-folders")
    ) && <TechnicalButton language={language} open={review} />}
    {cache ? open && <>
      <p>{t.cache}</p>
      <Optimization action="trim-caches" language={language} />
    </> : !!group.count &&
      <GroupItems {...{ plan, group, language, phoneName, applying, onApplying, onRemoval, onRescan, open }} />}
  </div>;
}

export function Cleanup({ state, language, phoneName, back, request, onChanged }: {
  onChanged?: () => void;
  request?: Request;
  state: CleanupState; language: Language; phoneName?: string; back: () => void;
}) {
  const { plan, status, measure } = state;
  const analyzing = useAnalysisRunning();
  const [running, setRunning] = useState<string>();
  const [chosen, setChosen] = useState<CleanupGroup>();
  const [fileOutcome, setFileOutcome] = useState<RemovalResult>();
  const [outcome, setOutcome] = useState<TechnicalResult | null>();
  function rescan() {
    onChanged?.();
    state.invalidate();
    void measure();
  }
  function removed(result: RemovalResult) {
    setOutcome(undefined);
    setFileOutcome(result);
    rescan();
  }
  useEffect(() => {
    if (request) setChosen(undefined);
  }, [request]);
  if (chosen && plan?.groups.includes(chosen)) {
    return <div className="storage"><section className="storage-card">
      <TechnicalReview {...{ plan, language, phoneName }} group={chosen} cancel={() => setChosen(undefined)}
        complete={result => {
          rescan();
          setFileOutcome(undefined);
          setChosen(undefined);
          setOutcome(result ?? null);
        }} />
    </section></div>;
  }
  const t = copy[language];
  const measured = plan?.groups.filter(group => group.action === "delete-files") ?? [];
  const maximum = Math.max(0, ...measured.map(group => group.bytes ?? 0));
  return <div className="storage">
    <header className="storage-header">
      <h2>{t.title}</h2>
      <div className="storage-actions">
        <button disabled={!!running} onClick={back}><ArrowLeft size={17} aria-hidden="true" />{t.back}</button>
        <button disabled={analyzing || !!running || status === "loading"} onClick={() => { setOutcome(undefined); setFileOutcome(undefined); void measure(); }}><RefreshCw size={17} aria-hidden="true" />{t.refresh}</button>
      </div>
    </header>
    <OptimizationOutcome action="trim-caches" language={language} />
    {fileOutcome !== undefined && <RemovalOutcome language={language} result={fileOutcome} close={() => setFileOutcome(undefined)} />}
    {outcome !== undefined && <TechnicalOutcome result={outcome} language={language} />}
    {status === "loading" && <p role="status">{t.loading}</p>}
    {status === "failed" && <p role="alert">{t.failed}</p>}
    {plan && <>
      <p>{t[plan.coverage]} · <time dateTime={plan.measured_at}>{new Date(plan.measured_at).toLocaleString(language)}</time></p>
      {(["regenerable", "review", "personal", "folders"] as const).map(handling => {
        const groups = plan.groups.filter(g => g.handling === handling);
        return groups.length > 0 && <section className={"storage-card cleanup-section " + handling} key={handling}>
          <h3>{t[handling]}</h3>
          {handling === "personal" && <p>{t.personalWarning}</p>}
          {groups.map(group => <div key={plan.plan_id + group.id} inert={!!running && running !== group.id}>
            <GroupRow request={request} review={() => setChosen(group)} {...{ group, language, phoneName, plan, maximum }}
              onRemoval={removed} onRescan={rescan} applying={running === group.id} onApplying={active => setRunning(active ? group.id : undefined)} />
          </div>)}
        </section>;
      })}
    </>}
  </div>;
}
