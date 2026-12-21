import { useState } from "react";
import type { AssistantResult, Budget, LimitReason, Usage } from "./assistantBridge";
import { addUsage } from "./AssistantUsage";
import type { Language } from "./i18n";
import type { Disclosure } from "./AssistantDisclosure";

interface Pending extends Pick<Disclosure, "snapshot" | "measurement" | "question"> {
  budget: Budget;
  reason?: LimitReason;
  partial?: string;
}

const zero = { input_tokens: 0, output_tokens: 0, total_tokens: 0 };

export function useAssistantBudget() {
  const [limit, setLimit] = useState(10_000);
  const [pending, pause] = useState<Pending>();
  const [session, setSession] = useState<Usage>();
  const [details, setDetails] = useState<AssistantResult>();

  function reset() {
    pause(undefined);
    setDetails(undefined);
    setSession(undefined);
  }

  function options(question: string, measurement: string, snapshot: Pending["snapshot"]) {
    if (pending && pending.question === question) {
      if (pending.measurement !== measurement || pending.snapshot !== snapshot) throw "stale";
      if (!pending.reason) return { budget: pending.budget };
    }
    return { token_limit: limit };
  }

  function local() {
    pause(undefined);
    setDetails(undefined);
  }

  function account(result: AssistantResult, question: string, measurement: string, snapshot: Pending["snapshot"]) {
    const { budget, limit_reason: reason, partial } = result;
    if (!budget && !result.choices && !["answered", "proposed"].includes(result.status)) return false;
    const previous = pending?.question === question && !pending.reason ? pending.budget : undefined;
    const called = budget ? budget.calls > (previous?.calls ?? 0) : !!result.shared || result.status === "answered";
    const attempt = called ? result.usage ?? {
      input_tokens: null, output_tokens: null, total_tokens: null,
    } : zero;
    const estimated = budget && attempt.total_tokens == null ? budget.tokens - (previous?.tokens ?? 0) : 0;
    const usage = { ...attempt, estimatedTotal: estimated };
    if (called) setSession(prior => addUsage(prior, usage));
    setDetails({
      ...result, usage: addUsage(previous ? details?.usage : undefined, usage),
      shared: result.shared ?? (previous ? details?.shared : undefined),
      model: result.model ?? (previous ? details?.model : undefined),
    });
    if (budget && (reason || result.status === "network" || result.status === "clarify")) {
      pause({ question, measurement, snapshot, budget, reason, partial });
      return true;
    }
    pause(undefined);
    return false;
  }

  return { limit, setLimit, pending, dismiss: () => pause(undefined), session, details, reset, local, options, account };
}

const labels = {
  en: {
    tokens: "Token limit reached. You can adjust the limit in assistant settings.",
    calls: "All three model calls used.", correction: "One correction already attempted.",
    consultations: "Local check limit reached. Continue to refresh the readings and finish the pending checks.", wait: "Provider wait reached 60 seconds.",
    provider: "Account usage limit reached. Try later with this account.",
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
  const { reason, partial, budget } = pending;
  return <section className="plan-replacement" role="alert">
    <strong>{reason ? t[reason] : budget.correcting ? t.invalid : t.network}</strong>
    <p>{partial || t.completed} {reason !== "consultations" && (partial ? t.focus : t.pending)} {reason && t.renew}</p>
    <div className="assistant-actions">
      <button onClick={dismiss}>{cancel}</button>
      <button onClick={resume}>{reason ? t.resume : budget.correcting ? t.correct : t.retry}</button>
    </div>
  </section>;
}
