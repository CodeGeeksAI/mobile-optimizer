import { invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Play } from "lucide-react";
import { readPreview, type Preview } from "./previewBridge";
import { previewLabels } from "./PhotoPreview";
import type { Language } from "./i18n";
import type { PhoneFile } from "./useFileScan";

// The plugin enforces the same limit before it reads any media bytes.
const playbackLimitMiB = 48;
const labels = {
  en: {
    limit: "Playback is available for files up to " + playbackLimitMiB + " MiB.",
    open: "Open playback", pdf: "Open PDF", loading: "Loading local preview…", close: "Close preview",
    previous: "Previous PDF page", next: "Next PDF page", page: "Page", unsupported: "This file cannot be played or opened here.",
  },
  it: {
    limit: "Riproduzione disponibile per file fino a " + playbackLimitMiB + " MiB.",
    open: "Apri riproduzione", pdf: "Apri PDF", loading: "Caricamento anteprima locale…", close: "Chiudi anteprima",
    previous: "Pagina PDF precedente", next: "Pagina PDF successiva", page: "Pagina", unsupported: "Impossibile riprodurre o aprire questo file qui.",
  },
};

function base64Content(source: string) {
  return source.slice(source.indexOf(",") + 1);
}

function Player({ media, label, onFailure }: {
  media: Extract<Preview, { status: "ready" }>; label: string; onFailure: () => void;
}) {
  const element = useRef<HTMLMediaElement | null>(null);
  useEffect(() => {
    const player = element.current;
    if (!player) return;
    const decoded = atob(base64Content(media.source));
    const bytes = new Uint8Array(decoded.length);
    for (let index = 0; index < decoded.length; index++) bytes[index] = decoded.charCodeAt(index);
    const url = URL.createObjectURL(new Blob([bytes], { type: media.mime }));
    player.src = url;
    return () => {
      player.pause();
      player.removeAttribute("src");
      player.load();
      URL.revokeObjectURL(url);
    };
  }, [media]);
  return media.mime.startsWith("video/")
    ? <video ref={player => { element.current = player; }} controls playsInline aria-label={label} onError={onFailure} />
    : <audio ref={player => { element.current = player; }} controls aria-label={label} onError={onFailure} />;
}

function PdfPages({ content, language }: { content: string; language: Language }) {
  const t = labels[language];
  const [page, select] = useState(1);
  const [view, setView] = useState<{ page: number; pages: number; png: string }>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    invoke<{ pages: number; png: string }>("render_pdf_page", { content, page })
      .then(result => { if (active) setView({ ...result, page }); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [content, page]);
  if (failed) return <small role="status">{t.unsupported}</small>;
  const ready = view?.page === page;
  return <>
    {!ready && <small role="status">{t.loading}</small>}
    {view && <>
      <img className="pdf-page" src={`data:image/png;base64,${view.png}`} alt={`${t.page} ${view.page}`} />
      <div className="file-pager">
        <button aria-label={t.previous} disabled={!ready || page <= 1} onClick={() => select(page - 1)}><ChevronLeft /></button>
        <small>{view.page} / {view.pages}</small>
        <button aria-label={t.next} disabled={!ready || page >= view.pages} onClick={() => select(page + 1)}><ChevronRight /></button>
      </div>
    </>}
  </>;
}

export function MediaPreview({ serial, file, language, kind }: {
  serial: string; file: PhoneFile; language: Language; kind: "media" | "pdf";
}) {
  const t = labels[language];
  const [opened, open] = useState(false);
  const [result, receive] = useState<Preview>();
  const tooLarge = kind === "media" && file.size > playbackLimitMiB * 1024 ** 2;
  useEffect(() => opened && !tooLarge ? readPreview(serial, file, kind, receive) : undefined,
    [opened, tooLarge, serial, file, kind]);
  if (tooLarge) return <small className="local-media-preview">{t.limit}</small>;
  return <div className="local-media-preview">
    {!opened ? <button className="primary" onClick={() => open(true)}><Play size={16} />{kind === "pdf" ? t.pdf : t.open}</button> : <>
      <button onClick={() => { open(false); receive(undefined); }}>{t.close}</button>
      {!result ? <small role="status">{t.loading}</small> :
        result.status === "ready" ? (kind === "pdf"
          ? <PdfPages content={base64Content(result.source)} language={language} />
          : <Player media={result} label={file.path.split("/").at(-1) ?? ""} onFailure={() => receive({ status: "unsupported" })} />)
          : <small role="status">{result.status === "unsupported" ? t.unsupported : previewLabels[language][result.status]}</small>}
    </>}
  </div>;
}
