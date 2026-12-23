import type { AssistantResult } from "./assistantBridge";
import { size, type Language } from "./i18n";
import type { Goals } from "./useGoals";

export interface Disclosure {
  id: string;
  host: string;
  measurement: string;
  snapshot?: Goals["snapshot"]["current"];
  question: string;
  previous?: string;
  shared: NonNullable<AssistantResult["shared"]>;
}

const copy = {
  en: {
    title: "Review before sharing",
    warning: "Check for personal details we may have missed. Local references hide the original values.",
    free: "Free", total: "Total", categories: "Category totals", coverage: "Scan coverage",
    measured: "Measurement time", details: "See exact data",
    decline: "Don’t send", allow: "Send once",
  },
  it: {
    title: "Controlla prima di condividere",
    warning: "Controlla se restano dati personali non rilevati. I riferimenti locali nascondono i valori originali.",
    free: "Spazio libero", total: "Totale", categories: "Totali per categoria", coverage: "Copertura della scansione",
    measured: "Data della misura", details: "Vedi i dati esatti",
    decline: "Non inviare", allow: "Invia una volta",
  },
};

export function AssistantDisclosure({ language, recipient, host, shared, decline, allow }: {
  language: Language;
  recipient: string;
  host: string;
  shared: Disclosure["shared"];
  decline: () => void;
  allow: () => void;
}) {
  const t = copy[language];
  const aggregates = [
    shared.free_bytes != null && t.free + " " + size(shared.free_bytes, language),
    shared.total_bytes != null && t.total + " " + size(shared.total_bytes, language),
    shared.categories?.length && t.categories, shared.coverage && t.coverage, shared.measured_at && t.measured,
  ].filter(Boolean).join(" · ");
  return <section className="assistant-disclosure" aria-label={t.title}>
    <strong>{t.title} · {recipient}</strong>
    <p className="disclosure-question">{shared.question}</p>
    {aggregates && <small>{aggregates}</small>}
    <p>{t.warning}</p>
    <details>
      <summary>{t.details}</summary>
      <small>{host}</small>
      <pre tabIndex={0}>{JSON.stringify(shared, null, 2)}</pre>
    </details>
    <div className="assistant-actions">
      <button onClick={decline}>{t.decline}</button>
      <button className="primary" onClick={allow}>{t.allow}</button>
    </div>
  </section>;
}
