import { invoke } from "@tauri-apps/api/core";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { connection } from "./bridge";
import type { Language } from "./i18n";
import "./operator.css";

const copy = {
  en: {
    title: "Operator mode", start: "Start customer session", end: "End session",
    waiting: "No customer session is open. Connect the next phone and start a new session.",
    paused: "Session locked. Reconnect the original phone to continue with the same customer. End the session before changing customers.",
    resume: "Resume with same customer", mismatch: "Cannot verify the original phone. Check the USB connection.",
    personal: "Return to personal mode", busy: "Securing the workspace…",
    failed: "Unable to secure the workspace. Check local storage before trying again.", retry: "Try again",
    detail: "Customer chats, searches, previews and selections are cleared at the end of each session. Archives, isolated recovery files and the journal are retained.",
  },
  it: {
    title: "Modalità operatore", start: "Avvia sessione cliente", end: "Termina sessione",
    waiting: "Nessuna sessione aperta. Collega il prossimo telefono e avvia una nuova sessione.",
    paused: "Sessione bloccata. Ricollega il telefono originale per continuare con lo stesso cliente. Termina la sessione prima di cambiare cliente.",
    resume: "Riprendi con lo stesso cliente", mismatch: "Impossibile verificare il telefono originale. Controlla il collegamento USB.",
    personal: "Torna alla modalità personale", busy: "Protezione della sessione in corso…",
    failed: "Impossibile proteggere la sessione. Controlla lo spazio locale e riprova.", retry: "Riprova",
    detail: "A fine sessione vengono eliminati chat, ricerche, anteprime e selezioni. Restano gli archivi consegnati, i dati di recupero isolati e il registro.",
  },
};

type Action = "startup" | "begin" | "end" | "personal";
type Mode = "customer" | "personal" | "idle" | "paused" | "busy" | "error";
type Session = {
  operator: boolean; original?: string;
  change: (action: Action) => void; pause: (serial: string) => void;
};
const Context = createContext<Session | undefined>(undefined);

export function useOperatorSession() {
  return useContext(Context);
}

export function useOperator() {
  return !!useOperatorSession()?.operator;
}

export function SessionButton({ language }: { language: Language }) {
  const session = useOperatorSession();
  if (!session) return null;
  const t = copy[language];
  return <section className={session.operator ? "operator-controls" : "operator-controls surface-card"}>
    <strong>{t.title}</strong>
    {!session.operator && <small>{t.detail}</small>}
    <button className="primary" onClick={() => session.change(session.operator ? "end" : "begin")}>
      {session.operator ? t.end : t.start}
    </button>
  </section>;
}

// Mount no workspace (including doctor and auto-login) until native cleanup
// succeeds. Unmounting also discards pending UI actions and in-memory approvals.
export function OperatorSession({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<Mode>("busy");
  const [original, setOriginal] = useState<string>();
  const [mismatch, setMismatch] = useState(false);
  const changing = useRef(false);
  const locale = localStorage.getItem("locale");
  const t = copy[((!locale || locale === "system") ? navigator.language : locale).startsWith("it") ? "it" : "en"];

  async function change(action: Action) {
    if (changing.current) return;
    changing.current = true;
    setMode("busy");
    setMismatch(false);
    setOriginal(undefined);
    try {
      const result = await invoke<string>("operator_session", { action });
      if (result !== "customer" && result !== "personal" && result !== "idle") throw Error();
      setMode(result);
    } catch {
      setMode("error");
    } finally { changing.current = false; }
  }

  useEffect(() => { void change("startup"); }, []);

  function pause(serial: string) {
    if (changing.current) return;
    setOriginal(serial);
    setMode("paused");
  }

  async function resume() {
    if (changing.current || !original) return;
    changing.current = true;
    setMode("busy");
    const result = await connection(original);
    const verified = result.status === "ready" && result.phone.serial === original;
    setMismatch(!verified);
    setMode(verified ? "customer" : "paused");
    changing.current = false;
  }

  if (mode === "customer" || mode === "personal") {
    return <Context.Provider key={mode} value={{ operator: mode === "customer", original, change, pause }}>
      {children}
    </Context.Provider>;
  }
  return <main className="operator-screen">
    <section className="surface-card">
      {mode === "busy" ? <p role="status">{t.busy}</p> : <>
        <h1>{t.title}</h1>
        {mode === "error" ? <>
          <p role="alert">{t.failed}</p>
          <button className="primary" onClick={() => change("startup")}>{t.retry}</button>
        </> : mode === "paused" ? <>
          <p>{t.paused}</p>
          {mismatch && <p role="alert">{t.mismatch}</p>}
          <button onClick={resume}>{t.resume}</button>
          <button className="primary" onClick={() => change("end")}>{t.end}</button>
        </> : <>
          <p>{t.waiting}</p>
          <small>{t.detail}</small>
          <button className="primary" onClick={() => change("begin")}>{t.start}</button>
          <button onClick={() => change("personal")}>{t.personal}</button>
        </>}
      </>}
    </section>
  </main>;
}
