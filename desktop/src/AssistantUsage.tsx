import { size, type Language } from "./i18n";
import type { AssistantResult, Usage } from "./assistantBridge";

const details = {
  en: {
    title: "Request details", provider: "Provider", model: "Reported model", unavailable: "Unavailable",
    criteria: "Question", data: "Data shared", total: "Total storage", free: "Free storage", measured: "Measured at", coverage: "Coverage",
    complete: "Complete", partial: "Partial", files: "files", categories: "File categories",
    input: "Input tokens", output: "Output tokens", tokens: "Total tokens", request: "Request", session: "Session",
    cost: "Estimated request cost", prompt: "Question and storage aggregates",
  },
  it: {
    title: "Dettagli della richiesta", provider: "Fornitore", model: "Modello riportato", unavailable: "Non disponibile",
    criteria: "Domanda", data: "Dati condivisi", total: "Spazio totale", free: "Spazio libero", measured: "Misurato il", coverage: "Copertura",
    complete: "Completa", partial: "Parziale", files: "file", categories: "Categorie di file",
    input: "Token in ingresso", output: "Token in uscita", tokens: "Token totali", request: "Richiesta", session: "Sessione",
    cost: "Costo stimato della richiesta", prompt: "Domanda e totali dello spazio",
  },
};

const missing: Usage = { input_tokens: null, output_tokens: null, total_tokens: null };

export function addUsage(session: Usage | undefined, usage: Usage | undefined): Usage {
  const request = usage ?? missing;
  if (!session) return request;
  function sum(field: keyof Usage) {
    const prior = session?.[field];
    const next = request[field];
    return prior != null && next != null ? prior + next : null;
  }
  return { input_tokens: sum("input_tokens"), output_tokens: sum("output_tokens"), total_tokens: sum("total_tokens") };
}

export function AssistantUsage({ answer, session, language }: {
  answer: AssistantResult; session: Usage | undefined; language: Language;
}) {
  const t = details[language];
  const { shared, model, usage, provider, estimated_cost_usd: cost } = answer;
  const tokens = (value?: number | null) => value?.toLocaleString(language) ?? t.unavailable;
  const currency = new Intl.NumberFormat(language, { style: "currency", currency: "USD", maximumFractionDigits: 8 });
  return <details className="assistant-usage">
    <summary>{t.title}</summary>
    <dl>
      <dt>{t.provider}</dt><dd>{provider === "codex" ? "Codex" : "Claude"}</dd>
      <dt>{t.model}</dt><dd>{model || t.unavailable}</dd>
      <dt>{t.criteria}</dt><dd>{shared?.question || t.unavailable}</dd>
      <dt>{t.data}</dt><dd>{shared ? shared.total_bytes == null ? t.criteria : t.prompt : t.unavailable}</dd>
      {shared && shared.total_bytes != null && shared.free_bytes != null && <>
        <dt>{t.total}</dt><dd>{size(shared.total_bytes, language)}</dd>
        <dt>{t.free}</dt><dd>{size(shared.free_bytes, language)}</dd>
        {shared.measured_at && <><dt>{t.measured}</dt><dd><time dateTime={shared.measured_at}>
          {new Date(shared.measured_at).toLocaleString(language)}
        </time></dd></>}
        {shared.coverage && <><dt>{t.coverage}</dt><dd>{shared.coverage === "complete" ? t.complete : shared.coverage === "partial" ? t.partial : t.unavailable}</dd></>}
        {!!shared.categories?.length && <><dt>{t.categories}</dt><dd>
          {shared.categories.map(row => <div key={row.name}>{row.name} · {row.count.toLocaleString(language)} {t.files} · {size(row.bytes, language)}</div>)}
        </dd></>}
      </>}
      <dt>{t.cost}</dt><dd>{cost != null ? currency.format(cost) : t.unavailable}</dd>
    </dl>
    <table>
      <thead><tr><td /><th scope="col">{t.request}</th><th scope="col">{t.session}</th></tr></thead>
      <tbody>
        <tr><th scope="row">{t.input}</th><td>{tokens(usage?.input_tokens)}</td><td>{tokens(session?.input_tokens)}</td></tr>
        <tr><th scope="row">{t.output}</th><td>{tokens(usage?.output_tokens)}</td><td>{tokens(session?.output_tokens)}</td></tr>
        <tr><th scope="row">{t.tokens}</th><td>{tokens(usage?.total_tokens)}</td><td>{tokens(session?.total_tokens)}</td></tr>
      </tbody>
    </table>
  </details>;
}
