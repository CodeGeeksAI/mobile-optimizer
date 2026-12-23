import { useRef, useState } from "react";
import { Cable, RefreshCw } from "lucide-react";
import { adbSetup, openAdbLicense, type AdbSetup, type AdbSetupFailure, type Problem } from "./bridge";
import { labels, type Language } from "./i18n";

const guidance = {
  en: {
    checking: "Looking for an Android phone…",
    no_device: "Connect an Android phone to this Mac using a USB data cable.",
    debugging: "On your phone, turn on USB debugging in Developer options.",
    developerOptions: "If Developer options is hidden, tap Build number seven times in About phone.",
    unauthorized: "Unlock your phone and allow USB debugging for this Mac.",
    offline: "Unplug the phone’s USB cable, then plug it back in.",
    multiple_devices: "Choose a phone from the sidebar.",
    missing_adb: "Install Android SDK Platform-Tools on this Mac.",
    adb_error: "Check the USB cable and try again.",
    engine_unavailable: "Check that Python 3.10 or later is available on this Mac.",
    retry: "Check again",
    install: "Install ADB…",
    consent: (version: string, destination: string) =>
      `Download Android SDK Platform-Tools ${version} from Google and install it in ${destination}.`,
    terms: "Read Google’s Android SDK License Agreement",
    termsFailed: "Could not open the agreement. Open developer.android.com/studio/terms in your browser.",
    approve: "Agree and install",
    cancel: "Cancel",
    preparing: "Checking the installation option…",
    installing: "Downloading and verifying Platform-Tools…",
    errors: {
      busy: "An ADB installation is already running. Wait for it to finish or try again.",
      download_failed: "The download from Google failed. Check your internet connection and try again.",
      invalid_archive: "The download could not be verified. Try again or check Google’s Platform-Tools page.",
      local_error: "Check permissions for the Mobile Optimizer folder and try again.",
      unsupported_platform: "Install Android Platform-Tools for your operating system, then check again.",
      engine_unavailable: "Mobile Optimizer could not start the installer. Try again.",
    },
  },
  it: {
    checking: "Ricerca di un telefono Android…",
    no_device: "Collega un telefono Android al Mac con un cavo USB per dati.",
    debugging: "Sul telefono, attiva il debug USB nelle Opzioni sviluppatore.",
    developerOptions: "Se le Opzioni sviluppatore sono nascoste, tocca sette volte Numero build in Info sul telefono.",
    unauthorized: "Sblocca il telefono e consenti il debug USB per questo Mac.",
    offline: "Scollega il cavo USB del telefono e ricollegalo.",
    multiple_devices: "Scegli un telefono nella barra laterale.",
    missing_adb: "Installa Android SDK Platform-Tools sul Mac.",
    adb_error: "Controlla il cavo USB e riprova.",
    engine_unavailable: "Verifica che Python 3.10 o successivo sia disponibile sul Mac.",
    retry: "Controlla di nuovo",
    install: "Installa ADB…",
    consent: (version: string, destination: string) =>
      `Scarica Android SDK Platform-Tools ${version} da Google e installalo in ${destination}.`,
    terms: "Leggi il contratto di licenza Android SDK di Google",
    termsFailed: "Impossibile aprire il contratto. Apri developer.android.com/studio/terms nel browser.",
    approve: "Accetta e installa",
    cancel: "Annulla",
    preparing: "Verifica dell’opzione di installazione…",
    installing: "Download e verifica di Platform-Tools…",
    errors: {
      busy: "È già in corso un’installazione di ADB. Attendi che finisca oppure riprova.",
      download_failed: "Il download da Google è fallito. Controlla la connessione a Internet e riprova.",
      invalid_archive: "Impossibile verificare il download. Riprova o consulta la pagina Platform-Tools di Google.",
      local_error: "Verifica i permessi della cartella di Mobile Optimizer e riprova.",
      unsupported_platform: "Installa Android Platform-Tools per il tuo sistema operativo, poi controlla di nuovo.",
      engine_unavailable: "Mobile Optimizer non è riuscito ad avviare l’installazione. Riprova.",
    },
  },
};

export function ConnectionGuide({ status, language, retry }: {
  status: Problem;
  language: Language;
  retry: () => void;
}) {
  const t = labels[language];
  const copy = guidance[language];
  const [step, setStep] = useState(0);
  const [consent, setConsent] = useState<Extract<AdbSetup, { status: "confirmation_required" }>>();
  const [pending, setPending] = useState<"preview" | "install">();
  const [failure, setFailure] = useState<AdbSetupFailure>();
  const [termsFailed, setTermsFailed] = useState(false);
  const busy = useRef(false);

  function checkAgain() {
    if (status === "no_device") setStep(current => (current + 1) % 3);
    retry();
  }

  async function setup(confirm: boolean) {
    if (busy.current || (confirm && !consent)) return;
    busy.current = true;
    setConsent(undefined);
    setPending(confirm ? "install" : "preview");
    setFailure(undefined);
    setTermsFailed(false);
    try {
      const result = await adbSetup(confirm);
      if (result.status === "confirmation_required") setConsent(result);
      else if (result.status === "installed" || result.status === "available") retry();
      else setFailure(result.status);
    } finally {
      busy.current = false;
      setPending(undefined);
    }
  }

  const noPhone = [copy.no_device, copy.debugging, copy.developerOptions];
  const instruction = status === "no_device" ? noPhone[step] : copy[status];
  const installAvailable = status === "missing_adb" && failure !== "unsupported_platform";
  return <section className="guide surface-card">
    <div className="guide-icon"><Cable size={42} /></div>
    <h2>{t.connect}</h2>
    {consent ? <>
      <p className="guide-destination">{copy.consent(consent.version, consent.destination)}</p>
      <button onClick={() => void openAdbLicense().catch(() => setTermsFailed(true))}>{copy.terms}</button>
      {termsFailed && <p role="alert">{copy.termsFailed}</p>}
      <div className="guide-actions">
        <button onClick={() => { setConsent(undefined); setTermsFailed(false); }}>{copy.cancel}</button>
        <button className="primary" onClick={() => void setup(true)}>{copy.approve}</button>
      </div>
    </> : pending ? <p role="status">{pending === "install" ? copy.installing : copy.preparing}</p> : <>
      <p role="status">{failure ? copy.errors[failure] : instruction}</p>
      {installAvailable ? <button className="primary" onClick={() => void setup(false)}>{copy.install}</button> :
        status !== "checking" && status !== "multiple_devices" &&
        <button className="primary" onClick={checkAgain}>{copy.retry}</button>}
      <small><RefreshCw size={14} /> {t.waiting}</small>
    </>}
  </section>;
}
