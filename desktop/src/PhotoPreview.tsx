import { useEffect, useRef, useState, type ReactNode } from "react";
import { Minus, Plus } from "lucide-react";
import { readPreview, type Preview } from "./previewBridge";
import { useOperator } from "./OperatorSession";
import { cachedThumbnail, cacheThumbnail, makeThumbnail, useThumbnailRevision } from "./photoCache";
import type { Language } from "./i18n";
import type { PhoneFile } from "./useFileScan";
import "./photoPreview.css";

export const previewLabels = {
  en: {
    photo: "Photo preview", zoomIn: "Zoom in", zoomOut: "Zoom out", loading: "Loading photo…",
    unavailable: "Could not read the file. Check the phone connection and try again.",
    unsupported: "This image format cannot be previewed.", too_large: "This file is too large to preview.",
    changed: "This file changed. Scan again to open its preview.", cancelled: "Preview stopped.",
    cache: "Thumbnails", keep: "Keep thumbnails for this phone between sessions", clear: "Clear thumbnails",
    cleared: "Thumbnails cleared for this phone.",
  },
  it: {
    photo: "Anteprima foto", zoomIn: "Ingrandisci", zoomOut: "Riduci", loading: "Caricamento foto…",
    unavailable: "Impossibile leggere il file. Verifica il collegamento e riprova.",
    unsupported: "Questo formato immagine non è supportato nell’anteprima.", too_large: "Il file è troppo grande per l’anteprima.",
    changed: "Il file è cambiato. Ripeti la scansione per aprire l’anteprima.", cancelled: "Anteprima interrotta.",
    cache: "Miniature", keep: "Conserva le miniature di questo telefono tra le sessioni", clear: "Svuota le miniature",
    cleared: "Miniature cancellate per questo telefono.",
  },
};

const MAX_THUMBNAIL_REQUESTS = 3;
const queued: (() => void)[] = [];
let running = 0;

function schedule(work: (complete: () => void) => () => void) {
  let finish: (() => void) | undefined;
  const start = () => {
    running++;
    let completed = false;
    const complete = () => {
      if (completed) return;
      completed = true;
      running--;
      queued.shift()?.();
    };
    const cancel = work(complete);
    finish = () => { cancel(); complete(); };
  };
  if (running < MAX_THUMBNAIL_REQUESTS) start();
  else queued.push(start);
  return () => {
    const index = queued.indexOf(start);
    if (index >= 0) queued.splice(index, 1);
    finish?.();
  };
}

interface PhotoProps { serial: string; file: PhoneFile; fallback: ReactNode }

export function PhotoThumbnail({ serial, file, fallback }: PhotoProps) {
  const operator = useOperator();
  const element = useRef<HTMLSpanElement>(null);
  const [visible, show] = useState(false);
  const [source, setSource] = useState<string>();
  const revision = useThumbnailRevision(serial);
  useEffect(() => {
    if (!element.current || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        show(true);
        observer.disconnect();
      }
    });
    observer.observe(element.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (!visible) return;
    let active = true;
    const known = operator ? undefined : cachedThumbnail(serial, file);
    setSource(known);
    if (known) return;
    return schedule(complete => {
      const stop = readPreview(serial, file, "photo", async result => {
        try {
          if (result.status !== "ready") return;
          const photo = await makeThumbnail(result.source);
          if (active) {
            if (!operator) cacheThumbnail(serial, file, photo);
            setSource(photo);
          }
        } catch { /* Leave the file icon in place when a photo cannot be decoded. */ }
        finally { complete(); }
      });
      return () => { active = false; stop(); };
    });
  }, [serial, file, visible, revision, operator]);
  return <span ref={element} className="file-thumbnail">
    {source ? <img alt="" className="file-icon" src={source} /> : fallback}
  </span>;
}

export function PhotoPreview({ serial, file, fallback, language, navigate }: PhotoProps & {
  language: Language; navigate: (step: number) => void;
}) {
  const t = previewLabels[language];
  const scope = `${serial}-${file.id}-${file.modified}-${file.size}`;
  const [loaded, setPreview] = useState<{ scope: string; value: Preview }>();
  const [scale, setZoom] = useState({ scope, value: 1 });
  const preview = loaded?.scope === scope ? loaded.value : undefined;
  const zoom = scale.scope === scope ? scale.value : 1;
  useEffect(() => readPreview(serial, file, "photo", value => setPreview({ scope, value })), [serial, file, scope]);
  return <div className="photo-preview" aria-label={t.photo} role="region" tabIndex={0} onKeyDown={event => {
    const step = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0;
    if (step) { event.preventDefault(); navigate(step); }
  }}>
    {preview?.status === "ready" ? <>
      <div className="photo-viewport">
        <img src={preview.source} style={{ width: `${zoom * 100}%` }}
          alt={file.path.split("/").at(-1)} onError={() => setPreview({ scope, value: { status: "unsupported" } })} />
      </div>
      <div className="file-pager">
        <button aria-label={t.zoomOut} disabled={zoom <= 1} onClick={() => setZoom({ scope, value: zoom - 1 })}><Minus /></button>
        <small>{zoom * 100}%</small>
        <button aria-label={t.zoomIn} disabled={zoom >= 4} onClick={() => setZoom({ scope, value: zoom + 1 })}><Plus /></button>
      </div>
    </> : <>
      {fallback}
      <small role="status">{preview ? t[preview.status] : t.loading}</small>
    </>}
  </div>;
}
