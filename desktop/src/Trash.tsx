import { FolderOpen, HardDrive, RefreshCw, Smartphone, Trash2 } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { size, type Language } from "./i18n";
import { ChangeReview } from "./ChangeReview";
import { chooseFolder } from "./transferBridge";
import "./trash.css";

const labels = {
  en: {
    restore: "Restore to phone…", confirmPhone: "Restore 1 file to phone", restored: "Restored and verified on the phone",
    reconnect: "Connect the original phone to restore here. You can recover to the computer offline.",
    phoneCollision: "The original path is occupied. No files were overwritten.",
    phoneFolder: "The original folder is missing or unsafe. Check it on the phone.",
    phoneCheck: "Checking the phone and trash copy…", writing: "Restoring and verifying the file on the phone…",
    uncertain: "The restore could not be verified. Check the phone for a partial file.",
    alternative: "You can recover the verified trash copy to the computer instead.",
    recover: "Recover to computer…", confirm: "Recover 1 file", recovered: "Verified copy saved",
    collision: "A file already has this name. Choose another folder.", full: "Not enough space. Choose another folder.",
    keep: "Recovery keeps the copy in trash and never overwrites another file.",
    refresh: "Refresh", none: "No trash records for this phone.", checking: "Checking local copies…",
    offline: "Volume unavailable. Reconnect the original disk to manage these copies.", failed: "Check the disk and review again.",
    available: "Available", unavailable: "Unavailable", corrupt: "Invalid copy", missing: "Missing copy", expired: "Expired", emptied: "Emptied",
    stored: "Stored", eligible: "Eligible now", expiry: "Eligible from", free: "Free on computer", used: "Used by trash",
    recoverable: "Recoverable", policy: "Retention", days: "days", manual: "Manual only",
    retention: "Review retention", expire: "Review expired copies", empty: "Review emptying trash",
    warning: "Shortening retention can make old copies eligible sooner. Saving this setting removes nothing.",
    impact: "Eligible under this setting", irreversible: "These copies will be permanently removed. This cannot be undone.",
    apply: "Remove permanently", cancel: "Cancel", save: "Save retention", complete: "Completed", partial: "Some copies could not be removed.",
  },
  it: {
    restore: "Ripristina sul telefono…", confirmPhone: "Ripristina 1 file sul telefono", restored: "File ripristinato e verificato sul telefono",
    reconnect: "Collega il telefono originale per il ripristino. Puoi recuperare sul computer anche offline.",
    phoneCollision: "Il percorso originale è occupato. Nessun file è stato sovrascritto.",
    phoneFolder: "La cartella originale è assente o non sicura. Controllala sul telefono.",
    phoneCheck: "Verifica del telefono e della copia nel cestino…", writing: "Ripristino e verifica del file sul telefono…",
    uncertain: "Impossibile verificare il ripristino. Controlla se sul telefono è rimasto un file incompleto.",
    alternative: "In alternativa, puoi recuperare la copia verificata sul computer.",
    recover: "Recupera sul computer…", confirm: "Recupera 1 file", recovered: "Copia verificata e salvata",
    collision: "Esiste già un file con questo nome. Scegli un’altra cartella.", full: "Spazio insufficiente. Scegli un’altra cartella.",
    keep: "Il recupero conserva la copia nel cestino e non sovrascrive altri file.",
    refresh: "Aggiorna", none: "Nessuna voce nel cestino di questo telefono.", checking: "Verifica delle copie locali…",
    offline: "Volume non disponibile. Ricollega il disco originale per gestire le copie.", failed: "Controlla il disco e rivedi le modifiche.",
    available: "Disponibile", unavailable: "Non disponibile", corrupt: "Copia danneggiata", missing: "Copia mancante", expired: "Scaduta", emptied: "Eliminata",
    stored: "Salvata", eligible: "Eliminabile ora", expiry: "Eliminabile dal", free: "Spazio libero sul computer", used: "Spazio del cestino",
    recoverable: "Recuperabili", policy: "Conservazione", days: "giorni", manual: "Solo manuale",
    retention: "Rivedi conservazione", expire: "Rivedi copie scadute", empty: "Rivedi svuotamento",
    warning: "Accorciare la durata anticipa la scadenza delle copie più vecchie. Salvare questa scelta non elimina nulla.",
    impact: "Eliminabili con questa durata", irreversible: "Queste copie verranno eliminate definitivamente. L’operazione è irreversibile.",
    apply: "Elimina definitivamente", cancel: "Annulla", save: "Salva conservazione", complete: "Completato", partial: "Alcune copie non sono state eliminate.",
  },
};

type Action = "retention" | "expire" | "empty";
type Copy = {
  id: string; path: string; size: number; stored_at: number; eligible: boolean; expires_at: number | null;
  status: "available" | "unavailable" | "missing" | "corrupt" | "expired" | "emptied";
};
type Volume = {
  id: string; path: string; available: boolean; days: string; items: Copy[];
  free_bytes: number | null; used_bytes: number | null; recoverable: number | null;
};
type Inventory = { serial: string; volumes: Volume[] };
type Change = {
  serial: string; volume: string; action: Action; review: string; days: string; previous: string;
  status: "preview" | "complete" | "partial"; count: number; bytes: number;
  items: { id: string; path: string; outcome?: "expired" | "emptied" | "failed" }[];
};

type Recovery = {
  serial: string; record: string; path: string; size: number; destination: string;
  status: "preview" | "blocked" | "complete" | "failed"; outcome: string; review: string | null;
};

type Target = "phone" | "computer";
type RecoveryView = { target: Target; report: Recovery; folder?: string };
type Props = { serial: string; language: Language; connected?: boolean; phoneName?: string; onPhoneChanged?: () => void };

export function Trash({ serial, language, phoneName, onPhoneChanged, connected = false }: Props) {
  const t = labels[language];
  const [inventory, setInventory] = useState<Inventory>();
  const [revision, refresh] = useState(0);
  const [busy, checking] = useState(true);
  const [failed, fail] = useState(false);
  const [restore, setRestore] = useState<RecoveryView>();
  const [phoneStep, setPhoneStep] = useState<"phoneCheck" | "writing">();
  const [result, setResult] = useState<Change>();
  const textDays = (days: string) => days === "manual" ? t.manual : days + " " + t.days;
  const amount = (bytes: number | null) => bytes === null ? t.unavailable : size(bytes, language);
  const date = (seconds: number) => new Date(seconds * 1000).toLocaleString(language);
  const preview = result?.status === "preview";
  const policy = result?.action === "retention";

  useEffect(() => {
    let current = true;
    checking(true);
    fail(false);
    setInventory(undefined);
    setRestore(undefined);
    invoke<Inventory>("list_trash", { serial }).then(data => {
      if (data.serial !== serial) throw new Error();
      if (current) setInventory(data);
    }).catch(() => { if (current) fail(true); })
      .finally(() => { if (current) checking(false); });
    return () => { current = false; };
  }, [revision, serial]);

  // A reconnect needs a new review, including when a preview was still in flight.
  const connection = useRef(0);
  useEffect(() => {
    connection.current++;
    setRestore(view => view?.target === "phone" && view.report.status === "preview" ? undefined : view);
  }, [serial, connected]);

  async function change(volume: string, action: Action, days?: string, review?: string) {
    checking(true);
    fail(false);
    setResult(undefined);
    setRestore(undefined);
    try {
      const request = { volume, action, days: action === "retention" ? days : undefined, review, confirm: Boolean(review) };
      const data = await invoke<Change>("change_trash", { serial, request });
      if (data.serial !== serial || data.volume !== volume || data.action !== action ||
          !data.review || (review ? data.review !== review || data.status === "preview" : data.status !== "preview")) throw new Error();
      setResult(data);
      if (review) refresh(n => n + 1);
    } catch { fail(true); }
    finally { checking(false); }
  }

  function phoneFailure(outcome: string) {
    switch (outcome) {
      case "phone_unavailable": return t.reconnect;
      case "folder_unavailable": return t.phoneFolder + " " + t.alternative;
      case "collision": return t.phoneCollision + " " + t.alternative;
      case "unverified": return t.uncertain + " " + t.alternative;
      default: return t.failed;
    }
  }

  async function recover(item: Copy, target: Target, approval?: RecoveryView) {
    const phone = target === "phone";
    if (busy || (phone && !connected)) return;
    const generation = connection.current;
    if (phone) setPhoneStep(approval ? "writing" : "phoneCheck");
    checking(true);
    fail(false);
    setResult(undefined);
    setRestore(undefined);
    try {
      const folder = phone ? undefined : approval?.folder ?? await chooseFolder();
      if (!phone && !folder) return;
      const review = approval?.report.review;
      if (approval && (!review || approval.target !== target || approval.report.serial !== serial ||
          approval.report.record !== item.id || approval.report.status !== "preview")) throw new Error();
      const request = { serial, record: item.id, review, confirm: Boolean(approval) };
      const report = phone
        ? await invoke<Recovery>("restore_trash", request)
        : await invoke<Recovery>("recover_trash", { ...request, folder });
      if (report.serial !== serial || report.record !== item.id || report.path !== item.path || report.size !== item.size ||
        (phone && report.destination !== item.path) ||
        (report.status === "complete") !== (report.outcome === (phone ? "restored" : "recovered")) ||
        (report.status === "preview" && (!report.review || report.outcome !== "ready")) ||
        (approval ? report.review !== review || report.destination !== approval.report.destination ||
          !["complete","failed"].includes(report.status) : !["preview","blocked"].includes(report.status))) throw new Error();
      if (phone && !approval && generation !== connection.current) return;
      setRestore({ target, folder: folder || undefined, report });
    } catch { fail(true); }
    finally {
      checking(false);
      setPhoneStep(undefined);
      if (phone && approval) onPhoneChanged?.();
    }
  }

  const toPhone = restore?.target === "phone";
  const reviewing = restore?.report.status === "preview";
  return <section className="computer-trash">
    {!reviewing && <button disabled={busy} onClick={() => { setResult(undefined); refresh(n => n + 1); }}><RefreshCw size={17} aria-hidden="true" />{t.refresh}</button>}
    {busy && <p role="status">{phoneStep ? t[phoneStep] : t.checking}</p>}
    {!reviewing && !connected && inventory?.volumes.some(v => v.recoverable) && <p>{t.reconnect}</p>}
    {failed && <p role="alert">{t.failed}</p>}
    {result && result.status !== "preview" && <p role="status">{t[result.status]}</p>}
    {!inventory?.volumes.length && inventory && <p className="surface-card empty-state"><Trash2 size={30} aria-hidden="true" />{t.none}</p>}
    {inventory?.volumes.map(v => <article className="surface-card" key={v.id}>
      <header>
        <h3><HardDrive size={20} aria-hidden="true" />{v.path}</h3>
        <strong>{v.available ? t.available : t.offline} · {t.policy} · {textDays(v.days)}</strong>
        <span>{t.free} · {amount(v.free_bytes)}　{t.used} · {amount(v.used_bytes)}　{t.recoverable} · {v.recoverable ?? t.unavailable}</span>
      </header>
      {v.available && !preview && !reviewing && <fieldset disabled={busy}>
        <label>{t.policy} <select value={v.days} onChange={event => change(v.id, "retention", event.target.value)}>
          {["7","15","30","60","90","manual"].map(days => <option key={days} value={days}>{textDays(days)}</option>)}
        </select></label>
        <button disabled={!v.items.some(i => i.eligible)} onClick={() => change(v.id,"expire")}>{t.expire}</button>
        <button disabled={!v.recoverable} onClick={() => change(v.id,"empty")}>{t.empty}</button>
      </fieldset>}
      {result?.volume === v.id && (preview || result.status === "partial") && <section>
        {preview && <><strong>{t[result.action]} · {policy && textDays(result.previous) + " → " + textDays(result.days)}</strong>
          <p>{policy ? t.warning : t.irreversible}</p>
          <strong>{policy && t.impact + " · "}{result.count} · {size(result.bytes,language)}</strong></>}
        <ul>{result.items.map(i => <li key={i.id}>{i.path} {i.outcome && t[i.outcome]}</li>)}</ul>
        {preview && <><button disabled={busy} onClick={() => setResult(undefined)}>{t.cancel}</button>
          <button className={policy ? "primary" : "primary danger"} disabled={busy || (!policy && !result.count)}
            onClick={() => change(v.id,result.action,result.days,result.review)}>{policy ? t.save : t.apply}</button></>}
      </section>}
      {v.items.map(item => reviewing && restore.report.record === item.id ? <section key={item.id}>
        <ChangeReview language={language} From={Trash2} To={toPhone ? Smartphone : FolderOpen}
          from={toPhone ? v.path : `${v.path} · ${item.path}`}
          to={toPhone ? `${phoneName ?? serial} · ${restore.report.destination}` : restore.report.destination}
          consequence={t.keep} details={<small>{serial} · {amount(item.size)} · {t.stored} {date(item.stored_at)}</small>}
          action={toPhone ? t.confirmPhone : t.confirm} disabled={busy || (toPhone && !connected)}
          confirm={() => recover(item, restore.target, restore)}
          edit={toPhone ? undefined : () => recover(item, "computer")} cancel={() => setRestore(undefined)} />
      </section> : <div key={item.id}>
        <strong>{item.path}</strong>
        <span>{t[item.status]} · {size(item.size,language)} · {t.stored} {date(item.stored_at)}</span>
        {item.expires_at !== null && !["expired","emptied"].includes(item.status) &&
          <small>{t.expiry} {date(item.expires_at)} {item.eligible && " · " + t.eligible}</small>}
        {v.available && item.status === "available" && !preview && !reviewing &&
          <div className="recovery-actions">
            <button disabled={busy} onClick={() => recover(item,"computer")}>{t.recover}</button>
            <button disabled={busy || !connected} onClick={() => recover(item,"phone")}>{t.restore}</button>
          </div>}
        {restore?.report.record === item.id && <section>
          <strong>{restore.report.destination}</strong>
          {restore.report.status === "complete" ?
            <p role="status">{toPhone ? t.restored : t.recovered}</p> :
            <p role="alert">{toPhone ? phoneFailure(restore.report.outcome) :
              restore.report.outcome === "collision" ? t.collision : restore.report.outcome === "full" ? t.full : t.failed}</p>}
        </section>}
      </div>)}
    </article>)}
  </section>;
}
