import type { AssistantResult } from "./assistantBridge";
import type { FileMeasurement } from "./fileTotals";
import type { Language } from "./i18n";
import type { Goals } from "./useGoals";

export interface Investigation {
  status: "investigated";
  answer: string;
  question: string;
  details: NonNullable<AssistantResult["investigation"]>;
  snapshot: Goals["snapshot"]["current"];
  language: Language;
}

export function AssistantInvestigation({ result, disabled, review, edit }: {
  result: Investigation;
  disabled: boolean;
  review: (view: NonNullable<FileMeasurement["view"]>) => void;
  edit: () => void;
}) {
  const { kind, checks } = result.details;
  const it = result.language === "it";
  const heading = kind === "slowness"
    ? it ? "Controlli sul telefono" : "Phone checks"
    : it ? "Stima dello spazio recuperabile" : "Estimated space recovery";
  const view = kind === "reclaim" && checks.files?.status === "measured" ? checks.files.view : undefined;
  return <section aria-label={heading}>
    <strong>{heading}</strong>
    <div className="assistant-actions">
      {view && view.files.length > 0 && <button disabled={disabled} onClick={() => review(view)}>
        {it ? "Rivedi e modifica i file proposti" : "Review and adjust proposed files"}
      </button>}
      <button disabled={disabled} onClick={edit}>{it ? "Modifica la richiesta" : "Edit request"}</button>
    </div>
    <p>{result.answer}</p>
  </section>;
}
