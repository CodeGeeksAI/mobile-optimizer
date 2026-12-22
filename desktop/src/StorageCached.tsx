import { useId } from "react";
import {
  Archive, Box, Database, Download, File, FileText, HardDrive, Image, Layers, Music, Video,
  type LucideIcon,
} from "lucide-react";
import { size, type Language } from "./i18n";
import { storageCategory } from "./storageDisplay";
import type { StorageReport } from "./storageReport";
import "./storageCached.css";

const text = {
  en: {
    title: "Cached Android categories",
    cached: "Android updates these estimates about once a day. The exact age and any omitted categories are unavailable.",
    unavailable: "Android did not provide readable cached category estimates.",
  },
  it: {
    title: "Categorie memorizzate da Android",
    cached: "Android aggiorna queste stime circa una volta al giorno. L’ora esatta del calcolo e le eventuali categorie omesse non sono disponibili.",
    unavailable: "Android non ha fornito stime leggibili per le categorie.",
  },
};

const categoryIcons = new Map<string, LucideIcon>([
  ["App", Box],
  ["App Data", Database],
  ["App Cache", Layers],
  ["Photos", Image],
  ["Images", Image],
  ["Videos", Video],
  ["Audio", Music],
  ["Downloads", Download],
  ["System", HardDrive],
  ["Documents", FileText],
  ["Archives", Archive],
  ["App installers", Box],
]);

export function StorageCached({ report, language }: { report: StorageReport; language: Language }) {
  const heading = useId();
  const t = text[language];
  const { status, rows } = report.android_categories;

  return <section className="storage-card storage-cached" aria-labelledby={heading}>
    <h3 id={heading}>{t.title}</h3>
    {status === "cached" ? <>
      <p>{t.cached}</p>
      <dl className="storage-cached-rows">
        {rows.map(({ name, bytes }) => {
          const Icon = categoryIcons.get(name) ?? File;
          return <div key={name}>
            <dt><Icon size={16} aria-hidden="true" />{storageCategory(name, language)}</dt>
            <dd>{size(bytes, language)}</dd>
          </div>;
        })}
      </dl>
    </> : <p>{t.unavailable}</p>}
  </section>;
}
