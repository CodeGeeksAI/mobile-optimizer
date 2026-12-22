import { invoke } from "@tauri-apps/api/core";
import { Target } from "lucide-react";
import { createContext, useContext, useRef, useState, type ReactNode } from "react";
import { goalAmount, targetBytes } from "./StorageGoal";
import type { PhoneFile } from "./useFileScan";
import { size, type Language } from "./i18n";
import { ObservedSpace, SpaceStep, type Progress } from "./SpaceStep";
import "./spacePlan.css";

export type Action = "copy" | "move" | "trash" | "trim-caches" | "thumbnail-cache" | "uninstall";
type Source = "all" | "file" | "cleanup" | "app";
type Choice = { id: string; action: Action };
type Item = {
  id: string; kind: "file" | "cleanup" | "app" | "cache" | "thumbnails";
  file?: PhoneFile; package?: string; name?: string; group?: string;
  estimated_bytes: number | null; bytes: number | null; actions: Action[];
  blocked?: boolean; action?: Action;
};

export interface SpacePlan extends Progress {
  serial: string; plan_id: string; cleanup_id?: string; measured_at: string;
  target_bytes: number; estimated_bytes: number; shortfall_bytes: number;
  exclude_photos: boolean; excluded: string[];
  coverage: Record<"files" | "cleanup" | "apps", "partial" | "complete" | "unavailable">;
  candidates: Item[]; selected: (Item & Choice)[];
  source: Source; page: number; pages: number;
}

const labels = {
  en: {
    title: "Plan to free space", close: "Overview", start: "Measure options", reuse: "Use phone analysis",
    target: "Space target (GB)", photos: "Keep photos", invalid: "Enter a positive amount in GB.",
    protected: "Images, unclassified files and app removals are excluded to protect possible originals.",
    intro: "Choose individual files, cleanup actions and apps. Each change needs a separate review.",
    running: "Applying this step…", interrupted: "Step not verified. Check Activity and review again before continuing.",
    pending: "Estimate for remaining choices",
    measuring: "Preparing estimates…", failed: "Plan unavailable. Check this phone and try again.",
    estimate: "Estimated recovery", gap: "Remaining", reached: "This estimate covers the target.",
    included: "Included", excluded: "Excluded", kept: "Protected by an exclusion", source: "Show",
    all: "All sources", file: "Files", cleanup: "Cleanup", app: "Installed apps",
    move: "Move", trash: "Computer trash", copy: "Copy", uninstall: "Uninstall",
    "trim-caches": "Clear app caches", "thumbnail-cache": "Clear generated previews",
    partial: "Partial", complete: "Complete", unavailable: "Unavailable", unknown: "Unknown",
    assumptions: "Internal storage only. App and cache sizes are cached estimates. Copies and unknown sizes add nothing. Cache counts once.",
    next: "Next", previous: "Previous", reset: "Discard plan", none: "No further options in this view.",
  },
  it: {
    title: "Piano per liberare spazio", close: "Panoramica", start: "Misura le opzioni", reuse: "Usa analisi del telefono",
    target: "Obiettivo di spazio (GB)", photos: "Conserva le foto", invalid: "Inserisci un valore positivo in GB.",
    protected: "Per proteggere eventuali originali sono esclusi immagini, file non classificati e rimozione delle app.",
    intro: "Scegli singoli file, interventi di pulizia e app. Ogni modifica richiede una verifica separata.",
    running: "Esecuzione del passaggio…", interrupted: "Passaggio non verificato. Controlla Attività e ripeti la verifica prima di proseguire.",
    pending: "Stima per le scelte rimanenti",
    measuring: "Preparazione delle stime…", failed: "Piano non disponibile. Controlla il telefono e riprova.",
    estimate: "Recupero stimato", gap: "Mancano", reached: "La stima copre l’obiettivo.",
    included: "Inclusi", excluded: "Esclusi", kept: "Protetto da un’esclusione", source: "Mostra",
    all: "Tutte le origini", file: "File", cleanup: "Pulizia", app: "App installate",
    move: "Sposta", trash: "Cestino del computer", copy: "Copia", uninstall: "Disinstalla",
    "trim-caches": "Svuota cache delle app", "thumbnail-cache": "Elimina anteprime generate",
    partial: "Parziale", complete: "Completa", unavailable: "Non disponibile", unknown: "Sconosciuta",
    assumptions: "Solo memoria interna. Le dimensioni di app e cache sono stime memorizzate. Copie e valori ignoti non contribuiscono. La cache conta una volta sola.",
    next: "Avanti", previous: "Indietro", reset: "Scarta piano", none: "Nessun’altra opzione in questa vista.",
  },
};

type Draft = Pick<SpacePlan, "target_bytes" | "exclude_photos" | "source" | "page"> & {
  plan_id?: string; selected: Choice[];
};

function usePlanner(serial?: string, analysisSpace?: string, changed?: () => void) {
  const [visible, show] = useState(false);
  const [plan, setPlan] = useState<SpacePlan>();
  const [amount, setAmount] = useState("10");
  const [photos, setPhotos] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [applying, setApplying] = useState(false);
  const [interrupted, setInterrupted] = useState(false);
  const revision = useRef(0);
  const exclusions = useRef(new Set<string>());
  const pending = useRef<Draft | undefined>(undefined);

  function draft(): Draft {
    return {
      plan_id: plan?.plan_id ?? analysisSpace,
      target_bytes: targetBytes(amount), exclude_photos: photos,
      source: plan?.source ?? "all", page: plan?.page ?? 0,
      selected: plan?.selected.map(({ id, action }) => ({ id, action })) ?? [],
    };
  }

  async function update(change: Partial<Draft> = {}, approval?: { review: string; allowMedia: boolean }) {
    if (!serial) return;
    const token = ++revision.current;
    const edit = { ...draft(), ...pending.current, ...change, excluded: [...exclusions.current] };
    pending.current = edit;
    setBusy(true);
    setApplying(!!approval);
    if (approval) setInterrupted(false);
    setFailed(false);
    try {
      const result = approval
        ? await invoke<SpacePlan>("apply_space_step", { serial, edit, ...approval })
        : await invoke<SpacePlan>("space_plan", { serial, edit });
      if (revision.current !== token) return;
      if (result.serial !== serial || !result.plan_id || result.exclude_photos !== edit.exclude_photos ||
          result.target_bytes !== edit.target_bytes || (edit.plan_id && edit.plan_id !== result.plan_id)) {
        throw new Error("invalid_report");
      }
      // Exclusions can arrive from another tab during a scan. Reuse this
      // measurement and apply them before publishing any selectable rows.
      if (exclusions.current.size !== edit.excluded.length) {
        void update({ plan_id: result.plan_id });
        return;
      }
      setPlan(result);
    } catch {
      if (approval && revision.current === token) {
        setInterrupted(true);
        void update();
      } else if (revision.current === token) setFailed(true);
    } finally {
      if (approval) changed?.();
      if (revision.current === token) {
        setApplying(false);
        setBusy(false);
        pending.current = undefined;
      }
    }
  }

  function open(target?: number, excludePhotos = false, planId?: string) {
    show(true);
    if (!target || busy) return;
    const keep = photos || excludePhotos;
    setAmount(goalAmount(target));
    setPhotos(keep);
    return update({ target_bytes: target, exclude_photos: keep, plan_id: plan?.plan_id ?? planId ?? analysisSpace });
  }

  // A file set aside in Files or Cleanup stays out of this phone's goal.
  function exclude(id: string) {
    if (exclusions.current.has(id)) return;
    exclusions.current.add(id);
    if (plan && !pending.current) void update();
  }

  function discard() {
    revision.current++;
    pending.current = undefined;
    setBusy(false);
    setFailed(false);
    setInterrupted(false);
    setPlan(undefined);
  }

  return { visible, open, close: () => show(false), discard, amount, setAmount, photos, setPhotos,
    busy, failed, plan, update, exclude, revision, analysisSpace, applying, interrupted, draft, choices: draft().selected };
}

const SpaceContext = createContext<ReturnType<typeof usePlanner> | undefined>(undefined);
export const useSpacePlan = () => useContext(SpaceContext);

type Props = { serial?: string; analysisSpace?: string; changed?: () => void; children: ReactNode };
export function SpaceProvider(props: Props) {
  return <PhonePlan key={props.serial} {...props} />;
}
function PhonePlan({ serial, analysisSpace, changed, children }: Props) {
  return <SpaceContext.Provider value={usePlanner(serial, analysisSpace, changed)}>{children}</SpaceContext.Provider>;
}

export function SpaceButton({ language, disabled }: { language: Language; disabled?: boolean }) {
  const space = useSpacePlan();
  return space && <button onClick={() => space.open()} disabled={disabled}>
    <Target size={17} />{labels[language].title}
  </button>;
}

export function SpacePlanner({ language }: { language: Language }) {
  const state = useSpacePlan()!;
  const { amount, photos, plan, busy, failed, update, choices } = state;
  const t = labels[language];
  const target = targetBytes(amount);
  const current = plan && !failed && plan.target_bytes === target && plan.exclude_photos === photos;
  const showSize = (value: number | null) => value === null ? t.unknown : size(value, language);
  function item(row: Item) {
    const name = row.file?.path ?? (row.package ? [row.name, row.package].filter(Boolean).join(" · ") :
      row.kind === "cache" ? t["trim-caches"] : t["thumbnail-cache"]);
    return <li key={row.id}>
      <span>{name}
        <small>{row.blocked ? t.kept : row.kind === "app" ? t.app : row.kind === "file" ? t.file : t.cleanup}</small>
      </span>
      <strong>{showSize(row.estimated_bytes)}</strong>
      <select aria-label={name} disabled={busy || row.blocked} value={row.action ?? ""} onChange={event => {
        const action = event.target.value as Action;
        const selected = choices.filter(choice => choice.id !== row.id);
        if (action) selected.push({ id: row.id, action });
        void update({ selected });
      }}>
        <option value="">{t.excluded}</option>
        {row.actions.map(action => <option key={action} value={action}>{t[action]}</option>)}
      </select>
    </li>;
  }
  return <section className="space-plan surface-card" aria-label={t.title}>
    <header><h2>{t.title}</h2><button onClick={state.close}>{t.close}</button></header>
    <p>{t.intro}</p>
    <div className="space-controls">
      <label>{t.target} <input inputMode="decimal" value={amount} onChange={event => {
        const value = event.target.value;
        state.setAmount(value);
        if (plan && targetBytes(value)) void update({ target_bytes: targetBytes(value) });
      }} disabled={state.applying || (busy && !plan)} /></label>
      <label><input type="checkbox" checked={photos} disabled={busy} onChange={event => {
        state.setPhotos(event.target.checked);
        if (plan && target) void update({ exclude_photos: event.target.checked });
      }} /> {t.photos}</label>
      {(!plan || failed) && <button className="primary" disabled={!target || busy}
        onClick={() => update()}>{state.analysisSpace && !plan ? t.reuse : t.start}</button>}
      {plan && <button disabled={busy} onClick={state.discard}>{t.reset}</button>}
    </div>
    {photos && <small>{t.protected}</small>}
    {!target && <p role="alert">{t.invalid}</p>}
    {busy && <p role="status">{state.applying ? t.running : t.measuring}</p>}
    {state.interrupted && <p role="alert">{t.interrupted}</p>}
    {failed && <p role="alert">{t.failed}</p>}
    {current && <>
    <ObservedSpace language={language} plan={plan} names={t} />
    {plan.outcomes?.length ? <strong>{t.pending} · {size(plan.estimated_bytes, language)}</strong> :
    <div aria-live="polite">
      <strong>{t.estimate} · {size(plan.estimated_bytes, language)} / {size(plan.target_bytes, language)}</strong>
      <progress aria-label={t.estimate} max={plan.target_bytes} value={plan.estimated_bytes} />
      <p>{plan.shortfall_bytes ? t.gap + " · " + size(plan.shortfall_bytes, language) : t.reached}</p>
    </div>}
    <small>{t.file} · {t[plan.coverage.files]} / {t.cleanup} · {t[plan.coverage.cleanup]} / {t.app} · {t[plan.coverage.apps]}
      {" · "}<time dateTime={plan.measured_at}>{new Date(plan.measured_at).toLocaleString(language)}</time></small>
    <small>{t.assumptions}</small>
    {!busy && plan.next_action && <SpaceStep key={state.revision.current} plan={plan} language={language}
      name={t[plan.next_action]} edit={{ ...state.draft(), excluded: plan.excluded }}
      apply={approval => void update({}, approval)} />}
    <h3>{t.included} ({plan.selected.length})</h3>
    <ul>{plan.selected.map(item)}</ul>
    <header><h3>{t.excluded}</h3>
      <label>{t.source} <select value={plan.source} disabled={busy}
        onChange={event => update({ source: event.target.value as Source, page: 0 })}>
        {(["all", "file", "cleanup", "app"] as const).map(key => <option key={key} value={key}>{t[key]}</option>)}
      </select></label>
    </header>
    {!plan.candidates.length && <small>{t.none}</small>}
    <ul>{plan.candidates.map(item)}</ul>
    {(plan.pages > 1 || plan.page > 0) && <div className="space-controls">
      <button disabled={!plan.page || busy} onClick={() => update({ page: plan.page - 1 })}>{t.previous}</button>
      <span>{plan.page + 1} / {plan.pages}</span>
      <button disabled={plan.page + 1 >= plan.pages || busy} onClick={() => update({ page: plan.page + 1 })}>{t.next}</button>
    </div>}</>}
  </section>;
}
