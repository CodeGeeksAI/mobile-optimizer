import type { Interpretation } from "./assistantBridge";
import { filterSummary } from "./fileFilters";
import type { Language } from "./i18n";
import type { Goals } from "./useGoals";

export interface Clarification {
  interpretation?: Interpretation;
  typo?: boolean;
  snapshot: Goals["snapshot"]["current"];
  question: string;
  answer: string;
  choices: { label: string; reply: string }[];
}

// No provider text or controls. The original question stays editable.
export function checkMeaning(interpretation: Interpretation, language: Language) {
  const { action, criteria, review } = interpretation;
  if (!["show", "select", "narrow"].includes(action) || !/^[a-f0-9]{64}$/.test(review) || !criteria) throw "malformed";
  const summary = filterSummary(criteria, language).join(" · ");
  if (!summary) throw "malformed";
  const it = language === "it";
  const label = it
    ? { show: "Mostra i file", select: "Seleziona i file", narrow: "Restringi la ricerca" }
    : { show: "Show files", select: "Select files", narrow: "Narrow search" };
  const question = it
    ? "Non ho potuto verificare tutte le condizioni. Vuoi usare solo questi filtri?"
    : "I couldn’t verify every condition. Use only these filters?";
  return { interpretation, answer: question + " " + summary, choices: [{ label: label[action], reply: "filters" }] };
}

export function AssistantClarification({ question, cancel, dismiss, choose }: {
  question: Clarification;
  cancel: string;
  dismiss: () => void;
  choose: (reply: string) => void;
}) {
  return <section className="plan-replacement" role="alert">
    <span>{question.answer}</span>
    <div className="assistant-actions">
      {question.choices.map(({ label, reply }) =>
        <button key={reply} onClick={() => choose(reply)}>{label}</button>)}
      <button onClick={dismiss}>{cancel}</button>
    </div>
  </section>;
}
