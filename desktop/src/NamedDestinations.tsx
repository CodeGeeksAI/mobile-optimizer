import { invoke } from "@tauri-apps/api/core";
import { useState } from "react";
import { size, type Language } from "./i18n";
import { chooseFolder, type DestinationKind } from "./transferBridge";
import { useOperator } from "./OperatorSession";
import "./transfer.css";

const defaultTemplate = "{date}_{device}_{session}";
const labels = {
  en: {
    kind: "Destination type", alias: "By name only", computer: "Computer", network: "Network drive",
    title: "Named destinations", name: "Destination name", choose: "Choose mounted folder",
    professional: "Professional destinations", shared: "Names, roots and templates are shared across operator sessions. Keep customer details out of these settings.",
    template: "Folder template", fields: "Use {date}, {device} and {session} once each. You can edit the device label during review.",
    edit: "Edit", save: "Save",
    add: "Register destination", refresh: "Check again", rename: "Rename",
    forget: "Forget name", cancel: "Cancel", use: "Use", free: "free of",
    guide: "Name a local, external or mounted network folder for this phone.",
    empty: "Register a folder in Settings first.", unavailable: "Reconnect the folder and check capacity and access.",
    ambiguous: "Duplicate name. Rename or forget one entry.",
    failed: "Check the folder and use a unique name of up to 48 letters, digits, spaces, hyphens or underscores.",
    loading: "Checking folders…",
  },
  it: {
    kind: "Tipo di destinazione", alias: "Solo per nome", computer: "Computer", network: "Disco di rete",
    title: "Destinazioni con nome", name: "Nome destinazione", choose: "Scegli cartella montata",
    professional: "Destinazioni professionali", shared: "Nomi, cartelle principali e modelli sono condivisi tra tutte le sessioni operatore. Evita dati dei clienti in queste impostazioni.",
    template: "Modello cartella", fields: "Usa {date}, {device} e {session} una volta ciascuno. Puoi cambiare l’etichetta del dispositivo durante la revisione.",
    edit: "Modifica", save: "Salva",
    add: "Registra destinazione", refresh: "Ricontrolla", rename: "Rinomina",
    forget: "Dimentica nome", cancel: "Annulla", use: "Usa", free: "liberi su",
    guide: "Dai un nome a una cartella locale, esterna o di rete già montata per questo telefono.",
    empty: "Registra prima una cartella nelle Impostazioni.", unavailable: "Ricollega la cartella e controlla spazio e permessi.",
    ambiguous: "Nome duplicato. Rinomina o dimentica una voce.",
    failed: "Controlla la cartella e usa un nome univoco di massimo 48 lettere, cifre, spazi, trattini o trattini bassi.",
    loading: "Verifica delle cartelle…",
  },
};

type Registration = DestinationKind | "alias";
type Entry = {
  kind?: Registration;
  id: string; name: string; destination: string; status: "ready" | "unavailable" | "ambiguous";
  capacity_bytes: number | null; free_bytes: number | null; template?: string | null;
};
type Change = { action: "register"; name: string; folder: string; template?: string; kind?: Registration } |
  { action: "rename"; name: string; id: string; template?: string; kind?: Registration } | { action: "forget"; id: string };

export async function namedDestinations(serial: string, change?: Change) {
  const result = await invoke<{ serial: string; aliases: Entry[] }>("named_destinations", { serial, change });
  if (result.serial !== serial) throw new Error("invalid_profile");
  return result.aliases;
}

export function NamedDestinations({ serial, language, disabled, onChoose }: {
  serial: string; language: Language; disabled?: boolean; onChoose?: (name: string) => void;
}) {
  const t = labels[language];
  const operator = useOperator();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState(false);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<Registration>("alias");
  const [template, setTemplate] = useState(defaultTemplate);
  const [folder, setFolder] = useState<string>();
  const [editing, setEditing] = useState<string>();
  const locked = busy || disabled;
  function reset() {
    setName("");
    setKind("alias");
    setTemplate(defaultTemplate);
    setFolder(undefined);
    setEditing(undefined);
  }
  async function load(change?: Change) {
    setBusy(true);
    setFailure(false);
    try {
      setEntries(await namedDestinations(serial, change));
      if (change) reset();
    } catch {
      setFailure(true);
      if (!change) setEntries([]);
    } finally { setBusy(false); }
  }
  return <section className={onChoose ? "named-destinations" : "named-destinations surface-card"}>
    <button aria-expanded={open} disabled={locked} onClick={() => {
      if (!open) void load();
      setOpen(!open);
    }}>{operator ? t.professional : t.title}</button>
    {open && <>
      {!onChoose && <small>{operator ? t.shared : t.guide}</small>}
      {busy && <small role="status">{t.loading}</small>}
      {failure && <small role="alert">{t.failed}</small>}
      {onChoose && !busy && !failure && !entries.length && <small>{t.empty}</small>}
      {entries.map(row => {
        const ready = row.status === "ready" && row.capacity_bytes != null && row.free_bytes != null;
        return <div key={row.id}>
          <strong>{row.name}</strong>
          {row.kind && <small>{t[row.kind]}</small>}
          <small>{row.destination}</small>
          {operator && <small>{row.template}</small>}
          <small>{ready ? `${size(row.free_bytes!, language)} ${t.free} ${size(row.capacity_bytes!, language)}` :
            row.status === "ambiguous" ? t.ambiguous : t.unavailable}</small>
          {onChoose ? <button disabled={locked || !ready} onClick={() => {
            onChoose(row.name);
            setOpen(false);
          }}>{t.use} {row.name}</button> :
            <div className="transfer-choices">
              <button disabled={locked} onClick={() => {
                reset(); setEditing(row.id); setName(row.name); setKind(row.kind ?? "alias"); setTemplate(row.template ?? defaultTemplate);
              }}>{operator ? t.edit : t.rename} {row.name}</button>
              <button disabled={locked} onClick={() => load({ action: "forget", id: row.id })}>{t.forget} {row.name}</button>
            </div>}
        </div>;
      })}
      {!onChoose && <>
        <label>{t.name}<input maxLength={48} value={name} disabled={locked}
          onChange={event => setName(event.target.value)} /></label>
        <label>{t.kind}
          <select value={kind} disabled={locked} onChange={event => setKind(event.target.value as Registration)}>
            <option value="alias">{t.alias}</option>
            <option value="computer">{t.computer}</option>
            <option value="network">{t.network}</option>
          </select>
        </label>
        {operator && <>
          <label>{t.template}<input maxLength={80} value={template} disabled={locked}
            onChange={event => setTemplate(event.target.value)} /></label>
          <small>{t.fields}</small>
        </>}
        {!editing && <>
          <button disabled={locked} onClick={async () => {
            try {
              const chosen = await chooseFolder();
              if (chosen) setFolder(chosen);
            } catch { setFailure(true); }
          }}>{t.choose}</button>
          {folder && <small>{folder}</small>}
        </>}
        <div className="transfer-choices">
          <button className="primary" disabled={locked || !name.trim() || (!editing && !folder)} onClick={() => {
            const settings = operator ? { name, template, kind } : { name, kind };
            if (editing) void load({ action: "rename", id: editing, ...settings });
            else if (folder) void load({ action: "register", folder, ...settings });
          }}>{editing ? operator ? t.save : t.rename : t.add}</button>
          {editing && <button disabled={locked} onClick={reset}>{t.cancel}</button>}
        </div>
      </>}
      <button disabled={locked} onClick={() => load()}>{t.refresh}</button>
    </>}
  </section>;
}
