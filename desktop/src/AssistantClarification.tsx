import type { Goals } from "./useGoals";

export interface Clarification {
  snapshot: Goals["snapshot"]["current"];
  question: string;
  answer: string;
  choices: { label: string; reply: string }[];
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
