import { useId, useLayoutEffect, useRef, useState } from "react";
import { Folder, Info } from "lucide-react";
import type { Language } from "./i18n";
import { StorageSize, storageCount, unavailable } from "./storageDisplay";
import type { StorageReport } from "./storageReport";
import "./storageMeasured.css";

const text = {
  en: {
    title: "Accessible files",
    count: "Files",
    size: "Size",
    empty: "No files found.",
    complete: "Complete scan", partial: "Partial scan", limit: "Ranking limit",
    unknown: "Ranking limit unavailable",
    info: "Which files are included?",
    coverage: "Android may restrict access to some folders. These totals include only the files Android could list.",
    unavailable: "Android could not list files in this folder.",
  },
  it: {
    title: "File accessibili",
    count: "File",
    size: "Dimensione",
    empty: "Nessun file trovato.",
    complete: "Scansione completa", partial: "Scansione parziale", limit: "Limite classifica",
    unknown: "Limite classifica non disponibile",
    info: "Quali file sono inclusi?",
    coverage: "Android può limitare l’accesso ad alcune cartelle. I totali includono solo i file accessibili.",
    unavailable: "Android non ha potuto elencare i file in questa cartella.",
  },
};

function CoverageInfo({ language }: { language: Language }) {
  const description = useId();
  const tip = useRef<HTMLSpanElement>(null);
  const [visible, setVisible] = useState(false);
  const t = text[language];

  useLayoutEffect(() => {
    if (!visible || !tip.current) return;
    const bubble = tip.current;
    const top = bubble.closest(".content")?.getBoundingClientRect().top ?? 0;
    const heading = bubble.offsetParent?.getBoundingClientRect().top ?? 0;
    bubble.classList.toggle("above", heading - top >= bubble.offsetHeight);
    function dismiss(event: KeyboardEvent) {
      if (event.key === "Escape") setVisible(false);
    }
    document.addEventListener("keydown", dismiss);
    return () => document.removeEventListener("keydown", dismiss);
  }, [visible, language]);

  return <span className="storage-coverage" onMouseEnter={() => setVisible(true)} onMouseLeave={() => setVisible(false)}>
    <button type="button" aria-label={t.info} aria-describedby={description}
      onFocus={() => setVisible(true)} onBlur={() => setVisible(false)}
      onClick={() => setVisible(true)}>
      <Info size={17} aria-hidden="true" />
    </button>
    <span ref={tip} id={description} role="tooltip" hidden={!visible}>{t.coverage}</span>
  </span>;
}

export function StorageMeasured({ report, language }: { report: StorageReport; language: Language }) {
  const heading = useId();
  const t = text[language];
  const { count, bytes, status } = report.files;

  return <section className="storage-card storage-measured" aria-labelledby={heading}>
    <header className="storage-measured-heading">
      <div className="storage-measured-title">
        <h3 id={heading}>{t.title}</h3>
        {status === "partial" && <CoverageInfo language={language} />}
      </div>
      <div className="storage-measured-root"><Folder size={16} aria-hidden="true" /><code>{report.root}</code></div>
    </header>
    <small className="storage-measured-scope">
      {status !== "unavailable" && <span>{t[status]} · </span>}
      {report.top == null ? t.unknown : `${t.limit} ${storageCount(report.top, language)}`}
    </small>
    <dl className="storage-measured-values">
      <div>
        <dt>{t.count}</dt>
        <dd className={count === null ? "storage-measured-unavailable" : undefined}>
          {count === null ? unavailable[language] : storageCount(count, language)}
        </dd>
      </div>
      <div>
        <dt>{t.size}</dt>
        <dd className={bytes === null ? "storage-measured-unavailable" : undefined}>
          {bytes === null ? unavailable[language] : <StorageSize bytes={bytes} language={language} />}
        </dd>
      </div>
    </dl>
    {status === "unavailable" && <p>{t.unavailable}</p>}
    {status === "complete" && count === 0 && <p>{t.empty}</p>}
  </section>;
}
