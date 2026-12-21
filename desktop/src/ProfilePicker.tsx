import { useState } from "react";
import { Check, Pencil, X } from "lucide-react";
import { labels, type Language } from "./i18n";
import type { useConnection } from "./useConnection";
import "./profiles.css";

const strings = {
  en: {
    choose: "Choose phone", auto: "Automatic", name: "Phone name", edit: "Rename phone",
    save: "Save name", cancel: "Cancel", last: "Last seen", disconnected: "Disconnected",
    clearHint: "Leave blank to use the model name.",
    error: "Cannot save this profile. Check the name and local storage.",
  },
  it: {
    choose: "Scegli telefono", auto: "Automatico", name: "Nome telefono", edit: "Rinomina telefono",
    save: "Salva nome", cancel: "Annulla", last: "Ultimo contatto", disconnected: "Disconnesso",
    clearHint: "Lascia vuoto per usare il nome del modello.",
    error: "Impossibile salvare il profilo. Controlla il nome e la memoria locale.",
  },
};

type Props = { connection: ReturnType<typeof useConnection>; language: Language };

export function ProfilePicker({ connection, language }: Props) {
  const { result, profile, displayName, target, choose, rename } = connection;
  const { devices, profiles = [], phone } = result;
  const byId = new Map(profiles.map(profile => [profile.serial, profile]));
  const attached = new Set(devices.map(device => device.serial));
  const options = new Set([...attached, ...byId.keys()]);
  if (target) options.add(target);
  const t = labels[language];
  const text = strings[language];
  const [draft, setDraft] = useState<string>();
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  async function save() {
    if (!profile || draft === undefined || saving) return;
    setSaving(true);
    setFailed(false);
    try {
      await rename(profile.serial, draft.trim());
      setDraft(undefined);
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  }

  return <div className="profiles">
    <div className="identity" aria-live="polite">
      <div className={phone ? "handset" : "handset empty"} aria-hidden="true" />
      <strong title={displayName}>{displayName}</strong>
      {profile && draft === undefined &&
        <button aria-label={text.edit} title={text.edit} onClick={() => setDraft(profile.name)}>
          <Pencil size={15} />
        </button>}
      <small className={phone ? "online" : "offline"}>{phone ? t.connected : t.disconnected}</small>
    </div>
    {draft !== undefined && profile &&
      <form autoComplete="off" onSubmit={event => { event.preventDefault(); void save(); }}>
        <input aria-label={text.name} aria-describedby="profile-name-hint" autoFocus
          placeholder={phone?.model} value={draft} maxLength={64}
          onChange={event => setDraft(event.target.value)} />
        <button type="submit" disabled={saving} aria-label={text.save} title={text.save}><Check size={16} /></button>
        <button type="button" disabled={saving} aria-label={text.cancel} title={text.cancel}
          onClick={() => { setDraft(undefined); setFailed(false); }}><X size={16} /></button>
        <small id="profile-name-hint">{text.clearHint}</small>
      </form>}
    {(failed || result.profile_error) && <small role="alert">{text.error}</small>}
    {(options.size > 1 || target || (!phone && profiles.length > 0)) &&
      <select aria-label={text.choose} value={target ?? ""} onChange={event => choose(event.target.value || undefined)}>
        <option value="">{devices.length > 1 && !target ? text.choose : text.auto}</option>
        {[...options].map(id => {
          const label = byId.get(id)?.name;
          return <option key={id} value={id}>
            {label ? label + " · " : ""}{id}{!attached.has(id) && " · " + text.disconnected}
          </option>;
        })}
      </select>}
    {profile && !phone && <small>{text.last} {new Date(profile.last_seen).toLocaleString(language, {
      dateStyle: "short", timeStyle: "short",
    })}</small>}
  </div>;
}
