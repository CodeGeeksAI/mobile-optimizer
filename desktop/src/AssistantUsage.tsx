import { useState } from "react";
import { size, type Language } from "./i18n";
import type { AssistantResult, Usage } from "./assistantBridge";
import type { Attempt } from "./AssistantBudget";

const details = {
  en: {
    local: "Local only", none: "None", calls: "Model calls", waited: "Provider wait", estimate: "Total including estimates",
    title: "Request details", provider: "Provider", model: "Reported model", unavailable: "Unavailable",
    criteria: "Question", data: "Data shared", total: "Total storage", free: "Free storage", measured: "Measured at", coverage: "Coverage",
    complete: "Complete", partial: "Partial", files: "files", categories: "File categories",
    input: "Input tokens", output: "Output tokens", tokens: "Total tokens", request: "Request", session: "Session",
    cost: "Estimated request cost", prompt: "Question and storage aggregates",
    recipient: "Recipient", requested: "Requested model", history: "Session attempts", discarded: "Discarded",
    plan: "ChatGPT plan or credits", api: "Personal API key",
  },
  it: {
    local: "Solo locale", none: "Nessuno", calls: "Chiamate al modello", waited: "Attesa del fornitore", estimate: "Totale incluse le stime",
    title: "Dettagli della richiesta", provider: "Fornitore", model: "Modello riportato", unavailable: "Non disponibile",
    criteria: "Domanda", data: "Dati condivisi", total: "Spazio totale", free: "Spazio libero", measured: "Misurato il", coverage: "Copertura",
    complete: "Completa", partial: "Parziale", files: "file", categories: "Categorie di file",
    input: "Token in ingresso", output: "Token in uscita", tokens: "Token totali", request: "Richiesta", session: "Sessione",
    cost: "Costo stimato della richiesta", prompt: "Domanda e totali dello spazio",
    recipient: "Destinatario", requested: "Modello richiesto", history: "Tentativi della sessione", discarded: "Scartato",
    plan: "Piano o crediti ChatGPT", api: "Chiave API personale",
  },
};

const zero: Usage = { input_tokens: 0, output_tokens: 0, total_tokens: 0 };

export function addUsage(session: Usage | undefined, usage: Usage | undefined): Usage {
  const request = usage ?? zero;
  if (!session) return request;
  function sum(field: keyof Usage) {
    const prior = session?.[field];
    const next = request[field];
    return prior != null && next != null ? prior + next : null;
  }
  const prior = session.estimatedTotal ?? session.total_tokens;
  const next = request.estimatedTotal ?? request.total_tokens;
  const estimatedTotal = (session.estimatedTotal || request.estimatedTotal) && prior != null && next != null
    ? prior + next : undefined;
  return { estimatedTotal, input_tokens: sum("input_tokens"), output_tokens: sum("output_tokens"), total_tokens: sum("total_tokens") };
}

export function AssistantUsage({ answer, session, language, attempts = [] }: {
  answer?: AssistantResult; session: Usage | undefined; language: Language; attempts?: Attempt[];
}) {
  const [history, setHistory] = useState(false);
  const t = details[language];
  const { shared, model, provider, budget, estimated_cost_usd: cost } = answer ?? {};
  const usage = answer?.usage ?? zero;
  session ??= zero;
  const calls = budget?.calls ?? (shared || answer?.status === "answered" ? 1 : 0);
  const tokens = (value?: number | null) => value?.toLocaleString(language) ?? t.unavailable;
  const currency = new Intl.NumberFormat(language, { style: "currency", currency: "USD", maximumFractionDigits: 8 });
  return <details className="assistant-usage">
    <summary>{t.title}</summary>
    <dl>
      <dt>{t.provider}</dt><dd>{!calls ? t.local : provider === "codex" ? "Codex" : "Claude"}</dd>
      {!!calls && answer?.billing && <><dt>{t.recipient}</dt><dd>{answer.recipient} · {t[answer.billing]}</dd></>}
      {!!calls && answer?.requested_model && <><dt>{t.requested}</dt><dd>{answer.requested_model}</dd></>}
      <dt>{t.calls}</dt><dd>{calls}</dd>
      {answer?.host_usage === null && <>
        <dt>{language === "it" ? "Consumo del modello host" : "Host model usage"}</dt><dd>{t.unavailable}</dd>
      </>}
      <dt>{t.waited}</dt><dd>{answer?.status === "cancelled" ? t.unavailable : tokens((budget?.wait_ms ?? 0) / 1000) + " s"}</dd>
      {calls > 0 && <><dt>{t.model}</dt><dd>{model || t.unavailable}</dd></>}
      {shared && <><dt>{t.criteria}</dt><dd>{shared.question}</dd></>}
      <dt>{t.data}</dt><dd>{shared ? shared.total_bytes == null ? t.criteria : t.prompt : calls ? t.unavailable : t.none}</dd>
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
      <dt>{t.cost}</dt><dd>{!calls ? currency.format(0) : cost != null ? currency.format(cost) : t.unavailable}</dd>
    </dl>
    <table>
      <thead><tr><td /><th scope="col">{t.request}</th><th scope="col">{t.session}</th></tr></thead>
      <tbody>
        <tr><th scope="row">{t.input}</th><td>{tokens(usage?.input_tokens)}</td><td>{tokens(session?.input_tokens)}</td></tr>
        <tr><th scope="row">{t.output}</th><td>{tokens(usage?.output_tokens)}</td><td>{tokens(session?.output_tokens)}</td></tr>
        <tr><th scope="row">{t.tokens}</th><td>{tokens(usage?.total_tokens)}</td><td>{tokens(session?.total_tokens)}</td></tr>
        {!!(usage.estimatedTotal || session.estimatedTotal) && <tr><th scope="row">{t.estimate}</th>
          <td>{tokens(usage.estimatedTotal || usage.total_tokens)}</td><td>{tokens(session.estimatedTotal || session.total_tokens)}</td></tr>}
      </tbody>
    </table>
    {!!attempts.length && <details onToggle={event => setHistory(event.currentTarget.open)}>
      <summary>{t.history} ({attempts.length})</summary>
      {history && <ol>{attempts.map(item => <li key={item.id}>
        <strong>{item.recipient || item.provider} · {item.billing && t[item.billing]}</strong>
        {item.discarded && <span> · {t.discarded}</span>}
        <div>{t.model} · {item.model || t.unavailable} · {t.waited} · {item.wait == null ? t.unavailable : tokens(item.wait / 1000) + " s"}</div>
        <div>{t.tokens} · {tokens(item.usage.total_tokens)}
          {item.usage.estimatedTotal != null && <> · {t.estimate} · {tokens(item.usage.estimatedTotal)}</>}</div>
        {item.shared && <pre>{JSON.stringify(item.shared, null, 2)}</pre>}
      </li>)}</ol>}
    </details>}
  </details>;
}
