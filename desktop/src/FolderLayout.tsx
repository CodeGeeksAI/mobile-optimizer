import type { Language } from "./i18n";
import type { Layout } from "./transferBridge";

export const layoutNames = {
  en: {
    title: "Folder organization", general: "Default folder organization", inherit: "Use default", once: "Folders for this transfer only",
    help: "Applies to all phones unless a destination or transfer has its own setting.",
    "year-month": "Year and month", original: "Keep original folders",
    media: "Photos and videos go into year and month folders. Other files stay at the top level.",
    flat: "All files in the chosen folder", error: "Check the folder and choose it again.",
  },
  it: {
    title: "Organizzazione delle cartelle", general: "Organizzazione predefinita delle cartelle", inherit: "Usa predefinita", once: "Cartelle solo per questo trasferimento",
    help: "Vale per tutti i telefoni, salvo scelte specifiche per una destinazione o un trasferimento.",
    "year-month": "Anno e mese", original: "Mantieni le cartelle originali",
    media: "Foto e video vanno in cartelle per anno e mese. Gli altri file restano nella cartella scelta.",
    flat: "Tutti i file nella cartella scelta", error: "Controlla la cartella e selezionala di nuovo.",
  },
};

type Props = { language: Language; disabled: boolean } & (
  | { scope: "destination"; layout: Layout | null; fallback?: Layout; onChange: (layout: Layout | null) => void }
  | { scope: "once" | "general"; layout: Layout; onChange: (layout: Layout) => void }
);

export function LayoutSelect(props: Props) {
  const t = layoutNames[props.language];
  const destination = props.scope === "destination";
  const label = destination ? t.title : t[props.scope];
  const effective = props.layout ?? (destination ? props.fallback : undefined);
  return <><label className="folder-layout">{label}
    <select value={props.layout ?? ""} disabled={props.disabled} onChange={event => {
      if (props.scope === "destination" && !event.target.value) props.onChange(null);
      else props.onChange(event.target.value as Layout);
    }}>
      {destination && <option value="">{t.inherit}{props.fallback && ` (${t[props.fallback]})`}</option>}
      <option value="year-month">{t["year-month"]}</option>
      <option value="original">{t.original}</option>
      <option value="flat">{t.flat}</option>
    </select>
  </label>
    {effective === "year-month" && <small>{t.media}</small>}
  </>;
}
