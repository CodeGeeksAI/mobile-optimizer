import { labels, type Language } from "./i18n";
import type { PerformanceReport } from "./usePerformance";

export type Scales = PerformanceReport["animations"];
export const speeds = ["0", "0.5", "1.0"] as const;
export type Speed = typeof speeds[number];

export const animationCopy = {
  en: {
    speed: "Animation duration",
    options: { "0": "Off", "0.5": "Half duration", "1.0": "Standard duration" },
    keys: ["Windows", "Transitions", "Animator duration"],
    unset: "System default (unset)",
    partial: "Only some animation settings changed. Check Activity.",
    error: "Cannot verify the original settings. Check the phone for changes and review again.",
    animations: {
      review: "Review animation duration", confirm: "Set animation duration",
      loading: "Checking animations…", running: "Changing and checking animations…",
      effect: "Changes how long visual transitions last. Processor speed stays the same. Restore from Activity while the settings still match.",
      complete: "Animation duration verified.", refused: "Animation settings stayed unchanged.",
      uncertain: "Animation change unconfirmed. Check the phone before trying again.",
    },
    "restore-animations": {
      review: "Review animation restoration", confirm: "Restore previous animations",
      loading: "Checking recorded settings…", running: "Restoring and checking animations…",
      effect: "Restore each recorded duration. Unset values return to the system default.",
      complete: "Previous animation settings restored and verified.", refused: "Android left animation settings unchanged.",
      uncertain: "Restoration unconfirmed. Check the phone and Activity before trying again.",
    },
  },
  it: {
    speed: "Durata animazioni",
    options: { "0": "Disattivate", "0.5": "Durata dimezzata", "1.0": "Durata standard" },
    keys: ["Finestre", "Transizioni", "Durata animazioni"],
    unset: "Predefinito di sistema (non impostato)",
    partial: "Sono cambiate solo alcune impostazioni delle animazioni. Controlla Attività.",
    error: "Impossibile verificare le impostazioni originali. Controlla se sono cambiate sul telefono e ripeti la verifica.",
    animations: {
      review: "Esamina durata animazioni", confirm: "Imposta durata animazioni",
      loading: "Verifica delle animazioni…", running: "Modifica e verifica delle animazioni…",
      effect: "Cambia la durata delle transizioni visive. La velocità del processore resta invariata. Puoi ripristinare da Attività finché i valori corrispondono.",
      complete: "Durata delle animazioni verificata.", refused: "Le impostazioni delle animazioni sono rimaste invariate.",
      uncertain: "Modifica non confermata. Controlla il telefono prima di riprovare.",
    },
    "restore-animations": {
      review: "Esamina ripristino animazioni", confirm: "Ripristina animazioni precedenti",
      loading: "Verifica delle impostazioni registrate…", running: "Ripristino e verifica delle animazioni…",
      effect: "Ripristina le singole durate registrate. I valori non impostati tornano alle impostazioni predefinite di sistema.",
      complete: "Impostazioni precedenti ripristinate e verificate.", refused: "Android ha lasciato invariate le impostazioni delle animazioni.",
      uncertain: "Ripristino non confermato. Controlla il telefono e Attività prima di riprovare.",
    },
  },
};

export function AnimationValues({ language, from, to }: { language: Language; from: Scales; to: Scales }) {
  const t = animationCopy[language];
  const value = (v: string | null) => v == null ? labels[language].unknown : v === "null" ? t.unset : v + "×";
  return <dl className="performance-stats">
    {(["window_animation_scale", "transition_animation_scale", "animator_duration_scale"] as const).map((key, i) =>
      <div key={key}><dt>{t.keys[i]}</dt><dd>{value(from[key])} → {value(to[key])}</dd></div>)}
  </dl>;
}
