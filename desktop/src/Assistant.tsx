import { useEffect, useRef, useState } from "react";
import { ArrowUp, ChevronDown, LoaderCircle, ShieldCheck, Sparkles, X } from "lucide-react";
import { type Billing, type Measurement, type AssistantResult, type ModelOption, type Provider, type Usage, cancelLogin, requestAssistant, savedCodexSession } from "./assistantBridge";
import { addUsage, AssistantUsage } from "./AssistantUsage";
import type { Language } from "./i18n";
import type { Goals } from "./useGoals";
import { ConversationButton, Conversations, useConversations } from "./Conversations";
import "./assistant.css";

const copy = {
  en: {
    provider: "Provider", choose: "Choose billing", unsupported: "Claude Code handles subscription sign-in in its official client. Embedded Claude uses a developer key from Claude Console, billed to its owner.",
    configured: "Key configured", tip: "File searches run locally. For an AI response, try “What percentage of storage is free?”",
    connected: "Connected", connecting: "Connecting…", pause: "Use local features only",
    setup: "Connect assistant", privacy: "Privacy", api: "Personal API key · billed separately",
    plan: "ChatGPT plan or credits", billing: "Billing", key: "Personal API key",
    connect: "Continue with ChatGPT", activate: "Use key for this session", cancel: "Cancel",
    scanning: "Scanning the phone…", filtering: "Finding matching files…", selecting: "Updating selection…",
    latest: "Finding the most recent files…", largest: "Finding the largest files…", largestVideos: "Finding the largest videos…",
    prompt: "Show files, select photos or ask about storage", send: "Send question", close: "Close", loading: "Waiting for a response…",
    boundary: "Simple searches and filenames are handled locally. When connected, other requests may share your question, and storage explanations may include total and free bytes, category totals, coverage and measurement time. Avoid personal details. Your file list, previews, media and phone identity stay here. Sharing personal content would need separate permission.",
    local: "You can keep browsing without an AI account.", reconnect: "Reconnect",
    model: "Model for future requests", automatic: "Automatic", models: "Load model options",
    checkingModels: "Loading model options…", modelAccess: "The provider checks access when you send a request.",
    errors: {
      clarify: "Try a file search like “Show the 5 largest videos” or ask “How much space is free?”.",
      content: "I can’t recognize what a photo or video shows. Try “videos with Mare in the name”. No media was shared.",
      message: "A file date cannot prove when a message arrived. Try the app file date instead.",
      stale: "Your view has changed. Send the request again to use the latest selection.",
      nothing: "There’s no selection or filter edit to undo.",
      credentials: "Enter a personal key or reconnect.", denied: "Access denied or expired. Reconnect to try again.",
      limit: "Usage limit reached. Try later with this account.",
      prerequisite: "Check that a browser and OpenSSL are installed.", cancelled: "Connection cancelled.",
      rejected: "The provider could not complete this request. Check the selected model or retry.", private: "Remove file names, paths and phone identifiers.",
      invalid: "Check your question and storage report.", network: "Connection failed. Check your network and try again.",
    },
  },
  it: {
    provider: "Fornitore", choose: "Scegli fatturazione", unsupported: "L’accesso in abbonamento avviene nel client ufficiale Claude Code. Qui Claude richiede una chiave per sviluppatori di Claude Console con costi a carico del titolare.",
    configured: "Chiave configurata", tip: "Le ricerche di file sono locali. Per una risposta AI prova «Che percentuale di spazio è libera?».",
    connected: "Collegato", connecting: "Connessione in corso…", pause: "Usa solo funzioni locali",
    setup: "Collega assistente", privacy: "Privacy", api: "Chiave API personale · costo a consumo",
    plan: "Piano o crediti ChatGPT", billing: "Fatturazione", key: "Chiave API personale",
    connect: "Continua con ChatGPT", activate: "Usa la chiave per questa sessione", cancel: "Annulla",
    scanning: "Scansione del telefono…", filtering: "Ricerca dei file…", selecting: "Aggiornamento della selezione…",
    latest: "Ricerca dei file più recenti…", largest: "Ricerca dei file più grandi…", largestVideos: "Ricerca dei video più grandi…",
    prompt: "Mostra file, seleziona foto o chiedi dello spazio", send: "Invia domanda", close: "Chiudi", loading: "In attesa di una risposta…",
    boundary: "Le ricerche semplici e i nomi dei file restano in locale. Se colleghi un assistente, altre richieste possono inviare la domanda e, per spiegare lo spazio, i byte totali e liberi, i totali per categoria, la copertura e la data della misura. Evita dati personali. Elenco dei file, anteprime, contenuti e identità del telefono restano qui. Condividere contenuti personali richiederebbe un consenso separato.",
    local: "Puoi continuare a navigare senza un account AI.", reconnect: "Ricollega",
    model: "Modello per le prossime richieste", automatic: "Automatico", models: "Carica i modelli",
    checkingModels: "Caricamento dei modelli…", modelAccess: "Il fornitore verifica l’accesso quando invii una richiesta.",
    errors: {
      clarify: "Prova una ricerca come «Mostrami i 5 video più grandi» oppure chiedi «Quanto spazio ho libero?».",
      content: "Non posso riconoscere il contenuto di foto o video. Prova “video con Mare nel nome”. Nessun contenuto è stato condiviso.",
      message: "La data del file non prova quando è arrivato il messaggio. Prova la data del file dell’app.",
      stale: "La vista è cambiata. Ripeti la richiesta per usare la selezione aggiornata.",
      nothing: "Non ci sono modifiche da annullare per selezione o filtri.",
      credentials: "Inserisci una chiave personale o ricollega l’account.", denied: "Accesso negato o scaduto. Ricollega l’account.",
      limit: "Limite di utilizzo raggiunto. Riprova più tardi con questo account.",
      prerequisite: "Verifica che siano installati un browser e OpenSSL.", cancelled: "Connessione annullata.",
      rejected: "Il fornitore non ha completato la richiesta. Controlla il modello selezionato o riprova.", private: "Rimuovi nomi di file, percorsi e identificativi del telefono.",
      invalid: "Controlla la domanda e il report sullo spazio.", network: "Connessione non riuscita. Controlla la rete e riprova.",
    },
  },
};

type Props = { serial?: string; language: Language; title: string; report?: Measurement; measuredAt?: string; goals?: Goals };

export function Assistant(props: Props) {
  return <PhoneAssistant key={props.serial} {...props} />;
}

function PhoneAssistant({ serial, language, title, report, measuredAt, goals }: Props) {
  const t = copy[language];
  const [provider, setProvider] = useState<Provider>("codex");
  const providerName = provider === "codex" ? "Codex" : "Claude";
  const [billing, setBilling] = useState<Billing>("plan");
  const [panel, setPanel] = useState<"setup" | "privacy" | "history">();
  const [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState<"connect" | "models" | "explain">();
  const [models, setModels] = useState<ModelOption[]>([]);
  const [model, setModel] = useState("");
  const [session, setSession] = useState<Usage>();
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");
  const [reply, setReply] = useState<{ measurement: string; result: AssistantResult }>();
  const [local, setLocal] = useState<string>();
  const conversation = useConversations(serial, language, () => {
    setQuestion("");
    setReply(undefined);
    setLocal(undefined);
    setError("");
    setBusy(undefined);
    setSession(undefined);
  });
  const input = useRef<HTMLInputElement>(null);
  const key = useRef("");
  const login = useRef(false);
  const accountChosen = useRef(false);
  const current = JSON.stringify([measuredAt, report]);
  const answer = reply && (reply.measurement === current || reply.result.proposal) ? reply.result : undefined;
  const mode = billing === "plan" ? t.plan : t.api;

  useEffect(() => {
    let mounted = true;
    if (localStorage.getItem("codexPaused") !== "yes") {
      void savedCodexSession().then(available => {
        if (mounted && !accountChosen.current && available) setConnected(true);
      }).catch(() => { /* Keep local searches available without the engine. */ });
    }
    return () => { mounted = false; };
  }, []);

  useEffect(() => () => {
    key.current = "";
    if (login.current) void cancelLogin();
  }, []);

  function changeProvider(next: Provider) {
    setProvider(next);
    changeBilling("plan");
    setQuestion("");
  }

  function changeBilling(next: Billing) {
    accountChosen.current = true;
    localStorage.setItem("codexPaused", "yes");
    key.current = "";
    setBilling(next);
    setConnected(false);
    setModels([]);
    setModel("");
    setSession(undefined);
    setReply(undefined);
    setError("");
  }

  async function submit(action: "connect" | "models" | "explain") {
    if (busy || conversation.loading) return;
    const version = conversation.revision.current;
    const active = () => version === conversation.revision.current;
    if (action === "explain" && !question.trim()) {
      setPanel("setup");
      return;
    }
    setError("");
    setBusy(action);
    setPanel(action === "explain" ? undefined : "setup");
    login.current = action === "connect";
    if (action === "connect") accountChosen.current = true;
    if (action === "connect" && billing === "api") key.current = input.current?.value.trim() || "";
    try {
      const start = action === "explain" && goals?.snapshot.current;
      if (start && start.busy) throw "stale";
      const snapshot = action === "explain" && serial ? await conversation.ready() : undefined;
      if (!active()) return;
      async function record(text: string) {
        if (key.current && (text.includes(key.current) || question.includes(key.current))) return;
        await conversation.save(snapshot, question, text);
      }
      if (action === "explain") {
        setLocal(undefined);
        if (serial) {
          const saved = await conversation.ask(question, !!goals).catch(() => { throw "invalid"; });
          if (!active()) return;
          if (saved.status === "answered") {
            setReply(undefined);
            setLocal(saved.answer);
            setQuestion(value => value === question ? "" : value);
            await record(saved.answer);
            return;
          }
        }
        if (!report || (!goals && !connected)) {
          if (serial && !goals) setError("unavailable");
          else setPanel("setup");
          return;
        }
      }
      const result = await requestAssistant(provider, billing, key.current,
        start ? { action: "propose", online: connected, question, report: report!, model: model || undefined,
          criteria: start.criteria, selection_count: start.count }
          : action === "explain" ? { action, question, report: report!, model: model || undefined } : { action });
      if (!active()) return;
      if ((!start || connected) && (result.provider !== provider || result.billing !== billing)) throw "invalid";
      if (action === "connect" && result.status === "connected") {
        localStorage.setItem("codexPaused", billing === "plan" ? "no" : "yes");
        setConnected(true);
        setSession(undefined);
        setReply(undefined);
        setModel("");
        setModels([]);
        setPanel(undefined);
      } else if (action === "models" && result.status === "available" && result.models) {
        setModels(result.models);
        if (!result.models.some(item => item.id === model)) setModel("");
      } else if (action === "explain") {
        if (result.status === "answered" || result.shared) {
          setReply({ measurement: current, result });
          setSession(previous => addUsage(previous, result.usage));
        }
        if (start && goals && result.status === "proposed" && result.proposal) {
          if (result.proposal.action === "explain" && !connected) {
            setPanel("setup");
            return;
          }
          goals.accept(start, question, result.proposal);
          if (!result.shared) setReply(undefined);
          setQuestion(value => value === question ? "" : value);
          await record(conversation.t.edit);
        } else if (result.status !== "answered" || !result.answer) {
          throw result.status;
        } else {
          await record(result.answer);
        }
      } else {
        throw result.status;
      }
    } catch (reason) {
      if (!active()) return;
      if (action === "connect" || reason === "denied" || reason === "credentials") {
        if (reason === "denied" || reason === "credentials") localStorage.setItem("codexPaused", "yes");
        setConnected(false);
        key.current = "";
      }
      setError(typeof reason === "string" && (Object.hasOwn(t.errors, reason) || reason === "unavailable") ? reason : "network");
    } finally {
      if (active()) {
        login.current = false;
        setBusy(undefined);
      }
    }
  }

  const progress = goals?.progress ? t[goals.progress] : busy === "explain" ? t.loading : undefined;
  const setupTitle = connected ? providerName + " · " + (billing === "plan" ? t.connected : t.configured) : t.setup;
  const panelTitle = panel === "privacy" ? t.privacy : setupTitle;
  const alert = error && <p role="alert">{error === "unavailable" ? conversation.t.unavailable : t.errors[error as keyof typeof t.errors]}</p>;
  return <header className="toolbar assistant" onKeyDown={event => {
    if (event.key === "Escape" && !busy) setPanel(undefined);
  }}>
    <div><h1>{title}</h1>
      <div className="assistant-actions">
        {serial && <ConversationButton state={conversation} disabled={busy === "connect" || busy === "models"} toggle={() => {
          if (panel === "history") setPanel(undefined);
          else {
            setPanel("history");
            void conversation.ready();
          }
        }} />}
        <button onClick={() => setPanel(panel === "privacy" ? undefined : "privacy")} disabled={busy === "connect"}>
          <ShieldCheck size={16} />{t.privacy}
        </button>
        <button disabled={!!busy} onClick={() => setPanel(panel === "setup" ? undefined : "setup")}>
          {connected && billing === "plan"
            ? <span className="assistant-connected" role="img" aria-label={t.connected} />
            : <Sparkles size={16} />}
          {busy === "connect" ? t.connecting : connected ? providerName + " · " + mode : t.setup}
          <ChevronDown size={14} />
        </button>
      </div>
    </div>
    {panel === "history" && <Conversations state={conversation} language={language} close={() => setPanel(undefined)} />}
    {panel && panel !== "history" && <section className="assistant-panel" aria-label={panelTitle}>
      <strong>{panelTitle}</strong>
      {connected && panel === "setup" ? <p>{t.tip}</p> : <><p>{t.boundary}</p><small>{t.local}</small></>}
      {panel === "setup" && <>
        {alert}
        <label>{t.provider}
          <select disabled={!!busy} value={provider} onChange={event => changeProvider(event.target.value as Provider)}>
            <option value="codex">Codex</option>
            <option value="claude">Claude</option>
          </select>
        </label>
        {provider === "claude" && <p>{t.unsupported}</p>}
        <label>{t.billing}
          <select disabled={!!busy} value={billing} onChange={event => changeBilling(event.target.value as Billing)}>
            <option value="plan" disabled={provider === "claude"}>{provider === "claude" ? t.choose : t.plan}</option>
            <option value="api">{t.api}</option>
          </select>
        </label>
        {connected ? <>
          <label>{t.model}
            <select value={model} disabled={!!busy} onChange={event => setModel(event.target.value)}>
              <option value="">{t.automatic}</option>
              {models.map(option => <option key={option.id} value={option.id}>{option.name}</option>)}
            </select>
          </label>
          <button disabled={!!busy} onClick={() => void submit("models")}>
            {busy === "models" ? t.checkingModels : t.models}
          </button>
          <small>{t.modelAccess}</small>
          <button disabled={!!busy} onClick={() => { changeBilling(billing); setPanel(undefined); }}>{t.pause}</button>
        </> : <>
          {billing === "api" && <input key={provider} type="password" autoComplete="off" ref={input} aria-label={t.key} placeholder={t.key} />}
          {busy === "connect" ? <button onClick={() => void cancelLogin()}>{t.cancel}</button> :
            <button className="primary" disabled={provider === "claude" && billing === "plan"} onClick={() => void submit("connect")}>
              {billing === "api" ? t.activate : provider === "codex" ? t.connect : t.choose}
            </button>}
        </>}
      </>}
      {busy !== "connect" && <button className="close" aria-label={t.close} onClick={() => setPanel(undefined)}><X size={17} /></button>}
    </section>}
    <form className="goal" data-working={progress && !question ? true : undefined} onSubmit={event => { event.preventDefault(); void submit("explain"); }}>
      <Sparkles size={21} />
      <input placeholder={progress ? "" : t.prompt} aria-label={t.prompt} value={question} maxLength={1600}
        onChange={event => setQuestion(event.target.value)} />
      <span className="request-progress" role="status" aria-atomic="true">
        {progress && <><LoaderCircle size={17} aria-hidden="true" />{progress}</>}
      </span>
      <button className="primary" aria-label={t.send} disabled={!!busy || conversation.loading || !question.trim() || (!report && !serial)}><ArrowUp size={19} /></button>
    </form>
    {conversation.failed && <p role="alert">{conversation.t.error}</p>}
    {panel !== "setup" && alert}
    {local && <div className="assistant-answer">
      <button aria-label={t.close} onClick={() => setLocal(undefined)}><X size={16} /></button>
      <strong>{conversation.t.local}</strong><p>{local}</p>
    </div>}
    {answer && <div className="assistant-answer">
      <button aria-label={t.close} onClick={() => setReply(undefined)}><X size={16} /></button>
      <strong>{answer.provider === "codex" ? "Codex" : "Claude"}</strong><p>{answer.answer}</p>
      <AssistantUsage answer={answer} session={session} language={language} />
    </div>}
  </header>;
}
