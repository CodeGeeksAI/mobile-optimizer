import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { size, type Language } from "./i18n";
import type { Mode } from "./transferBridge";

const labels = {
  en: {
    target: "Space target (GB)", recover: "Estimated recovery", short: "Shortfall",
    reached: "Target covered by this estimate.", invalid: "Enter a positive amount in GB.",
    refine: "Change the filters or mark files to refine this selection.",
    scope: "Only the marked files count. Nothing else is added to reach your target.",
    failed: "Estimate unavailable. Check your selection.",
  },
  it: {
    target: "Obiettivo di spazio (GB)", recover: "Recupero stimato", short: "Mancano",
    reached: "La stima copre l’obiettivo.", invalid: "Inserisci un valore positivo in GB.",
    refine: "Modifica i filtri o spunta i file per affinare la selezione.",
    scope: "Contano solo i file spuntati. Nessun altro file viene aggiunto per raggiungere l’obiettivo.",
    failed: "Stima non disponibile. Controlla la selezione.",
  },
};

const GB = 1024 ** 3;
export const goalAmount = (bytes: number) => String(Number((bytes / GB).toFixed(3)));
export function targetBytes(amount: string) {
  const bytes = Math.round(Number(amount.replace(",", ".")) * GB);
  return /^\d{1,7}([.,]\d{1,3})?$/.test(amount) && bytes > 0 && Number.isSafeInteger(bytes) ? bytes : 0;
}

type Estimate = { status: string; estimated_bytes: number; shortfall_bytes: number };
interface Props {
  language: Language;
  amount: string;
  operation: Mode;
  selectedBytes: number;
  disabled: boolean;
  onChange: (value: string) => void;
}

export function StorageGoal({ language, amount, operation, selectedBytes, disabled, onChange }: Props) {
  const t = labels[language];
  const target = targetBytes(amount);
  const [result, setResult] = useState<Estimate>();

  useEffect(() => {
    let stale = false;
    setResult(undefined);
    if (!target) return;
    const timer = window.setTimeout(async () => {
      try {
        const response = await invoke<Estimate>("estimate_goal", {
          operation, targetBytes: target, selectedBytes,
        });
        if (!stale) setResult(response);
      } catch {
        if (!stale) setResult({ status: "failed", estimated_bytes: 0, shortfall_bytes: 0 });
      }
    }, 120);
    return () => { stale = true; window.clearTimeout(timer); };
  }, [target, selectedBytes, operation]);

  return <section className="storage-goal">
    <label>{t.target}
      <input inputMode="decimal" value={amount} disabled={disabled} onChange={event => onChange(event.target.value)} />
    </label>
    {!target && <small role="alert">{t.invalid}</small>}
    {result && (result.status === "estimated" ? <div role="status">
      <strong>{t.recover} · {size(result.estimated_bytes, language)}</strong>
      <small>{result.shortfall_bytes ? t.short + " · " + size(result.shortfall_bytes, language) : t.reached}</small>
      <small>{result.shortfall_bytes ? t.refine : t.scope}</small>
    </div> : <small role="alert">{t.failed}</small>)}
  </section>;
}
