import { useState } from "react";
import { ArrowRight } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { size, type Language } from "./i18n";
import type { Criteria } from "./fileFilters";

interface Suggestions {
  serial: string;
  measured_at: string;
  status: "complete" | "partial";
  suggestions: {kind: "screenshots" | "large-videos"; count: number; bytes: number; criteria: Criteria}[];
}

const labels = {
  en: {
    title: "Storage suggestions", measure: "Find files to review", refresh: "Refresh suggestions",
    scanning: "Measuring files…", partial: "Partial scan. Some collections could not be read.",
    empty: "No groups found to review.", failed: "Could not measure the files. Check the connection and retry.",
    occupied: "occupied", files: "files", file: "file", measured: "Measured",
    screenshots: "Screenshots", "large-videos": "Large videos",
  },
  it: {
    title: "Suggerimenti per lo spazio", measure: "Cerca file da esaminare", refresh: "Aggiorna suggerimenti",
    scanning: "Misurazione dei file…", partial: "Scansione parziale. Alcune raccolte non erano leggibili.",
    empty: "Nessun gruppo da esaminare.", failed: "Impossibile misurare i file. Controlla la connessione e riprova.",
    occupied: "occupati", files: "file", file: "file", measured: "Misurato",
    screenshots: "Screenshot", "large-videos": "Video di grandi dimensioni",
  },
};

export function StorageSuggestions({ serial, language, browse, blocked }: {
  serial: string; language: Language; browse: (criteria: Criteria) => void; blocked: boolean;
}) {
  const text = labels[language];
  const [result, setResult] = useState<Suggestions>();
  const [waiting, setWaiting] = useState(false);
  const [failed, setFailed] = useState(false);
  async function measure() {
    setWaiting(true);
    setResult(undefined);
    setFailed(false);
    try {
      const report = await invoke<Suggestions>("storage_suggestions", { serial });
      if (report.serial !== serial) throw new Error("invalid_report");
      setResult(report);
    } catch {
      setFailed(true);
    } finally {
      setWaiting(false);
    }
  }
  return <section className="overview-suggestions">
    <h3>{text.title}</h3>
    <button disabled={waiting} onClick={() => void measure()}>{result ? text.refresh : text.measure}</button>
    {waiting && <p role="status">{text.scanning}</p>}
    {failed && <p role="alert">{text.failed}</p>}
    {result && <>
      <small><time dateTime={result.measured_at}>{text.measured} {new Date(result.measured_at).toLocaleString(language)}</time></small>
      {result.status === "partial" && <p>{text.partial}</p>}
      {!result.suggestions.length && <p>{text.empty}</p>}
      {result.suggestions.map(group => <button key={group.kind} disabled={blocked}
        onClick={() => browse(group.criteria)}>
        <span><strong>{text[group.kind]}</strong>
          <small>{group.count} {group.count === 1 ? text.file : text.files} · {size(group.bytes, language)} {text.occupied}</small>
        </span><ArrowRight size={17} />
      </button>)}
    </>}
  </section>;
}
