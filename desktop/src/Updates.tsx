import { useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { version } from "../package.json";
import type { Language } from "./i18n";

const copy = {
  it: {
    title: "Aggiornamenti", check: "Verifica aggiornamenti", busy: "Verifica in corso…",
    latest: "Hai la versione più recente.", available: "Nuova versione disponibile",
    notes: "Novità", download: "Scarica ZIP", retry: "Verifica non riuscita. Riprova più tardi.",
    error: "Impossibile aprire il browser.", help: "Contatta GitHub solo su richiesta. Installazione manuale.",
  },
  en: {
    title: "Updates", check: "Check for updates", busy: "Checking…",
    latest: "You're up to date.", available: "New version available",
    notes: "Release notes", download: "Download ZIP", retry: "Could not check for updates. Try again later.",
    error: "Could not open the browser.", help: "Contacts GitHub only on request. Install updates manually.",
  },
};

export function Updates({ language }: { language: Language }) {
  const t = copy[language];
  const [busy, setBusy] = useState(false);
  const [release, setRelease] = useState<string | null>();
  const [error, setError] = useState<"retry" | "error">();

  async function check() {
    setBusy(true);
    setError(undefined);
    setRelease(undefined);
    try { setRelease(await invoke<string | null>("check_update")); }
    catch { setError("retry"); }
    finally { setBusy(false); }
  }

  async function open(download: boolean) {
    setError(undefined);
    try { await invoke("open_update", { release, download }); }
    catch { setError("error"); }
  }

  return <section className="surface-card updates" aria-label={t.title}>
    <h3>{t.title}</h3>
    <div>
      <span>Mobile Optimizer {version}</span>
      <button disabled={busy} onClick={check}>{busy ? t.busy : t.check}</button>
    </div>
    <small>{t.help}</small>
    <div role="status">
      {release === null && t.latest}
      {release && <>
        <strong>{t.available} · {release}</strong>
        <button onClick={() => open(false)}>{t.notes}</button>
        <button className="primary" onClick={() => open(true)}>{t.download}</button>
      </>}
    </div>
    {error && <small role="alert">{t[error]}</small>}
  </section>;
}
