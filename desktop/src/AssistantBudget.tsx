import { useRef, useState } from "react";
import type { AssistantResult, Budget, LimitReason, Usage } from "./assistantBridge";
import { addUsage } from "./AssistantUsage";
import type { Language } from "./i18n";
import type { Disclosure } from "./AssistantDisclosure";

interface Pending extends Pick<Disclosure, "snapshot" | "measurement" | "question"> {
  budget: Budget;
  reason?: LimitReason;
  partial?: string;
  failure?: string;
  usage?: Usage;
}

const zero = { input_tokens: 0, output_tokens: 0, total_tokens: 0 };

export interface Attempt extends Pick<AssistantResult,
  "billing" | "provider" | "recipient" | "shared" | "requested_model" | "model"> {
  id: string;
  usage: Usage;
  wait?: number;
  discarded: boolean;
}

export function useAssistantBudget() {
  const [limit, setLimit] = useState(10_000);
  const [pending, pause] = useState<Pending>();
  const [session, setSession] = useState<Usage>();
  const [details, setDetails] = useState<AssistantResult>();
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const current = useRef<string | undefined>(undefined);
  const epoch = useRef(0);
  const sessionId = epoch.current;

  function reset() {
    epoch.current++;
    current.current = undefined;
    pause(undefined);
    setDetails(undefined);
    setSession(undefined);
    setAttempts([]);
  }

  function begin(id: string) {
    current.current = id;
    setDetails(undefined);
  }

  function options(question: string, measurement: string, snapshot: Pending["snapshot"]) {
    if (pending && pending.question === question) {
      if ((pending.measurement && pending.measurement !== measurement) || pending.snapshot !== snapshot) throw "stale";
      if (!pending.reason) return { budget: pending.budget };
    }
    return { token_limit: limit };
  }

  function local() {
    pause(undefined);
    setDetails(undefined);
  }

  // Meter the dispatch independently of whether it can still change this view.
  function account(id: string, result: AssistantResult, question: string, discarded: boolean) {
    if (sessionId !== epoch.current || result.status === "preview") return;
    const { budget, billing, provider, recipient, shared, model, requested_model } = result;
    const retry = pending?.question === question && !pending.reason ? pending : undefined;
    const previous = retry?.budget;
    const called = budget ? budget.calls > (previous?.calls ?? 0) : !!result.shared || result.status === "answered";
    const attempt = called ? result.usage ?? {
      input_tokens: null, output_tokens: null, total_tokens: null,
    } : zero;
    const estimated = budget && attempt.total_tokens == null ? budget.tokens - (previous?.tokens ?? 0) : undefined;
    const usage = { ...attempt, estimatedTotal: estimated };
    if (called) {
      setSession(prior => addUsage(prior, usage));
      const wait = result.status === "cancelled" ? undefined : budget && budget.wait_ms - (previous?.wait_ms ?? 0);
      setAttempts(prior => [...prior, { id, provider, billing, shared, recipient, requested_model,
        model, wait, usage, discarded }]);
    }
    const total = addUsage(retry?.usage, usage);
    if (current.current === id && (called || budget || result.choices || result.status === "proposed")) {
      setDetails({ status: result.status, provider, billing, requested_model, model, shared, recipient,
        host_usage: result.host_usage, budget, usage: total, estimated_cost_usd: result.estimated_cost_usd });
    }
    return total;
  }

  function paused(result: AssistantResult, question: string, measurement: string, snapshot: Pending["snapshot"], usage?: Usage) {
    const { budget, limit_reason: reason, partial, failure } = result;
    if (result.status === "preview") return false;
    if (budget && (reason || result.status === "network" || budget.correcting)) {
      const capacity = !snapshot || partial || result.shared?.total_bytes != null;
      pause({ question, measurement: capacity ? measurement : "", snapshot, budget, reason, partial, failure, usage });
      return true;
    }
    pause(undefined);
    return false;
  }

  return { limit, setLimit, pending, dismiss: () => pause(undefined), session, details, attempts, reset, local, begin, options, account, paused };
}

const labels = {
  en: {
    tokens: "Token limit reached. You can adjust the limit in assistant settings.",
    calls: "All three model calls used.", correction: "One correction already attempted.",
    consultations: "Local check limit reached. Continue to refresh the readings and finish the pending checks.", wait: "Provider wait reached 60 seconds.",
    provider: "Account usage limit reached. Try later with this account.",
    rate_limit: "Too many requests. Wait before retrying on this account.",
    timeout: "The provider timed out.", disconnect: "The response stream ended early.",
    malformed: "The response was unreadable.", truncated: "The response was cut short. Review the token limit.",
    network: "Connection failed.", invalid: "The suggested filters could not be verified.",
    completed: "Checked the request and available tools. Your view is unchanged.",
    pending: "The filters still need to be checked against your request.",
    focus: "The measurements to highlight still need to be identified.",
    resume: "Continue", renew: "Continuing renews the request limits.", correct: "Request correction", retry: "Retry",
  },
  it: {
    tokens: "Limite di token raggiunto. Puoi modificarlo nelle impostazioni dell’assistente.",
    calls: "Hai usato tutte e tre le chiamate al modello.", correction: "È già stato fatto un tentativo di correzione.",
    consultations: "Limite dei controlli locali raggiunto. Continua per aggiornare le misure e completare i controlli in sospeso.", wait: "Attesa del fornitore di 60 secondi raggiunta.",
    provider: "Limite di utilizzo raggiunto. Riprova più tardi con questo account.",
    rate_limit: "Troppe richieste. Attendi prima di riprovare con questo account.",
    timeout: "Tempo di risposta del fornitore scaduto.", disconnect: "Risposta interrotta prima del termine.",
    malformed: "Risposta illeggibile.", truncated: "Risposta troncata. Verifica il limite di token.",
    network: "Connessione non riuscita.", invalid: "Non ho potuto verificare i filtri proposti.",
    completed: "Ho controllato la richiesta e gli strumenti disponibili. La vista è invariata.",
    pending: "Resta da verificare che i filtri rispettino la richiesta.",
    focus: "Resta da individuare quali misure evidenziare.",
    resume: "Continua", renew: "Continuando rinnovi i limiti della richiesta.", correct: "Richiedi correzione", retry: "Riprova",
  },
};

export function AssistantPause({ language, pending, resume, cancel, dismiss }: {
  language: Language; pending: Pending; resume: () => void; cancel: string; dismiss: () => void;
}) {
  const t = labels[language];
  const { reason, partial, budget, failure } = pending;
  const message = failure && Object.hasOwn(t, failure) ? t[failure as keyof typeof t] : undefined;
  return <section className="plan-replacement" role="alert">
    <strong>{message ?? (reason ? t[reason] : budget.correcting ? t.invalid : t.network)}</strong>
    <p>{partial || t.completed} {reason !== "consultations" && (partial ? t.focus : t.pending)} {reason && t.renew}</p>
    <div className="assistant-actions">
      <button onClick={dismiss}>{cancel}</button>
      <button onClick={resume}>{reason ? t.resume : budget.correcting ? t.correct : t.retry}</button>
    </div>
  </section>;
}
