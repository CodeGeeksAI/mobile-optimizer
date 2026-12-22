import { HardDrive } from "lucide-react";
import { labels, type Language } from "./i18n";
import { StorageSize, unavailable } from "./storageDisplay";
import type { StorageReport } from "./storageReport";
import "./storageCapacity.css";

const free = { en: "Free", it: "Liberi" };
const ring = { cx: 92, cy: 92, r: 82.5, pathLength: 100 };

function CapacityGauge({ ratio, language }: { ratio: number | null; language: Language }) {
  const used = ratio === null ? 0 : ratio * 100;
  const unused = 100 - used;
  const mixed = ratio !== null && ratio > 0 && ratio < 1;
  // Inset the free track at both boundaries. A short free arc keeps at least half its length.
  const gap = Math.min(0.8, unused / 4);
  const freeLength = unused - 2 * gap;
  // A full-circle dash gap prevents a repeated sliver at the 12 o'clock seam.
  const freeStart = (used + gap) * 3.6;

  return <div className="storage-capacity-gauge">
    <svg viewBox="0 0 184 184" aria-hidden="true" focusable="false">
      <g transform="rotate(-90 92 92)" fill="none">
        {mixed ? <>
          <circle {...ring} className="storage-capacity-free"
            strokeDasharray={`${freeLength} 100`} transform={`rotate(${freeStart} 92 92)`} />
          <circle {...ring} className="storage-capacity-used" strokeDasharray={`${used} 100`} />
        </> : <circle {...ring} className={ratio === null ? "storage-capacity-neutral" :
          ratio === 1 ? "storage-capacity-used" : "storage-capacity-free"} />}
      </g>
    </svg>
    <div className="storage-capacity-reading">
      {ratio === null ? unavailable[language] : <>
        <strong>{new Intl.NumberFormat(language, {
          style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: "never",
        }).format(ratio)}</strong>{" "}
        <span>{labels[language].used}</span>
      </>}
    </div>
  </div>;
}

export function StorageCapacity({ report, language }: { report: StorageReport; language: Language }) {
  const { free_bytes, used_bytes, total_bytes } = report;
  const rawRatio = used_bytes / total_bytes;
  const ratio = Number.isFinite(total_bytes) && total_bytes > 0 && rawRatio >= 0 && rawRatio <= 1
    ? rawRatio : null;
  const rows = [
    { label: free[language], bytes: free_bytes, swatch: "storage-capacity-swatch-free" },
    { label: labels[language].used, bytes: used_bytes, swatch: "storage-capacity-swatch-used" },
    { label: labels[language].total, bytes: total_bytes },
  ];

  return <section className="storage-card storage-capacity-card">
    <h3>{language === "it" ? "Intero dispositivo" : "Entire device"}</h3>
    <CapacityGauge ratio={ratio} language={language} />
    <dl className="storage-capacity-legend">
      {rows.map(({ label, bytes, swatch }) => <div key={label}>
        <dt>{swatch ? <span className={swatch} aria-hidden="true" /> : <HardDrive size={19} aria-hidden="true" />}
          {label}
        </dt>
        <dd>{Number.isFinite(bytes) && bytes >= 0
          ? <StorageSize bytes={bytes} language={language} />
          : <span className="storage-capacity-missing">{unavailable[language]}</span>}</dd>
      </div>)}
    </dl>
  </section>;
}
