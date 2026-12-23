import { useId } from "react";
import { Boxes, File, FileAudio, FileImage, FileText, FileVideo, Folder, type LucideIcon } from "lucide-react";
import { size, type Language } from "./i18n";
import { storageCategory, storageCount } from "./storageDisplay";
import type { StorageReport } from "./storageReport";
import "./storageRankings.css";

const text = {
  en: {
    fileTypes: "Files by type", heavy: "Heaviest folders", largest: "Largest files",
    type: "Type", folder: "Folder", file: "File", count: "Files", modified: "Modified (UTC)", bytes: "Size",
  },
  it: {
    fileTypes: "File per tipo", heavy: "Cartelle più pesanti", largest: "File più grandi",
    type: "Tipo", folder: "Cartella", file: "File", count: "File", modified: "Modifica (UTC)", bytes: "Dimensione",
  },
};

const categoryIcons = new Map<string, { icon: LucideIcon; tone: string }>([
  ["Images", { icon: FileImage, tone: "blue" }],
  ["Videos", { icon: FileVideo, tone: "violet" }],
  ["Documents", { icon: FileText, tone: "amber" }],
  ["Audio", { icon: FileAudio, tone: "teal" }],
  ["Other", { icon: Boxes, tone: "neutral" }],
]);
const fallbackIcon = { icon: File, tone: "neutral" };

interface ReportProps {
  report: StorageReport;
  language: Language;
}

interface MeasuredRow {
  key: string;
  label: string;
  icon: LucideIcon;
  tone: string;
  count: number;
  bytes: number;
}

function ComparisonTable({ title, firstColumn, rows, language }: {
  title: string;
  firstColumn: string;
  rows: MeasuredRow[];
  language: Language;
}) {
  const titleId = useId();
  if (!rows.length) return null;
  const t = text[language];
  const maxBytes = rows.reduce((max, row) => Math.max(max, row.bytes), 0);

  return <section className="storage-card storage-rankings">
    <h3 id={titleId}>{title}</h3>
    <table aria-labelledby={titleId}>
      <colgroup><col /><col className="storage-ranking-count" /><col className="storage-ranking-bytes" /></colgroup>
      <thead>
        <tr>
          <th scope="col">{firstColumn}</th>
          <th scope="col" className="storage-ranking-number">{t.count}</th>
          <th scope="col" className="storage-ranking-number">{t.bytes}</th>
        </tr>
      </thead>
      <tbody>{rows.map(({ key, label, icon: Icon, tone, count, bytes }) => <tr key={key} data-tone={tone}>
        <td>
          <span className="storage-ranking-label">
            <span className="storage-ranking-icon" aria-hidden="true"><Icon size={16} /></span>
            <span>{label}</span>
          </span>
        </td>
        <td className="storage-ranking-number">{storageCount(count, language)}</td>
        <td className="storage-ranking-number">
          <span className="storage-ranking-size">
            <span className="storage-ranking-bar" aria-hidden="true">
              {bytes > 0 && <span style={{ width: `${100 * bytes / maxBytes}%` }} />}
            </span>
            <span>{size(bytes, language)}</span>
          </span>
        </td>
      </tr>)}</tbody>
    </table>
  </section>;
}

export function StorageRankings({ report, language }: ReportProps) {
  const t = text[language];
  return <>
    <ComparisonTable title={t.fileTypes} firstColumn={t.type} language={language} rows={
      report.files.categories.map(({ name, count, bytes }) => ({
        key: name, label: storageCategory(name, language), count, bytes,
        ...(categoryIcons.get(name) ?? fallbackIcon),
      }))
    } />
    <ComparisonTable title={t.heavy} firstColumn={t.folder} language={language} rows={
      report.files.folders.map(({ path, count, bytes }) => ({
        key: path, label: path, count, bytes, icon: Folder, tone: "blue",
      }))
    } />
  </>;
}

export function LargestFiles({ report, language }: ReportProps) {
  const titleId = useId();
  if (!report.files.largest.length) return null;
  const t = text[language];

  return <section className="storage-card storage-rankings">
    <h3 id={titleId}>{t.largest}</h3>
    <table aria-labelledby={titleId}>
      <colgroup>
        <col />
        <col className="storage-largest-type" />
        <col className="storage-largest-date" />
        <col className="storage-largest-bytes" />
      </colgroup>
      <thead>
        <tr>
          <th scope="col">{t.file}</th>
          <th scope="col">{t.type}</th>
          <th scope="col">{t.modified}</th>
          <th scope="col" className="storage-ranking-number">{t.bytes}</th>
        </tr>
      </thead>
      <tbody>{report.files.largest.map(row => <tr key={row.path}>
        <td>{row.path}</td>
        <td>{storageCategory(row.category, language)}</td>
        <td><time dateTime={row.modified}>{row.modified}</time></td>
        <td className="storage-ranking-number">{size(row.bytes, language)}</td>
      </tr>)}</tbody>
    </table>
  </section>;
}
