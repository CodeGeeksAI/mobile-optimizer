import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowUp, ChevronDown, LoaderCircle, ShieldCheck, Sparkles, Square, X } from "lucide-react";
import { type Billing, type Measurement, type AssistantResult, type ModelOption, type Provider, cancelAssistant, cancelLogin, requestAssistant, savedCodexSession } from "./assistantBridge";
import { AssistantPause, useAssistantBudget } from "./AssistantBudget";
import { AssistantUsage } from "./AssistantUsage";
import { AssistantClarification, type Clarification } from "./AssistantClarification";
import { AssistantDisclosure, type Disclosure } from "./AssistantDisclosure";
import { AssistantInvestigation, type Investigation } from "./AssistantInvestigation";
import type { Language } from "./i18n";
import { fileAnswer, gapDescription, type FileMeasurement } from "./fileTotals";
import { questionLanguage } from "./questionLanguage";
import { useOperator } from "./OperatorSession";
import type { Goals } from "./useGoals";
import { type LocalAnswer, ConversationButton, Conversations, useConversations } from "./Conversations";
import "./assistant.css";

const copy = {
  en: {
    help: "Phone assistant", files: "Browse files", storage: "Check storage",
    provider: "Provider", choose: "Choose billing", unsupported: "Claude Code handles subscription sign-in in its official client. Embedded Claude uses a developer key from Claude Console, billed to its owner.",
    configured: "Key configured", tip: "File searches run locally. For an AI response, try “What percentage of storage is free?”",
    connected: "Connected", connecting: "Connecting…", pause: "Use local features only",
    setup: "Connect assistant", privacy: "Privacy", api: "Personal API key · billed separately",
    plan: "ChatGPT plan or credits", billing: "Billing", key: "Personal API key",
    connect: "Continue with ChatGPT", activate: "Use key for this session", cancel: "Cancel",
    stop: "Stop request", interpreting: "Interpreting your request…", preparing: "Preparing review…",
    investigating: "Checking the phone locally…",
    replace: "This request would replace the current plan. Continue?", keepPlan: "Keep plan", replacePlan: "Replace plan",
    scanning: "Scanning the phone…", filtering: "Finding matching files…", selecting: "Updating selection…",
    latest: "Finding the most recent files…", largest: "Finding the largest files…", largestVideos: "Finding the largest videos…",
    prompt: "Show files, select photos or ask about storage", send: "Send question", close: "Close", loading: "Waiting for a response…",
    boundary: "Simple searches stay local. Once connected, routine questions may include total and free bytes, category totals, coverage and measurement time. You can review possible personal details before sending. Detection is imperfect. Avoid private information. File lists, previews, media and phone identity stay here.",
    local: "You can keep browsing without an AI account.", reconnect: "Reconnect",
    model: "Model for future requests", automatic: "Automatic", models: "Load model options",
    checkingModels: "Loading model options…", modelAccess: "The provider checks access when you send a request.",
    errors: {
      stopped: "Request stopped. Edit the question or send it again.",
      scanCancelled: "Scan cancelled. Try the search again when ready.",
      scanFailed: "Scan interrupted. Check the phone connection and scan again.",
      oversized: "Shorten the question to 1,600 characters or fewer and try again.",
      malformed: "The response was unreadable. Try again or use the file filters.",
      clarify: "Try a file search like “Show the 5 largest videos” or ask “How much space is free?”.",
      content: "I can’t recognize what a photo or video shows. Keep the other conditions and specify a file name to search for. No media was shared.",
      message: "A file date cannot prove when a message arrived. Try the app file date instead.",
      unrecoverable: "I can’t verify those exact files. Reconnect this phone or run a fresh search?",
      stale: "Your view has changed. Send the request again to use the latest selection.",
      nothing: "There’s no selection or filter edit to undo.",
      disconnected: "This account is unavailable. Reconnect or use the local file filters.",
      credentials: "Enter a personal key or use the local file filters.", denied: "Access denied or expired. Reconnect or browse files locally.",
      limit: "Usage limit reached. Try later with this account.",
      prerequisite: "Check that a browser and OpenSSL are installed.", cancelled: "Connection cancelled.",
      rejected: "The provider could not complete this request. Check the selected model or use local file filters.", private: "Remove paths, credentials, transcripts and phone identifiers.",
      invalid: "Check your question and storage report.", network: "Connection failed. Check your network or browse files locally.",
    },
  },
  it: {
    help: "Assistente telefono", files: "Sfoglia file", storage: "Controlla spazio",
    provider: "Fornitore", choose: "Scegli fatturazione", unsupported: "L’accesso in abbonamento avviene nel client ufficiale Claude Code. Qui Claude richiede una chiave per sviluppatori di Claude Console con costi a carico del titolare.",
    configured: "Chiave configurata", tip: "Le ricerche di file sono locali. Per una risposta AI prova «Che percentuale di spazio è libera?».",
    connected: "Collegato", connecting: "Connessione in corso…", pause: "Usa solo funzioni locali",
    setup: "Collega assistente", privacy: "Privacy", api: "Chiave API personale · costo a consumo",
    plan: "Piano o crediti ChatGPT", billing: "Fatturazione", key: "Chiave API personale",
    connect: "Continua con ChatGPT", activate: "Usa la chiave per questa sessione", cancel: "Annulla",
    stop: "Interrompi richiesta", interpreting: "Interpretazione della richiesta…", preparing: "Preparazione della revisione…",
    investigating: "Controllo locale del telefono…",
    replace: "La richiesta sostituirebbe il piano attuale. Vuoi continuare?", keepPlan: "Mantieni piano", replacePlan: "Sostituisci piano",
    scanning: "Scansione del telefono…", filtering: "Ricerca dei file…", selecting: "Aggiornamento della selezione…",
    latest: "Ricerca dei file più recenti…", largest: "Ricerca dei file più grandi…", largestVideos: "Ricerca dei video più grandi…",
    prompt: "Mostra file, seleziona foto o chiedi dello spazio", send: "Invia domanda", close: "Chiudi", loading: "In attesa di una risposta…",
    boundary: "Le ricerche semplici restano in locale. Una volta collegato, l’assistente può ricevere domande comuni, byte totali e liberi, totali per categoria, copertura e data della misura. Puoi controllare i possibili dati personali prima dell’invio. Il rilevamento è imperfetto. Evita informazioni private. Elenco dei file, anteprime, contenuti e identità del telefono restano qui.",
    local: "Puoi continuare a navigare senza un account AI.", reconnect: "Ricollega",
    model: "Modello per le prossime richieste", automatic: "Automatico", models: "Carica i modelli",
    checkingModels: "Caricamento dei modelli…", modelAccess: "Il fornitore verifica l’accesso quando invii una richiesta.",
    errors: {
      stopped: "Richiesta interrotta. Modifica la domanda o inviala di nuovo.",
      scanCancelled: "Scansione annullata. Puoi ripetere la ricerca.",
      scanFailed: "Scansione interrotta. Controlla la connessione del telefono e riprova.",
      oversized: "Riduci la domanda a un massimo di 1.600 caratteri e riprova.",
      malformed: "Risposta illeggibile. Riprova o usa i filtri dei file.",
      clarify: "Prova una ricerca come «Mostrami i 5 video più grandi» oppure chiedi «Quanto spazio ho libero?».",
      content: "Non posso riconoscere il contenuto di foto o video. Mantieni gli altri criteri e specifica un nome di file da cercare. Nessun contenuto è stato condiviso.",
      message: "La data del file non prova quando è arrivato il messaggio. Prova la data del file dell’app.",
      unrecoverable: "Non posso verificare esattamente quei file. Vuoi ricollegare il telefono o ripetere la ricerca?",
      stale: "La vista è cambiata. Ripeti la richiesta per usare la selezione aggiornata.",
      nothing: "Non ci sono modifiche da annullare per selezione o filtri.",
      disconnected: "Account non disponibile. Ricollegalo o usa i filtri locali.",
      credentials: "Inserisci una chiave personale o usa i filtri locali.", denied: "Accesso negato o scaduto. Ricollega l’account o sfoglia i file in locale.",
      limit: "Limite di utilizzo raggiunto. Riprova più tardi con questo account.",
      prerequisite: "Verifica che siano installati un browser e OpenSSL.", cancelled: "Connessione annullata.",
      rejected: "Il fornitore non ha completato la richiesta. Controlla il modello selezionato o usa i filtri locali.", private: "Rimuovi percorsi, credenziali, conversazioni e identificativi del telefono.",
      invalid: "Controlla la domanda e il report sullo spazio.", network: "Connessione non riuscita. Controlla la rete o sfoglia i file in locale.",
    },
  },
};

function validAnswer(text: unknown): text is string {
  return typeof text === "string" && !!text.trim() && Array.from(text).length <= 64000;
}

type Props = { serial?: string; language: Language; title: string; report?: Measurement; measuredAt?: string; goals?: Goals };

export function Assistant(props: Props) {
  return <PhoneAssistant key={props.serial} {...props} />;
}

function PhoneAssistant({ serial, language, title, report, measuredAt, goals }: Props) {
  const t = copy[language];
  const operator = useOperator();
  const [provider, setProvider] = useState<Provider>("codex");
  const providerName = provider === "codex" ? "Codex" : "Claude";
  const [billing, setBilling] = useState<Billing>("plan");
  const [panel, setPanel] = useState<"setup" | "privacy" | "history">();
  const [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState<"connect" | "models" | "explain">();
  const [models, setModels] = useState<ModelOption[]>([]);
  const [model, setModel] = useState("");
  const budget = useAssistantBudget();
  const [draft, setQuestion] = useState("");
  const [meaning, setMeaning] = useState<string>();
  const [disclosure, setDisclosure] = useState<Disclosure>();
  const [clarification, setClarification] = useState<Clarification>();
  const [error, setError] = useState("");
  const [phase, setPhase] = useState<"interpreting" | "investigating" | "loading">("interpreting");
  const [replyLanguage, setReplyLanguage] = useState(language);
  const requestId = useRef<string | undefined>(undefined);
  function interrupt() {
    setMeaning(undefined);
    setDisclosure(undefined);
    setClarification(undefined);
    const id = requestId.current;
    requestId.current = undefined;
    if (id) void cancelAssistant(id).catch(() => { /* Late results are still ignored. */ });
  }

  function stop() {
    budget.dismiss();
    interrupt();
    goals?.stop();
    setBusy(undefined);
    setError("stopped");
  }
  const [reply, setReply] = useState<{ measurement: string; result: AssistantResult }>();
  const [local, setLocal] = useState<LocalAnswer | Investigation | { status: "measurement"; answer: string }>();
  useLayoutEffect(() => {
    setLocal(value => value?.status === "measurement" ? undefined : value);
    setReply(value => value?.result.proposal ? undefined : value);
  }, [goals?.fileRevision]);
  const conversation = useConversations(serial, language, () => {
    interrupt();
    goals?.changeConversation();
    setQuestion("");
    setReply(undefined);
    setLocal(undefined);
    setError("");
    setBusy(undefined);
    budget.reset();
  });
  const input = useRef<HTMLInputElement>(null);
  const key = useRef("");
  const login = useRef(false);
  const accountChosen = useRef(false);
  const current = JSON.stringify([measuredAt, report]);
  const latestMeasurement = useRef(current);
  useLayoutEffect(() => { latestMeasurement.current = current; }, [current]);
  const answer = reply && (reply.measurement === current || reply.result.proposal) ? reply.result : undefined;
  const mode = billing === "plan" ? t.plan : t.api;

  useEffect(() => {
    let mounted = true;
    if (!operator && localStorage.getItem("codexPaused") !== "yes") {
      void savedCodexSession().then(available => {
        if (mounted && !accountChosen.current && available) setConnected(true);
      }).catch(() => { /* Keep local searches available without the engine. */ });
    }
    return () => { mounted = false; };
  }, []);

  useEffect(() => () => {
    interrupt();
    key.current = "";
    if (login.current) void cancelLogin();
  }, []);

  function changeProvider(next: Provider) {
    setProvider(next);
    changeBilling("plan");
    setQuestion("");
  }

  function changeBilling(next: Billing) {
    setDisclosure(undefined);
    accountChosen.current = true;
    if (!operator) localStorage.setItem("codexPaused", "yes");
    key.current = "";
    setBilling(next);
    setConnected(false);
    setModels([]);
    setModel("");
    budget.reset();
    setReply(undefined);
    setError("");
  }

  async function submit(action: "connect" | "models" | "explain", consent?: string, choice?: string,
    revisit?: string, review?: FileMeasurement["view"]) {
    const question = revisit ?? choice ?? draft;
    if (busy === "connect" || busy === "models" || conversation.loading) return;
    if (action === "explain" && !question.trim()) {
      setPanel("setup");
      return;
    }
    setDisclosure(undefined);
    const version = conversation.revision.current;
    const id = action === "explain" ? crypto.randomUUID() : undefined;
    if (id) {
      interrupt();
      goals?.stop();
      // Keep the last valid file list on failure, never its response above a new question.
      setLocal(undefined);
      setReply(undefined);
      // Retrying the same provider question keeps its token receipt, even on model rejection.
      if (!budget.pending && budget.details?.shared?.question !== question) budget.local();
      requestId.current = id;
    }
    const respondingIn = id ? questionLanguage(question, language) : language;
    setReplyLanguage(respondingIn);
    const active = () => version === conversation.revision.current && id === requestId.current;
    const start = action === "explain" && goals?.snapshot.current;
    const changed = () => (start && start !== goals?.snapshot.current) ||
      (id && (latestMeasurement.current !== current || (serial && report && report.serial !== serial)));
    setError("");
    setPhase("interpreting");
    setBusy(action);
    setPanel(action === "explain" ? undefined : "setup");
    login.current = action === "connect";
    if (action === "connect") accountChosen.current = true;
    if (action === "connect" && billing === "api") key.current = input.current?.value.trim() || "";
    let snapshot: typeof conversation.chat;
    async function record(text: string, view?: FileMeasurement["view"]) {
      // The result is already visible. Stop must never imply rollback.
      setBusy(undefined);
      if (consent || (key.current && (text.includes(key.current) || question.includes(key.current)))) return;
      await conversation.save(snapshot, question, text, view);
    }
    try {
      const limits = id ? budget.options(question, current, start || undefined) : {};
      if (choice && (!clarification || clarification.snapshot !== start)) throw "stale";
      if (consent && (disclosure?.id !== consent || disclosure.snapshot !== start ||
          disclosure.measurement !== current || disclosure.question !== question)) throw "stale";
      if (id && (question.length > 3200 || Array.from(question).length > 1600)) throw "oversized";
      if (id && /[\p{Cc}\p{Cf}\p{Cs}]/u.test(question)) throw "invalid";
      if (start && start.busy) throw "stale";
      if (review && (local?.status !== "investigated" || local.snapshot !== start)) throw "stale";
      const saved = review ? { status: "revisit" as const, view: review } : action === "explain" && (serial || !report)
        ? await conversation.ask(question, !!goals || !!report && !report.historical).catch(reason => { throw reason === "unrecoverable" ? reason : "invalid"; }) : undefined;
      if (!active()) return;
      if (changed()) throw "stale";
      if (revisit && saved?.status === "unhandled") throw "unrecoverable";
      if (saved && saved.status !== "unhandled" && saved.status !== "revisit") {
        if (!validAnswer(saved.answer)) throw "malformed";
        setReply(undefined);
        budget.local();
        setLocal(saved);
        setQuestion(value => value === question ? "" : value);
        // Guidance never starts a conversation or records unrelated prompts.
        if (saved.status !== "answered") return;
      }
      snapshot = action === "explain" && serial ? await conversation.ready() : undefined;
      if (!active()) return;
      if (changed()) throw "stale";
      if (action === "explain") {
        if (saved?.status === "revisit") {
          if (!start || !goals || !saved.view) throw "unrecoverable";
          const measurement = await goals.accept(start, question,
            { action: "show", criteria: saved.view.criteria }, saved.view, true);
          if (!active()) return;
          if (!measurement) throw "unrecoverable";
          const text = fileAnswer(measurement, respondingIn);
          setQuestion(value => value === question ? "" : value);
          setReply(undefined);
          budget.local();
          setLocal({ status: "measurement", answer: text });
          await record(text, measurement.view);
          return;
        }
        if (saved?.status === "answered") {
          await record(saved.answer);
          return;
        }
        if (!report || (!goals && !connected)) {
          if (serial && !goals) setError("unavailable");
          else setPanel("setup");
          return;
        }
      }
      if (saved?.status === "unhandled" && saved.investigating) setPhase("investigating");
      else if (id && connected) setPhase("loading");
      const result = await requestAssistant(provider, billing, key.current,
        start ? { action: "propose", online: connected, question, report: report!, model: model || undefined, consent, ...limits,
          criteria: start.criteria, selection_count: start.count, visible_count: start.visibleCount,
          same_set: start.sameSet, previous_question: clarification?.snapshot === start ? clarification.question : undefined }
          : action === "explain" ? { action, question, report: report!, model: model || undefined, consent, ...limits } : { action }, id);
      if (!active()) return;
      if (changed()) throw "stale";
      if (!result || typeof result.status !== "string") throw "malformed";
      if ((!start || connected) && (result.provider !== provider || result.billing !== billing)) throw "invalid";
      if (action === "connect" && result.status === "connected") {
        if (!operator) localStorage.setItem("codexPaused", billing === "plan" ? "no" : "yes");
        setConnected(true);
        budget.reset();
        setReply(undefined);
        setModel("");
        setModels([]);
        setPanel(undefined);
      } else if (action === "models" && result.status === "available" && result.models) {
        setModels(result.models);
        if (model && !result.models.some(item => item.id === model)) {
          budget.dismiss();
          setModel("");
        }
      } else if (action === "explain") {
        if (budget.account(result, question, current, start || undefined)) {
          setReply(undefined);
          setLocal(undefined);
          return;
        }
        if (start && (result.status === "clarify" || result.status === "content") && result.choices) {
          if (!validAnswer(result.answer) || !Array.isArray(result.choices) || !result.choices.length ||
              result.choices.some(item => !validAnswer(item?.label) || !validAnswer(item?.reply))) throw "malformed";
          setReply(undefined);
          setLocal(undefined);
          setClarification({ snapshot: start, question, answer: result.answer, choices: result.choices });
          setQuestion(value => value === question ? "" : value);
          await record(result.answer);
          return;
        }
        if (result.status === "investigated") {
          const details = result.investigation;
          if (!start || result.shared || result.budget?.calls !== 0 || !validAnswer(result.answer) ||
              !details?.checks || !["slowness", "reclaim"].includes(details.kind)) throw "malformed";
          setQuestion(value => value === question ? "" : value);
          setReply(undefined);
          setLocal({ status: "investigated", question, answer: result.answer, details, snapshot: start, language: respondingIn });
          await record(result.answer);
          return;
        }
        if (result.status === "preview") {
          if (!connected || !result.disclosure_id || !result.recipient || !result.shared || !validAnswer(result.shared.question) ||
              (result.model ?? "") !== model) throw "malformed";
          setDisclosure({ id: result.disclosure_id, host: result.recipient, shared: result.shared, measurement: current,
            snapshot: start || undefined, question });
          return;
        }
        if (start && goals && result.status === "proposed" && result.proposal) {
          if (result.shared && !["show", "select", "narrow"].includes(result.proposal.action)) throw "clarify";
          if (result.proposal.action === "explain" && !connected) {
            setPanel("setup");
            return;
          }
          const measurement = await goals.accept(start, question, result.proposal, undefined, result.learned);
          if (!active()) return;
          if (!operator && !conversation.temporary && !result.learned && !clarification &&
              "criteria" in result.proposal && result.proposal.criteria && !result.proposal.criteria.name &&
              ["show", "total", "select", "prepare"].includes(result.proposal.action)) setMeaning(question);
          setQuestion(value => value === question ? "" : value);
          if (measurement) {
            const text = fileAnswer(measurement, result.proposal.action === "measure" && clarification ?
              questionLanguage(clarification.question, respondingIn) : respondingIn);
            if (result.shared) {
              setLocal(undefined);
              setReply({ measurement: current, result: { ...result, answer: text } });
            } else {
              setReply(undefined);
              setLocal({ status: "measurement", answer: text });
            }
            await record(text, measurement.view);
            return;
          }
        } else if (result.status === "answered") {
          if (!validAnswer(result.answer)) throw "malformed";
        } else {
          throw result.status === "proposed" ? "malformed" : result.status;
        }
        setLocal(undefined);
        if (result.status === "answered" || result.shared) {
          setReply({ measurement: current, result });
        } else setReply(undefined);
        await record(result.answer ?? conversation.t.edit);
      } else {
        throw result.status;
      }
    } catch (reason) {
      if (!active()) return;
      if (reason === "kept") return;
      if (reason === "stale" || changed()) budget.dismiss();
      if (changed() && !["stopped", "unrecoverable", "scanCancelled", "scanFailed"].includes(String(reason))) {
        setError("stale");
        return;
      }
      const accountUnavailable = reason === "disconnected" || reason === "denied" || reason === "credentials";
      if (action === "connect" || accountUnavailable) {
        if (accountUnavailable && !operator) localStorage.setItem("codexPaused", "yes");
        setConnected(false);
        key.current = "";
      }
      const code = typeof reason === "string" && (Object.hasOwn(t.errors, reason) || reason === "unavailable") ? reason : "network";
      setError(code);
      if (id && snapshot && !accountUnavailable && !["private", "invalid", "unavailable"].includes(code)) {
        await record(copy[respondingIn].errors[code as keyof typeof t.errors]);
      }
    } finally {
      if (active()) {
        requestId.current = undefined;
        login.current = false;
        setBusy(undefined);
      }
    }
  }

  const interpreting = t[phase];
  const sameReceipt = budget.details?.status === "answered" && budget.details.shared?.question === draft;
  const replacement = goals?.replacement === "ask" ? copy[goals.request?.question ? replyLanguage : language] : undefined;
  const progress = replacement || goals?.partial ? undefined : goals?.progress ? t[goals.progress] : busy === "explain" ? interpreting : undefined;
  const setupTitle = connected ? providerName + " · " + (billing === "plan" ? t.connected : t.configured) : t.setup;
  const panelTitle = panel === "privacy" ? t.privacy : setupTitle;
  const alert = error && <p role="alert">{error === "unavailable" ? conversation.t.unavailable : copy[replyLanguage].errors[error as keyof typeof t.errors]}</p>;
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
    {panel === "history" && <Conversations state={conversation} language={language} close={() => setPanel(undefined)}
      serial={serial} meaning={operator ? undefined : meaning}
      reopen={goals ? question => void submit("explain", undefined, undefined, question) : undefined} />}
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
          <label>{language === "it" ? "Limite di token per richiesta" : "Token limit per request"}
            <input type="number" min={1} max={1000000} value={budget.limit || ""} disabled={!!busy}
              onChange={event => budget.setLimit(Math.max(0, Math.min(1000000, Math.trunc(Number(event.target.value)))))}
              onBlur={() => { if (!budget.limit) budget.setLimit(10000); }} />
          </label>
          {billing === "plan" && <small>{language === "it" ?
            "Con ChatGPT il limite è stimato. Il consumo effettivo può essere superiore." :
            "The ChatGPT plan limit is estimated. Actual usage can be higher."}</small>}
          <label>{t.model}
            <select value={model} disabled={!!busy} onChange={event => { setDisclosure(undefined); budget.dismiss(); setModel(event.target.value); }}>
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
    <form className="goal" autoComplete="off" data-working={progress && !draft ? true : undefined} onSubmit={event => { event.preventDefault(); void submit("explain"); }}>
      <Sparkles size={21} />
      <input placeholder={progress ? "" : t.prompt} aria-label={t.prompt} value={draft}
        onChange={event => { setDisclosure(undefined); budget.dismiss(); setQuestion(event.target.value); }} />
      <span className="request-progress" role="status" aria-atomic="true">
        {progress && <><LoaderCircle size={17} aria-hidden="true" />{progress}</>}
      </span>
      {progress && <button type="button" className="stop-request" onClick={stop}><Square size={15} />{t.stop}</button>}
      <button className="primary" aria-label={t.send} disabled={busy === "connect" || busy === "models" || conversation.loading || !draft.trim()}><ArrowUp size={19} /></button>
    </form>
    {clarification && clarification.snapshot === goals?.snapshot.current &&
      <AssistantClarification question={clarification} cancel={t.cancel} dismiss={() => setClarification(undefined)}
        choose={reply => void submit("explain", undefined, reply)} />}
    {disclosure && disclosure.question === draft && disclosure.measurement === current &&
      disclosure.snapshot === goals?.snapshot.current &&
      <AssistantDisclosure language={replyLanguage} host={disclosure.host} shared={disclosure.shared}
        recipient={[provider === "codex" ? "OpenAI · Codex" : "Anthropic · Claude", mode, model || t.automatic].join(" · ")}
        decline={() => setDisclosure(undefined)} allow={() => void submit("explain", disclosure.id)} />}
    {budget.pending && !busy && !disclosure && budget.pending.question === draft &&
      <AssistantPause pending={budget.pending} language={replyLanguage} cancel={t.cancel} dismiss={budget.dismiss}
        resume={() => void submit("explain")} />}
    {goals?.partial && <section className="plan-replacement" role="alert">
      <span>{fileAnswer(goals.partial.measurement, replyLanguage, true)} {gapDescription(goals.partial.measurement, replyLanguage)}</span>
      <div className="assistant-actions">
        <button onClick={goals.partial.review}>{replyLanguage === "it" ? "Rivedi solo i file trovati" : "Review found files only"}</button>
        <button onClick={goals.partial.rescan}>{replyLanguage === "it" ? "Ripeti scansione" : "Scan again"}</button>
        <button onClick={() => goals.finish("kept")}>{t.cancel}</button>
      </div>
    </section>}
    {replacement && goals && <section className="plan-replacement" role="alert">
      <span>{replacement.replace}</span>
      <div className="assistant-actions">
        <button onClick={() => goals.finish("kept")}>{replacement.keepPlan}</button>
        <button onClick={() => goals.setReplacement("replace")}>{replacement.replacePlan}</button>
      </div>
    </section>}
    {conversation.failed && <p role="alert">{conversation.t.error}</p>}
    {panel !== "setup" && alert}
    {local && <div className="assistant-answer">
      <button aria-label={t.close} onClick={() => { budget.local(); setLocal(undefined); }}><X size={16} /></button>
      {local.status === "investigated" ?
        <AssistantInvestigation result={local} disabled={!!busy || !!draft}
          review={view => void submit("explain", undefined, undefined, local.question, view)}
          edit={() => setQuestion(local.question)} /> :
        <>
          {local.status !== "measurement" && <strong>{local.status === "answered" ? conversation.t.local : t.help}</strong>}
          <p>{local.answer}</p>
        </>}
      {local.status === "help" && goals && <div className="assistant-actions">
        {(["files", "storage"] as const).map(view => local.capabilities[view].available &&
          <button key={view} disabled={!!busy || goals.snapshot.current.busy} onClick={() => {
            goals.accept(goals.snapshot.current, "", { action: "navigate", view });
            setLocal(undefined);
          }}>{t[view]}</button>)}
      </div>}
    </div>}
    {answer && <div className="assistant-answer">
      <button aria-label={t.close} onClick={() => { budget.local(); setReply(undefined); }}><X size={16} /></button>
      <strong>{answer.provider === "codex" ? "Codex" : "Claude"}</strong><p>{answer.answer}</p>
    </div>}
    {(answer || local || clarification || budget.pending || budget.details?.status === "proposed" || sameReceipt) &&
      <AssistantUsage answer={budget.details} session={budget.session} language={language} />}
  </header>;
}
