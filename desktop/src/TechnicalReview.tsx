import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { ChangeReview } from "./ChangeReview";
import type { CleanupGroup, CleanupPlan } from "./cleanupReport";
import { labels, size, type Language } from "./i18n";
import { storageCount } from "./storageDisplay";

interface TechnicalScope {
  serial: string;
  plan_id: string;
  group: string;
  count: number;
  bytes: number;
  paths: string[];
  review: string;
}

export interface TechnicalResult extends TechnicalScope {
  status: "complete" | "partial" | "failed";
  removed: number;
  removed_bytes: number;
  remaining: number;
  uncertain: number;
  phone_free_before: number | null;
  phone_free_after: number | null;
  measured_change_bytes: number | null;
}

type Preview = TechnicalScope & { status: "preview" };
type Props = {
  plan: CleanupPlan;
  phoneName?: string;
  group: CleanupGroup;
  language: Language;
  cancel: () => void;
  complete: (result?: TechnicalResult) => void;
};

const copy = {
  en: {
    preview: "Review removal", loading: "Checking the group…", running: "Removing unchanged items…",
    invalid: "Cannot verify this group. Scan again before removing anything.",
    interrupted: "Result unavailable. Check Activity and scan again.",
    folders: "Only folders that are still empty will be removed. This frees no file space.",
    thumbnails: "The gallery rebuilds previews when needed. This may take time.",
    irreversible: "Permanent removal. No recovery copy.",
    remove: "Remove", folderName: "empty folders", thumbnailName: "thumbnails",
    removed: "Removed", remaining: "Remaining", uncertain: "Unconfirmed",
    space: "Free space before and after", retry: "Scan again for updated results.",
  },
  it: {
    preview: "Rivedi rimozione", loading: "Verifica del gruppo…", running: "Rimozione degli elementi invariati…",
    invalid: "Impossibile verificare il gruppo. Ripeti la scansione prima di rimuovere elementi.",
    interrupted: "Esito non disponibile. Controlla Attività e ripeti la scansione.",
    folders: "Saranno rimosse solo le cartelle ancora vuote. Questa operazione non libera spazio.",
    thumbnails: "La galleria ricrea le anteprime quando servono. Potrebbe volerci tempo.",
    irreversible: "Rimozione definitiva senza copia di recupero.",
    remove: "Rimuovi", folderName: "cartelle vuote", thumbnailName: "miniature",
    removed: "Rimossi", remaining: "Rimanenti", uncertain: "Non verificati",
    space: "Spazio libero prima e dopo", retry: "Ripeti la scansione per aggiornare i risultati.",
  },
};

export function TechnicalButton({ language, open }: { language: Language; open: () => void }) {
  return <div className="storage-actions"><button onClick={open}>{copy[language].preview}</button></div>;
}

export function TechnicalReview({ plan, group, language, phoneName = plan.serial, cancel, complete }: Props) {
  const t = copy[language];
  const [preview, setPreview] = useState<Preview>();
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const running = useRef(false);
  const { serial, plan_id: planId } = plan;
  const { id, count, bytes } = group;
  useEffect(() => {
    let current = true;
    setPreview(undefined);
    setFailed(false);
    invoke<Preview>("review_technical_cleanup", { serial, planId, group: id }).then(data => {
      if (!current) return;
      if (data.serial !== serial || data.plan_id !== planId || data.group !== id ||
          data.status !== "preview" || data.count !== count || !count || data.bytes !== bytes ||
          data.paths.length !== count || !data.review) {
        setFailed(true);
        return;
      }
      setPreview(data);
    }, () => { if (current) setFailed(true); });
    return () => { current = false; };
  }, [serial, planId, id, count, bytes]);

  if (!preview || preview.serial !== serial || preview.plan_id !== planId || preview.group !== id) {
    return <>
      {failed ? <p role="alert">{t.invalid}</p> : <p role="status">{t.loading}</p>}
      <button onClick={cancel}>{language === "it" ? "Annulla" : "Cancel"}</button>
    </>;
  }
  const { review } = preview;

  async function confirm() {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      const result = await invoke<TechnicalResult>("apply_technical_cleanup", { serial, planId, group: id, review });
      complete(result.serial === serial && result.group === id && result.plan_id === planId &&
        result.review === review && result.count === count ? result : undefined);
    } catch {
      complete();
    }
  }

  return <TechnicalSummary preview={preview} language={language} phoneName={phoneName} busy={busy}
    confirm={confirm} cancel={cancel} />;
}

export function TechnicalSummary({ preview, language, phoneName, busy, confirm, edit, cancel }: {
  preview: Preview; language: Language; phoneName: string; busy: boolean;
  confirm: () => void; edit?: () => void; cancel: () => void;
}) {
  const t = copy[language];
  const id = preview.group;
  const folders = id === "empty-folders";
  const single = preview.count === 1;
  const itemName = single
    ? (folders ? (language === "it" ? "cartella vuota" : "empty folder") : (language === "it" ? "miniatura" : "thumbnail"))
    : (folders ? t.folderName : t.thumbnailName);
  const action = [t.remove, storageCount(preview.count, language), itemName].join(" ");
  return <ChangeReview language={language} danger from={folders ? phoneName : phoneName + " · " + size(preview.bytes, language)}
    consequence={(folders ? t.folders : t.thumbnails) + " " + t.irreversible}
    action={action} confirm={confirm} disabled={busy} edit={edit} cancel={cancel}
    details={<div className="cleanup-paths">{preview.paths.map(path => <small key={path}>{path}</small>)}</div>}>
    {busy && <p role="status">{t.running}</p>}
  </ChangeReview>;
}

export function TechnicalOutcome({ result, language }: { result: TechnicalResult | null; language: Language }) {
  const t = copy[language];
  if (!result) return <p role="alert">{t.interrupted}</p>;
  const space = (value: number | null) => value === null ? labels[language].unknown : size(value, language);
  return <section className="storage-card" role={result.status === "complete" ? "status" : "alert"}>
    <h3>{result.group === "empty-folders" ? t.folderName : t.thumbnailName}</h3>
    <p>{t.removed} · {result.removed} / {result.count} · {t.remaining} · {result.remaining}
      {!!result.uncertain && <> · {t.uncertain} · {result.uncertain}</>}</p>
    <p>{t.space} · {space(result.phone_free_before)} → {space(result.phone_free_after)}</p>
    <p>{t.retry}</p>
  </section>;
}
