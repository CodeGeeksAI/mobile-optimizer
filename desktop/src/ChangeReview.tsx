import { createContext, useContext, useEffect, useRef, type ComponentProps, type ReactNode } from "react";
import { ShieldCheck, TriangleAlert } from "lucide-react";
import { ReviewRoute } from "./ReviewRoute";
import "./transfer.css";
import "./changeReview.css";

export const AnalysisRunning = createContext(false);
export const useAnalysisRunning = () => useContext(AnalysisRunning);

type Props = ComponentProps<typeof ReviewRoute> & {
  consequence: string;
  danger?: boolean;
  details?: ReactNode;
  children?: ReactNode;
  action: string;
  confirm?: () => void;
  disabled?: boolean;
  confirmDisabled?: boolean;
  edit?: () => void;
  cancel?: () => void;
};

// Keep approvals and their lifetime in the operation that owns the plan.
export function ChangeReview({ consequence, danger, details, children, action, confirm, disabled,
  confirmDisabled, edit, cancel, ...route }: Props) {
  const analyzing = useAnalysisRunning();
  const it = route.language === "it";
  const review = useRef<HTMLDivElement>(null);
  const standalone = !!cancel;
  useEffect(() => {
    // Combined reviews have a single set of navigation buttons outside the steps.
    if (standalone) review.current?.scrollIntoView?.({ block: "nearest" });
  }, [standalone]);
  const Icon = danger ? TriangleAlert : ShieldCheck;
  return <div className="change-review transfer-review" ref={review}>
    <ReviewRoute {...route} />
    <p className={danger ? "transfer-explanation danger" : "transfer-explanation"}>
      <Icon aria-hidden="true" />{consequence}
    </p>
    {details && <details>
      <summary>{it ? "Dettagli" : "Details"}</summary>
      {details}
    </details>}
    {children}
    {confirm && analyzing && <small>{it ? "Attendi la fine dell’analisi o interrompila per confermare." : "Wait for analysis to finish or stop it before confirming."}</small>}
    {(confirm || edit || cancel) && <div className="change-review-buttons">
      {confirm && <button className={danger ? "primary danger" : "primary"} disabled={analyzing || disabled || confirmDisabled}
        onClick={confirm}>{action}</button>}
      {edit && <button disabled={disabled} onClick={edit}>{it ? "Modifica" : "Edit"}</button>}
      {cancel && <button disabled={disabled} onClick={cancel}>{it ? "Annulla" : "Cancel"}</button>}
    </div>}
  </div>;
}
