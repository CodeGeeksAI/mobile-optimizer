import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { ChangeReview } from "./ChangeReview";
import type { Language } from "./i18n";
import type { AppsState } from "./useApps";

export type Removal = { record: string; package: string };
type Result = "restored" | "available" | "uncertain" | "refused";
type Review = Removal & {
  action: "restore-access";
  serial: string;
  user: number;
  preinstalled: boolean;
  version_code: string;
  name: string | null;
  review: string | null;
  outcome: "preview" | Result;
};

const messages = {
  en: {
    checking: "Checking factory app access…",
    unavailable: "Cannot verify the original factory app. Check the phone and primary profile.",
    profile: "Primary profile (user 0)", version: "Version code",
    consequence: "Restore access to the factory app. Deleted data stays lost.",
    confirm: "Restore app access", working: "Restoring app access…", close: "Close",
    restored: "App access verified. Deleted data stays lost.",
    available: "App already available. Nothing was changed.",
    uncertain: "Cannot verify access. Check Apps and Activity before trying again.",
    refused: "Android refused to restore access. Check the phone.",
  },
  it: {
    checking: "Verifica dell’accesso all’app di fabbrica…",
    unavailable: "Impossibile verificare l’app di fabbrica originale. Controlla il telefono e il profilo principale.",
    profile: "Profilo principale (utente 0)", version: "Codice versione",
    consequence: "Ripristini l’accesso all’app di fabbrica. I dati eliminati restano persi.",
    confirm: "Ripristina accesso all’app", working: "Ripristino dell’accesso…", close: "Chiudi",
    restored: "Accesso all’app verificato. I dati eliminati restano persi.",
    available: "App già disponibile. Nessuna modifica.",
    uncertain: "Impossibile verificare l’accesso. Controlla App e Attività prima di riprovare.",
    refused: "Android ha rifiutato il ripristino dell’accesso. Controlla il telefono.",
  },
};

type Props = {
  target: Removal;
  serial: string;
  phoneName: string;
  language: Language;
  apps: AppsState;
  close: () => void;
  refresh: () => void;
};

export function AppRestore({ target, serial, phoneName, language, apps, close, refresh }: Props) {
  const t = messages[language];
  const [preview, setPreview] = useState<Review>();
  const [result, setResult] = useState<Result | "unavailable">();
  const { record } = target;

  function matches(report: Review) {
    return report.serial === serial && report.record === record && report.user === 0 &&
      report.package === target.package && report.preinstalled && report.action === "restore-access";
  }

  useEffect(() => {
    let current = true;
    invoke<Review>("review_app_restore", { serial, record }).then(report => {
      if (!current) return;
      if (!matches(report)) throw new Error();
      if (report.outcome === "available") {
        setResult("available");
        apps.refreshAfterRestore();
      } else if (report.outcome === "preview" && report.review) setPreview(report);
      else throw new Error();
    }).catch(() => { if (current) setResult("unavailable"); });
    return () => { current = false; };
  }, [serial, record, target.package]);

  async function confirm(review: string) {
    apps.setChanging(true);
    let outcome: Result = "uncertain";
    try {
      const row = await invoke<Review>("confirm_app_restore", { serial, record, review });
      if (matches(row) && row.review === review && row.outcome !== "preview") outcome = row.outcome;
    } catch {
      // A lost response after approval cannot prove the app is unchanged.
    }
    setResult(outcome);
    apps.refreshAfterRestore();
    refresh();
  }

  if (result) return <div className="surface-card">
    <p role={result === "available" || result === "restored" ? "status" : "alert"}>{t[result]}</p>
    <button onClick={close}>{t.close}</button>
  </div>;
  if (!preview?.review || !matches(preview)) return <p role="status">{t.checking}</p>;
  const token = preview.review;
  return <ChangeReview language={language} from={phoneName + " · " + t.profile}
    consequence={t.consequence} action={apps.changing ? t.working : t.confirm}
    disabled={apps.changing || apps.status === "reading"} confirm={() => void confirm(token)}
    edit={close} cancel={close}>
    <strong>{preview.name && <><bdi>{preview.name}</bdi> · </>}<bdi>{preview.package}</bdi></strong>
    <small>{t.version} · {preview.version_code}</small>
  </ChangeReview>;
}
