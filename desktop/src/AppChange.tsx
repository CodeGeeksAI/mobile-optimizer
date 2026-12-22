import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { ChangeReview } from "./ChangeReview";
import { labels, size, type Language } from "./i18n";
import type { AppEntry } from "./useApps";

type Action = "uninstall" | "clear-data";
type Failure = "uncertain" | "refused";
export type ChangeResult = {
  action: Action;
  outcome: "removed" | "cleared" | Failure;
};
type Change = Pick<AppEntry, "package" | "name" | "preinstalled" | "status"> & {
  user: 0;
  serial: string;
  version_code: string;
  review: string;
  action: Action;
  outcome: "preview" | ChangeResult["outcome"];
  data_bytes: number | null;
  cache_bytes: number | null;
};

const messages = {
  en: {
    review: "Review removal", checking: "Checking app…", working: "Removing app…",
    reviewReset: "Review data reset", resetting: "Resetting app…",
    estimates: "Android estimates", data: "Data", cache: "Cache",
    reset: "The app stays installed. Reset permanently deletes local accounts, settings, offline content and cache. This cannot be undone.",
    clear: "Reset app and delete all local data",
    cleared: "Android reported a successful reset. Deleted data cannot be recovered. Size estimates may take a day to update.",
    resetFailure: {
      refused: "Android refused the reset. Check the phone before trying again.",
      uncertain: "Reset could not be verified. Check the app and Activity before trying again.",
    },
    unavailable: "Cannot review this app. Refresh the list and check the primary profile and protections.",
    profile: "Primary profile (user 0)", version: "Version code",
    factory: "This profile loses access and all local app data. Restoring access to the factory copy cannot recover deleted data.",
    uninstall: "Uninstall for this profile. All local app data will be permanently deleted, even if you reinstall.",
    untested: "Removal has not been tested. Check dependencies first.",
    remove: "Remove access and delete data", delete: "Uninstall app and delete data",
    removed: "Removal verified for the primary profile. Deleted app data cannot be recovered.",
    refused: "Android refused removal. Check the phone before trying again.",
    uncertain: "Removal could not be verified. Check the app and Activity before trying again.",
  },
  it: {
    review: "Esamina rimozione", checking: "Verifica dell’app…", working: "Rimozione in corso…",
    reviewReset: "Esamina azzeramento dati", resetting: "Azzeramento in corso…",
    estimates: "Stime di Android", data: "Dati", cache: "Cache",
    reset: "L’app resta installata. L’azzeramento elimina definitivamente account locali, impostazioni, contenuti offline e cache. Non puoi annullarlo.",
    clear: "Azzera l’app ed elimina tutti i dati locali",
    cleared: "Android ha confermato l’azzeramento. I dati eliminati non sono recuperabili. Le stime potrebbero aggiornarsi tra un giorno.",
    resetFailure: {
      refused: "Android ha rifiutato l’azzeramento. Verifica sul telefono prima di riprovare.",
      uncertain: "Impossibile verificare l’azzeramento. Controlla l’app e le attività prima di riprovare.",
    },
    unavailable: "Anteprima non disponibile. Aggiorna l’elenco e verifica il profilo principale e le protezioni.",
    profile: "Profilo principale (utente 0)", version: "Codice versione",
    factory: "L’app resta sul telefono come copia di fabbrica. Il profilo perderà l’accesso e i dati locali. Ripristinare l’accesso non recupera i dati eliminati.",
    uninstall: "L’app verrà disinstallata per questo profilo. I dati locali andranno persi definitivamente, anche se la reinstalli.",
    untested: "Rimozione non testata. Verifica prima le dipendenze.",
    remove: "Rimuovi accesso ed elimina dati", delete: "Disinstalla app ed elimina dati",
    removed: "Rimozione verificata per il profilo principale. I dati eliminati non sono recuperabili.",
    refused: "Android ha rifiutato la rimozione. Verifica sul telefono prima di riprovare.",
    uncertain: "Impossibile verificare la rimozione. Controlla l’app e le attività prima di riprovare.",
  },
};

export function AppChangeResult({ result, language }: { result: ChangeResult; language: Language }) {
  const t = messages[language];
  const { action, outcome } = result;
  if (outcome === "removed" || outcome === "cleared") return <p role="status">{t[outcome]}</p>;
  return <p role="alert">{action === "clear-data" ? t.resetFailure[outcome] : t[outcome]}</p>;
}

type Props = {
  serial: string;
  phoneName: string;
  packageName: string;
  initial?: Action;
  language: Language;
  onStart: () => void;
  onFinish: (result: ChangeResult) => void;
  onCancel: () => void;
};

export function AppChange({ serial, phoneName, packageName, initial, language, onStart, onFinish, onCancel }: Props) {
  const t = messages[language];
  const [preview, setPreview] = useState<Change>();
  const [phase, setPhase] = useState<"idle" | "checking" | "working" | "failed">("idle");
  const target = { serial, package: packageName };

  async function review(action: Action) {
    setPhase("checking");
    try {
      const command = action === "clear-data" ? "review_app_reset" : "review_app_removal";
      const row = await invoke<Change>(command, target);
      if (row.serial !== serial || row.package !== packageName || row.user !== 0 || row.action !== action ||
          row.outcome !== "preview" || !row.review || row.status === "protected") throw new Error();
      setPreview(row);
      setPhase("idle");
    } catch {
      setPhase("failed");
    }
  }

  const opened = useRef(false);
  useEffect(() => {
    if (initial && !opened.current) {
      opened.current = true;
      void review(initial);
    }
  }, [initial]);

  async function apply(row: Change) {
    setPhase("working");
    onStart();
    let outcome: ChangeResult["outcome"] = "uncertain";
    try {
      const command = row.action === "clear-data" ? "confirm_app_reset" : "confirm_app_removal";
      const result = await invoke<Change>(command, { ...target, review: row.review });
      if (result.serial === serial && result.package === packageName && result.review === row.review &&
          result.user === 0 && result.action === row.action && result.outcome !== "preview") outcome = result.outcome;
    } catch {
      // A lost response after approval does not prove that the app is unchanged.
    }
    setPreview(undefined);
    setPhase("idle");
    onFinish({ action: row.action, outcome });
  }

  if (initial && !preview) return <div className="app-actions">
    {phase === "failed" ? <p role="alert">{t.unavailable}</p> : <small role="status">{t.checking}</small>}
    <button onClick={onCancel}>{labels[language].apps}</button>
  </div>;
  if (!preview || preview.package !== packageName || preview.serial !== serial) return <div className="app-actions">
    <button disabled={phase === "checking"} onClick={() => void review("uninstall")}>{t.review}</button>
    <button disabled={phase === "checking"} onClick={() => void review("clear-data")}>{t.reviewReset}</button>
    {phase === "checking" && <small role="status">{t.checking}</small>}
    {phase === "failed" && <p role="alert">{t.unavailable}</p>}
  </div>;

  return <AppChangeSummary preview={preview} language={language} phoneName={phoneName}
    busy={phase === "working"} confirm={() => void apply(preview)}
    edit={initial ? onCancel : () => setPreview(undefined)} cancel={() => { setPreview(undefined); onCancel(); }} />;
}

export function AppChangeSummary({ preview, language, phoneName, busy, confirm, edit, cancel }: {
  preview: Change; language: Language; phoneName: string; busy: boolean;
  confirm: () => void; edit: () => void; cancel: () => void;
}) {
  const t = messages[language];
  const reset = preview.action === "clear-data";
  const consequence = reset ? t.reset : preview.preinstalled ? t.factory : t.uninstall;
  const action = reset ? t.clear : preview.preinstalled ? t.remove : t.delete;
  const bytes = (value: number | null) => value == null ? labels[language].unknown : size(value, language);
  return <ChangeReview language={language} from={phoneName + " · " + t.profile}
    danger consequence={consequence}
    action={busy ? (reset ? t.resetting : t.working) : action}
    confirm={confirm} disabled={busy} edit={edit} cancel={cancel}>
    <strong>{preview.name && <><bdi>{preview.name}</bdi> · </>}<bdi>{preview.package}</bdi></strong>
    <small>{t.version} · {preview.version_code}</small>
    {reset && <small>{t.estimates} · {t.data} {bytes(preview.data_bytes)} · {t.cache} {bytes(preview.cache_bytes)}</small>}
    {!reset && preview.preinstalled && preview.status !== "tested" && <p role="alert">{t.untested}</p>}
  </ChangeReview>;
}
