import type { Language } from "./i18n";

const labels = {
  en: {
    active: "Total active time", unavailable: "Transfer time unavailable",
    preview_us: "Preview", execution_us: "Confirmed transfer",
    phases: {
      destination: "Destination checks", source: "Phone checks", search: "Duplicate search",
      copy: "Transfer including destination write", sync: "Synchronization",
      verify: "Verification", publish: "Final publication", remove: "Original removal",
    },
  },
  it: {
    active: "Tempo attivo totale", unavailable: "Tempi di trasferimento non disponibili",
    preview_us: "Anteprima", execution_us: "Trasferimento confermato",
    phases: {
      destination: "Controllo destinazione", source: "Controllo telefono", search: "Ricerca duplicati",
      copy: "Trasferimento e scrittura a destinazione", sync: "Sincronizzazione",
      verify: "Verifica", publish: "Pubblicazione finale", remove: "Rimozione originale",
    },
  },
};

type Phase = keyof typeof labels.en.phases;
const stages = ["preview_us", "execution_us"] as const;
export type Timings = Record<typeof stages[number], Partial<Record<Phase, number>>>;

function duration(us: number, language: Language) {
  if (us === 0) return "0 ms";
  if (us < 1000) return "<1 ms";
  if (us < 1_000_000) return Math.round(us / 1000) + " ms";
  return (us / 1_000_000).toLocaleString(language, { maximumFractionDigits: 2 }) + " s";
}

export function TransferTimings({ timings, language }: { timings: Timings; language: Language }) {
  const t = labels[language];
  const phases = Object.keys(t.phases) as Phase[];
  const totals = stages.map(stage => Object.values(timings[stage]).reduce((sum, us) => sum + us, 0));
  const maximum = Math.max(...stages.flatMap(stage => Object.values(timings[stage])));
  if (!Number.isFinite(maximum)) return <small>{t.unavailable}</small>;

  return <details className="transfer-timings">
    <summary>{t.active} · {duration(totals[0] + totals[1], language)}</summary>
    {stages.map((stage, index) => {
      const values = timings[stage];
      if (!Object.keys(values).length) return null;
      return <section key={stage}>
        <h4>{t[stage]} · {duration(totals[index], language)}</h4>
        <dl>{phases.map(name => {
          const us = values[name];
          if (us === undefined) return null;
          return <div key={name}>
            <dt>{t.phases[name]}</dt>
            <dd>
              <span aria-hidden="true"><i style={{ width: (maximum ? 100 * us / maximum : 0) + "%" }} /></span>
              {duration(us, language)}
            </dd>
          </div>;
        })}</dl>
      </section>;
    })}
  </details>;
}
