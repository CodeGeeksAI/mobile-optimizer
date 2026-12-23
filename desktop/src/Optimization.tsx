import { Brush, Layers, Gauge, Timer } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { animationCopy, AnimationValues, speeds, type Scales, type Speed } from "./Animations";
import { ChangeReview } from "./ChangeReview";
import { labels, size, type Language } from "./i18n";

export type OptimizationRequest =
  | { action: "trim-caches" | "kill-background" | "compile" }
  | { action: "animations"; scale: Speed }
  | { action: "restore-animations"; record: string };
export type OptimizationAction = OptimizationRequest["action"];
type Scope = { serial: string; action: OptimizationAction; review: string; scale?: Speed; record?: string };
type Preview = Scope & { status: "preview"; current?: Scales; target?: Scales; estimate_bytes: number | null };
type Reading = {
  animations?: Scales;
  free_bytes: number | null;
  measured_at: string | null;
  available_ram_bytes: number | null;
  cpu_percent: number | null;
  cores: number | null;
  temperature_c: number | null;
};
export type OptimizationResult = Scope & {
  status: "complete" | "partial" | "refused" | "uncertain";
  before: Reading;
  after: Reading;
  measured_change_bytes: number | null;
};

type State = {
  serial: string;
  phoneName: string;
  running?: OptimizationAction;
  latest?: OptimizationAction;
  results: Partial<Record<OptimizationAction, OptimizationResult | null>>;
  apply: (preview: Preview) => Promise<void>;
};

const Context = createContext<State | undefined>(undefined);
export const useOptimization = () => useContext(Context);

// Keep the running operation and its result across views, never the approval.
export function OptimizationProvider({ serial, phoneName, language = "en", changed, children }: {
  serial?: string; language?: Language; phoneName: string; changed: (action: OptimizationAction) => void; children: ReactNode;
}) {
  const [results, setResults] = useState<State["results"]>({});
  const [latest, setLatest] = useState<OptimizationAction>();
  const [running, setRunning] = useState<OptimizationAction>();
  const busy = useRef(false);

  async function apply({ serial: target, action, review, scale, record }: Preview) {
    if (!serial || serial !== target || busy.current) return;
    busy.current = true;
    setLatest(action);
    setRunning(action);
    let result: OptimizationResult | null = null;
    try {
      const option = action === "animations" ? { scale } : action === "restore-animations" ? { record } : {};
      const row = await invoke<OptimizationResult>("apply_optimization", { serial, action, review, ...option });
      if (row.serial === serial && row.action === action && row.review === review && row.before && row.after) {
        result = row;
      }
    } catch {
      // The command may have run before the bridge lost the reply. Never retry.
    }
    setResults(previous => {
      const updated = { ...previous, [action]: result };
      if (action === "restore-animations") delete updated.animations;
      if (action === "animations") delete updated["restore-animations"];
      return updated;
    });
    busy.current = false;
    setRunning(undefined);
    changed(action);
  }

  return <Context.Provider value={serial ? { serial, phoneName, results, latest, running, apply } : undefined}>
    {running === "compile" && <div role="status" className="compile-progress">
      {actions[language].compile.running}
      <progress aria-label={actions[language].compile.confirm} />
    </div>}
    {children}
  </Context.Provider>;
}

const icons = { "trim-caches": Brush, "kill-background": Layers, compile: Gauge, animations: Timer };

export const compilation = {
  en: {
    complete: "Android finished the request. It may have skipped some apps.",
    refused: "Android could not complete compilation.",
    uncertain: "Compilation unconfirmed. Android may have optimized some apps. No need to run it again just to check.",
    partial: "Android reported compilation failures. Some apps may have changed.",
  },
  it: {
    complete: "Android ha completato la richiesta. Potrebbe aver saltato alcune app.",
    refused: "Android non ha completato la ricompilazione.",
    uncertain: "Esito non verificato. Android potrebbe aver già ottimizzato alcune app. Non occorre ripetere la ricompilazione per controllare.",
    partial: "Android ha segnalato errori di compilazione. Alcune app potrebbero essere state ricompilate.",
  },
};

const actions = {
  en: {
    ...animationCopy.en,
    "kill-background": {
      review: "Review background apps", confirm: "Close cached background apps",
      loading: "Preparing review…", running: "Closing cached apps and checking memory…",
      effect: "Android leaves active services running. Any extra memory is temporary. Apps may start more slowly next time. This cannot be undone.",
      complete: "Android completed the background app request.", refused: "Android refused to close cached apps.",
      uncertain: "Closure unconfirmed. Check the phone before trying again.",
    },
    compile: {
      review: "Review app compilation", confirm: "Recompile apps",
      loading: "Preparing review…", running: "App compilation and measurements in progress. Keep the phone connected.",
      effect: "Android uses each app’s usage profile. This may take many minutes and warm the phone. Keep it connected. This cannot be undone.",
      ...compilation.en,
    },
    "trim-caches": {
      review: "Review app caches", confirm: "Clear caches across all apps",
      loading: "Checking app caches…", running: "Clearing caches and measuring space…",
      effect: "Apps may start more slowly while rebuilding caches. This cannot be undone. App reset and gallery thumbnail cleanup are separate actions.",
      estimate: "Android estimate", warning: "This figure may be out of date. Actual savings can vary.",
      complete: "Android completed the cache request.", refused: "Android refused the cache request.",
      uncertain: "Cache result unconfirmed. Check Activity before trying again.",
      observed: "Free space before and after", change: "Change", note: "Other activity can also affect free space.",
    },
  },
  it: {
    ...animationCopy.it,
    "kill-background": {
      review: "Esamina app in background", confirm: "Chiudi le app in cache in background",
      loading: "Preparazione…", running: "Chiusura delle app in cache e verifica della memoria…",
      effect: "I servizi attivi restano in esecuzione. La memoria eventualmente liberata è temporanea. Le app potrebbero riaprirsi più lentamente. L’operazione è irreversibile.",
      complete: "Android ha completato la richiesta di chiusura.", refused: "Android ha rifiutato la chiusura delle app.",
      uncertain: "Chiusura non confermata. Controlla il telefono prima di riprovare.",
    },
    compile: {
      review: "Esamina compilazione app", confirm: "Ricompila app",
      loading: "Preparazione…", running: "Compilazione e misurazioni in corso. Tieni il telefono collegato.",
      effect: "Android usa il profilo di utilizzo di ogni app. L’operazione può richiedere molti minuti e riscaldare il telefono. Tienilo collegato. L’operazione è irreversibile.",
      ...compilation.it,
    },
    "trim-caches": {
      review: "Esamina cache delle app", confirm: "Svuota la cache di tutte le app",
      loading: "Verifica delle cache…", running: "Svuotamento delle cache e misurazione dello spazio…",
      effect: "Le app possono avviarsi più lentamente mentre ricreano la cache. L’operazione è irreversibile. L’azzeramento dei dati e la pulizia delle miniature sono operazioni separate.",
      estimate: "Stima di Android", warning: "La stima può essere datata. Lo spazio recuperabile può variare.",
      complete: "Android ha completato la richiesta di pulizia della cache.", refused: "Android ha rifiutato la pulizia della cache.",
      uncertain: "Esito della pulizia non confermato. Controlla Attività prima di riprovare.",
      observed: "Spazio libero prima e dopo", change: "Variazione", note: "Anche altre attività possono modificare lo spazio libero.",
    },
  },
};

const copy = {
  en: {
    error: "Cannot prepare this review. Check the phone connection and retry.",
    names: { "trim-caches": "App caches", "kill-background": "Background apps", compile: "App compilation", animations: "Animations" },
    comparison: "Compare readings", context: "RAM and CPU readings cannot confirm whether apps were recompiled.",
    before: "Before", after: "After", ram: "Available RAM", cpu: "Overall CPU", cores: "cores",
    temp: "Battery temperature", free: "Free space",
    note: "CPU samples cover two seconds. Differences alone cannot establish a cause.",
  },
  it: {
    error: "Verifica non riuscita. Controlla il collegamento e riprova.",
    names: { "trim-caches": "Cache delle app", "kill-background": "App in background", compile: "Ricompilazione app", animations: "Animazioni" },
    comparison: "Confronta misurazioni", context: "RAM e CPU non indicano se le app sono state ricompilate.",
    before: "Prima", after: "Dopo", ram: "RAM disponibile", cpu: "CPU complessiva", cores: "core",
    temp: "Temperatura batteria", free: "Spazio libero",
    note: "La CPU è misurata per due secondi. Le differenze da sole non dimostrano la causa.",
  },
};

type Props = { language: Language; action: OptimizationAction };

export function OptimizationOutcome({ language, action }: Props) {
  const state = useOptimization();
  const result = state?.results[action];
  const t = actions[language][action];
  if (state?.running === action) return action === "compile" ? null : <p role="status">{t.running}</p>;
  if (result === undefined) return null;
  if (!result) return <p role="alert">{t.uncertain}</p>;
  const amount = (bytes: number | null) => bytes == null ? labels[language].unknown : size(bytes, language);
  const c = copy[language];
  const partial = action === "compile" ? compilation[language].partial : animationCopy[language].partial;
  const message = result.status === "partial" ? partial : t[result.status];
  const role = result.status === "complete" ? "status" : "alert";
  if (action !== "trim-caches") {
    const value = (n: number | null, unit: string) => n == null ? labels[language].unknown : n.toLocaleString(language) + unit;
    const rows = [result.before, result.after];
    const metrics = [
      [c.ram, ...rows.map(row => amount(row.available_ram_bytes))],
      [c.cpu, ...rows.map(row => value(row.cpu_percent, "%") + (row.cores ? " · " + row.cores + " " + c.cores : ""))],
      [c.temp, ...rows.map(row => value(row.temperature_c, " °C"))],
      [c.free, ...rows.map(row => amount(row.free_bytes))],
    ];
    return <div className="performance-outcome" role={role}>
      <strong>{message}</strong>
      {result.before.animations && result.after.animations &&
        <AnimationValues language={language} from={result.before.animations} to={result.after.animations} />}
      {rows.some(row => row.measured_at) && <details>
        <summary>{c.comparison}</summary>
        <table>
          <thead><tr><td />{rows.map((row, i) => <th key={i} scope="col">
            {i ? c.after : c.before}
            {row.measured_at && <time dateTime={row.measured_at}>{new Date(row.measured_at).toLocaleString(language)}</time>}
          </th>)}</tr></thead>
          <tbody>{metrics.map(([label, before, after]) => <tr key={label}>
            <th scope="row">{label}</th><td>{before}</td><td>{after}</td>
          </tr>)}</tbody>
        </table>
        <small>{action === "compile" ? c.context : c.note}</small>
      </details>}
    </div>;
  }
  const cache = actions[language]["trim-caches"];
  return <div role={role}>
    <strong>{message}</strong>
    <p>{cache.observed} · {amount(result.before.free_bytes)} → {amount(result.after.free_bytes)}
      {" · "}{cache.change} · {amount(result.measured_change_bytes)}</p>
    <small>{cache.note}</small>
  </div>;
}

// Cleanup offers one action. Performance shares a single open review across
// all choices so an approval cannot outlive an intervening optimization.
export function Optimization({ language, action, initial, close, measuring = false }: {
  language: Language; action: OptimizationAction | readonly OptimizationAction[];
  initial?: OptimizationRequest; close?: () => void; measuring?: boolean;
}) {
  const state = useOptimization();
  const [loading, setLoading] = useState<OptimizationAction>();
  const [preview, setPreview] = useState<Preview | null>();
  const [scale, setScale] = useState<Speed>(initial?.action === "animations" ? initial.scale : "0.5");
  const choices = typeof action === "string" ? [action] : action;
  const anim = animationCopy[language];
  const opened = useRef(false);

  async function review(request: OptimizationRequest) {
    if (!state || state.running || !choices.includes(request.action)) return;
    const { serial } = state;
    setLoading(request.action);
    try {
      const row = await invoke<Preview>("review_optimization", { serial, ...request });
      if (request.action === "animations" || request.action === "restore-animations") {
        if (!row.current || !row.target || (request.action === "animations"
          ? row.scale !== request.scale : row.record !== request.record)) throw new Error();
      }
      setPreview(row.serial === serial && row.action === request.action && row.review && row.status === "preview" ? row : null);
    } catch {
      setPreview(null);
    }
    setLoading(undefined);
  }

  useEffect(() => {
    if (initial && !opened.current) {
      opened.current = true;
      void review(initial);
    }
  }, [initial]);

  if (!state) return null;
  const { serial, phoneName, running, apply } = state;
  function cancel() {
    setPreview(undefined);
    close?.();
  }
  if (!preview || preview.serial !== serial || !choices.includes(preview.action)) {
    if (action === "restore-animations") return preview === null ? <div role="alert">
      {anim.error} <button onClick={cancel}>{language === "it" ? "Chiudi" : "Close"}</button>
    </div> : <p role="status">{anim["restore-animations"].loading}</p>;
    const busy = measuring || !!loading || !!running;
    const grouped = typeof action !== "string";
    return <>
      {grouped && state.latest && choices.includes(state.latest) && !loading &&
        <OptimizationOutcome language={language} action={state.latest} />}
      <div className={grouped ? "performance-actions" : "storage-actions"}>
        {choices.map(choice => {
          if (choice === "restore-animations") return null;
          const request: OptimizationRequest = choice === "animations" ? { action: choice, scale } : { action: choice };
          const Icon = icons[choice];
          const text = actions[language][choice];
          const label = loading === choice ? text.loading : text.review;
          const button = <button key={choice} aria-label={label} disabled={busy} onClick={() => review(request)}>
            <Icon size={17} aria-hidden="true" />
            {grouped && loading !== choice ? copy[language].names[choice] : label}
          </button>;
          return choice === "animations" ? <div className="performance-speed" key={choice}>
            {button}
            <select aria-label={anim.speed} value={scale} disabled={busy} onChange={event => setScale(event.target.value as Speed)}>
              {speeds.map(speed => <option key={speed} value={speed}>{anim.options[speed]}</option>)}
            </select>
          </div> : button;
        })}
        {preview === null && <p role="alert">{copy[language].error}</p>}
      </div>
    </>;
  }
  return <OptimizationSummary language={language} preview={preview} phoneName={phoneName}
    busy={!!running || measuring} cancel={cancel} confirm={() => {
      cancel();
      void apply(preview);
    }} />;
}

export function OptimizationSummary({ preview, language, phoneName, busy, confirm, edit, cancel }: {
  preview: Preview; language: Language; phoneName: string; busy: boolean;
  confirm: () => void; edit?: () => void; cancel: () => void;
}) {
  const anim = animationCopy[language];
  const t = actions[language][preview.action];
  const cache = actions[language]["trim-caches"];
  const estimate = preview.estimate_bytes == null ? labels[language].unknown : size(preview.estimate_bytes, language);
  const values = preview.current && preview.target &&
    <AnimationValues language={language} from={preview.current} to={preview.target} />;
  const sameDuration = preview.action === "animations" && preview.current && preview.target &&
    (["window_animation_scale", "transition_animation_scale", "animator_duration_scale"] as const)
      .every(key => {
        const value = preview.current?.[key];
        return !!value && Number(value) === Number(preview.target?.[key]);
      });
  if (sameDuration) return <div className="performance-outcome">
    <p role="status">{language === "it" ? "Questa durata è già attiva per tutte le animazioni." :
      "All animations already use this duration."}</p>
    <button onClick={cancel}>{language === "it" ? "Indietro" : "Back"}</button>
  </div>;
  return <ChangeReview language={language} from={phoneName} fromLabel={language === "it" ? "Dispositivo" : "Device"}
    action={preview.scale ? t.confirm + " · " + anim.options[preview.scale] : t.confirm} consequence={t.effect}
    details={preview.action === "animations" && values} edit={values ? cancel : edit}
    disabled={busy} cancel={cancel} confirm={confirm}>
    {preview.action === "restore-animations" && values}
    {preview.action === "trim-caches" && <small>{cache.estimate} · {estimate}. {cache.warning}</small>}
  </ChangeReview>;
}
