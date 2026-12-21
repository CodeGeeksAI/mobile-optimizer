import { invoke } from "@tauri-apps/api/core";
import { useLayoutEffect, useRef, useState } from "react";
import { MessagesSquare, X } from "lucide-react";
import type { FileMeasurement } from "./fileTotals";
import type { Language } from "./i18n";
import { AssistantPhrases } from "./AssistantPhrases";
import { useOperator } from "./OperatorSession";

const copy = {
  en: {
    title: "Conversations", save: "Save conversations on this Mac", off: "History off",
    start: "New conversation", temporary: "Temporary chat", empty: "No saved conversations.",
    customer: "This conversation stays in memory during the customer session. Messages never teach professional shortcuts.",
    policy: "Temporary chats and new messages with history off stay in memory. Turning history off keeps earlier conversations. Local deletion leaves activity, preferences and provider retention unchanged.",
    review: "Reopen one of the last 20 views to check the files again. Earlier messages, marks and approvals are never replayed.",
    reopen: "Return to view", tooLarge: "Over 50,000 results. Repeat the search to review them.",
    remove: "Delete conversation", confirm: "Delete from this Mac", cancel: "Cancel", close: "Close",
    error: "Couldn’t read or save this conversation. Check local storage and reopen the list.",
    example: "Try “What changed yesterday?” or “How much free space did I have on 2026-03-01?”",
    edit: "Suggested a view or selection change. No file operation approved.",
    local: "Local records", invalid: "Check the saved results and use dates in YYYY-MM-DD format.",
    unavailable: "Ask about local activity or saved space. Connect the phone for a new measurement.",
  },
  it: {
    title: "Conversazioni", save: "Salva le conversazioni su questo Mac", off: "Cronologia disattivata",
    start: "Nuova conversazione", temporary: "Chat temporanea", empty: "Nessuna conversazione salvata.",
    customer: "Questa chat resta in memoria durante la sessione cliente. I messaggi non creano scorciatoie professionali.",
    policy: "Le chat temporanee e i nuovi messaggi con cronologia disattivata restano in memoria. Disattivare la cronologia conserva le conversazioni precedenti. L’eliminazione locale lascia invariati attività, preferenze e tempi di conservazione del fornitore.",
    review: "Riapri una delle ultime 20 viste per ricontrollare i file. Messaggi, selezioni e approvazioni precedenti non vengono riutilizzati.",
    reopen: "Torna alla vista", tooLarge: "Oltre 50.000 risultati. Ripeti la ricerca per rivederli.",
    remove: "Elimina conversazione", confirm: "Elimina dal Mac", cancel: "Annulla", close: "Chiudi",
    error: "Impossibile leggere o salvare la conversazione. Controlla lo spazio locale e riapri l’elenco.",
    example: "Prova “Cosa è cambiato ieri?” o “Quanto spazio libero avevo il 2026-03-01?”",
    edit: "Proposta di modifica alla vista o alla selezione. Nessuna operazione sui file approvata.",
    local: "Dati locali", invalid: "Controlla i risultati salvati e usa date nel formato AAAA-MM-GG.",
    unavailable: "Chiedi delle attività locali o dello spazio salvato. Collega il telefono per una nuova misura.",
  },
};

export type LocalAnswer =
  | { status: "answered" | "redirect"; answer: string }
  | { status: "help"; answer: string; capabilities: Record<"files" | "storage", { available: boolean }> };

type LocalView = NonNullable<FileMeasurement["view"]>;
type Summary = { number: number; count: number; category: string | null; extensions: string[] };
type Turn = { time: string; question: string; answer: string; summary?: Summary; view?: LocalView };
type Revisit = { status: "revisit"; number: number; view?: LocalView };
type History = {
  history: boolean;
  conversations: { id: string; updated: string; count: number }[];
  id: string | null;
  turns: Turn[];
};
type Request =
  | { action: "list" }
  | { action: "history"; enabled: boolean }
  | { action: "open" | "delete"; id: string }
  | { action: "append"; id: string | null; question: string; answer: string; view?: LocalView };

export function useConversations(serial: string | undefined, language: Language, clear: () => void) {
  const t = copy[language];
  const operator = useOperator();
  const [chat, setChat] = useState<History | undefined>(operator
    ? { history: false, conversations: [], id: null, turns: [] } : undefined);
  const [temporary, setTemporary] = useState(operator);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const revision = useRef(0);
  useLayoutEffect(() => () => { revision.current++; }, [serial]);

  async function load(request: Request) {
    const version = revision.current;
    setLoading(true);
    setFailed(false);
    try {
      const result = await invoke<History>("conversation", { serial, request });
      if (version === revision.current) {
        setChat(result);
        return result;
      }
    } catch {
      if (version === revision.current) setFailed(true);
    } finally {
      if (version === revision.current) setLoading(false);
    }
  }

  function change(request: Exclude<Request, { action: "append" | "list" }> | "new" | "temporary") {
    revision.current++;
    clear();
    setTemporary(operator || request === "temporary");
    setChat(old => old && { ...old, turns: [], id: null });
    if (typeof request !== "string") void load(request);
  }

  async function save(snapshot: History | undefined, question: string, answer: string, view?: LocalView) {
    if (!serial || !snapshot) return;
    if (view && view.files.length > 50_000) {
      answer += " " + t.tooLarge;
      view = undefined;
    }
    if (temporary || !snapshot.history) {
      const turn: Turn = { question, answer, time: new Date().toISOString(), view };
      if (view) turn.summary = { number: snapshot.turns.length + 1, count: view.files.length,
        category: view.criteria.category, extensions: view.criteria.extensions ?? [] };
      const turns = [...snapshot.turns, turn];
      const oldest = turns.filter(item => item.summary).at(-21);
      if (oldest) turns[turns.indexOf(oldest)] = { ...oldest, summary: undefined, view: undefined };
      setChat({ ...snapshot, turns });
      return;
    }
    await load({ action: "append", id: snapshot.id, question, answer, view });
  }

  async function ask(question: string, connected: boolean) {
    // Temporary snapshots stay in this component. The local resolver only
    // needs their index entries, never the old question, answer or file list.
    const views = temporary || chat?.history === false ? chat?.turns.flatMap(turn => turn.view && turn.summary ? [turn.summary] : []) : undefined;
    const reply = await invoke<LocalAnswer | Revisit | { status: "unhandled"; investigating?: boolean }>(
      "ask_history", { serial, question, connected, id: chat?.id, views },
    );
    if (reply.status === "revisit") {
      const turn = chat?.turns[reply.number - 1];
      if (!turn?.summary || turn.summary.number !== reply.number) throw "unrecoverable";
      return { ...reply, view: turn.view ?? reply.view };
    }
    return reply;
  }

  return { chat, t, operator, temporary, change, loading, failed, save, ask, revision,
    ready: () => chat && !failed ? Promise.resolve(chat) : load({ action: "list" }) };
}

type Controller = ReturnType<typeof useConversations>;

export function ConversationButton({ state, toggle, disabled }: { state: Controller; toggle: () => void; disabled: boolean }) {
  const { t, chat, temporary } = state;
  return <button disabled={state.loading || disabled} onClick={toggle}>
    <MessagesSquare size={16} />{temporary ? t.temporary : chat?.history === false ? t.off : t.title}
  </button>;
}

export function Conversations({ state, close, language, reopen, serial, meaning }: {
  state: Controller; close: () => void; language: Language; reopen?: (question: string) => void;
  serial?: string; meaning?: string;
}) {
  const { chat, t, operator, change } = state;
  const [confirm, setConfirm] = useState(false);
  return <section className="assistant-panel conversations" aria-label={t.title}>
    <strong>{t.title}</strong>
    <button className="close" aria-label={t.close} onClick={close}><X size={17} /></button>
    <small>{operator ? t.customer : t.policy}</small>
    {chat && <fieldset disabled={state.loading}>
      {!operator && <label><input type="checkbox" checked={chat.history} onChange={event => {
        setConfirm(false);
        change({ action: "history", enabled: event.target.checked });
      }} />{t.save}</label>}
      <div>
        <button onClick={() => { change("new"); close(); }}>{t.start}</button>
        {!operator && <button onClick={() => { change("temporary"); close(); }}>{t.temporary}</button>}
      </div>
      {serial && (operator || !state.temporary) && <AssistantPhrases key={state.revision.current}
        serial={serial} language={language} meaning={meaning} professional={operator} />}
      <small>{t.example}</small>
      {!chat.conversations.length ? !operator && <small>{t.empty}</small> :
        <select aria-label={t.title} value={chat.id ?? ""} onChange={event => {
          setConfirm(false);
          change({ action: "open", id: event.target.value });
        }}>
          <option value="" disabled>{t.title}</option>
          {chat.conversations.map(row => <option key={row.id} value={row.id}>
            {new Date(row.updated).toLocaleString(language)} · {row.count}
          </option>)}
        </select>}
      {chat.id && (confirm ? <div>
        <button onClick={() => { change({ action: "delete", id: chat.id! }); setConfirm(false); }}>{t.confirm}</button>
        <button onClick={() => setConfirm(false)}>{t.cancel}</button>
      </div> : <button onClick={() => setConfirm(true)}>{t.remove}</button>)}
      {!!chat.turns.length && <small>{t.review}</small>}
      {chat.turns.map((turn, index) => <article key={index}>
        <small>{new Date(turn.time).toLocaleString(language)}</small>
        <strong>{turn.question}</strong>
        <p>{turn.answer}</p>
        {turn.summary && reopen && <button onClick={() => reopen(t.reopen + " " + turn.summary!.number)}>
          {t.reopen} {turn.summary.number} · {turn.summary.count} {language === "en" && turn.summary.count !== 1 ? "files" : "file"}
        </button>}
      </article>)}
    </fieldset>}
  </section>;
}
