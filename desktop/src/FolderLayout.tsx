import { useState } from "react";
import { FolderOpen } from "lucide-react";
import type { Language } from "./i18n";
import { chooseFolder, folderLayout, type Layout, type LayoutPreference } from "./transferBridge";

export const layoutNames = {
  en: {
    title: "Folder organization", choose: "Choose destination", once: "Folders for this transfer only",
    help: "Choose a folder to view or change how files are organized there for this phone.",
    "year-month": "Year and month", original: "Keep original folders",
    media: "Photos and videos go into year and month folders. Other files stay at the top level.",
    flat: "All files in the chosen folder", error: "Check the folder and choose it again.",
  },
  it: {
    title: "Organizzazione delle cartelle", choose: "Scegli destinazione", once: "Cartelle solo per questo trasferimento",
    help: "Scegli una cartella per vedere o cambiare come organizzare i file di questo telefono.",
    "year-month": "Anno e mese", original: "Mantieni le cartelle originali",
    media: "Foto e video vanno in cartelle per anno e mese. Gli altri file restano nella cartella scelta.",
    flat: "Tutti i file nella cartella scelta", error: "Controlla la cartella e selezionala di nuovo.",
  },
};

export function LayoutSelect({ language, layout, disabled, once, onChange }: {
  language: Language; layout: Layout; disabled: boolean; once?: boolean; onChange: (layout: Layout) => void;
}) {
  const t = layoutNames[language];
  return <><label className="folder-layout">{once ? t.once : t.title}
    <select value={layout} disabled={disabled} onChange={event => onChange(event.target.value as Layout)}>
      <option value="year-month">{t["year-month"]}</option>
      <option value="original">{t.original}</option>
      <option value="flat">{t.flat}</option>
    </select>
  </label>
    {layout === "year-month" && <small>{t.media}</small>}
  </>;
}

export function FolderSettings({ serial, language }: { serial: string; language: Language }) {
  const t = layoutNames[language];
  const [preference, setPreference] = useState<LayoutPreference>();
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  async function update(layout?: Layout) {
    setBusy(true);
    setFailed(false);
    try {
      if (layout && preference) {
        setPreference(await folderLayout(serial, preference.destination, { binding: preference.binding, layout }));
      } else {
        const path = await chooseFolder();
        if (path) setPreference(await folderLayout(serial, path));
      }
    } catch {
      setPreference(undefined);
      setFailed(true);
    } finally { setBusy(false); }
  }
  return <section className="surface-card folder-settings" aria-label={t.title} aria-busy={busy}>
    <h3>{t.title}</h3>
    <small>{t.help}</small>
    <button disabled={busy} onClick={() => update()}><FolderOpen />{t.choose}</button>
    {failed && <small role="alert">{t.error}</small>}
    {preference && <>
      <strong>{preference.destination}</strong>
      <LayoutSelect language={language} layout={preference.layout} disabled={busy} onChange={update} />
    </>}
  </section>;
}
