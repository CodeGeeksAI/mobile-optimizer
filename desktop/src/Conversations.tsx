import { invoke } from "@tauri-apps/api/core";
import { useLayoutEffect, useRef, useState } from "react";
import { MessagesSquare, X } from "lucide-react";
import type { Language } from "./i18n";

const copy = {
  en: {
    title: "Conversations", save: "Save conversations on this Mac", off: "History off",
    start: "New conversation", temporary: "Temporary chat", empty: "No saved conversations.",
    policy: "Temporary chats and new messages with history off stay in memory. Turning history off keeps earlier conversations. Local deletion leaves activity, preferences and provider retention unchanged.",
    review: "Past text only. Continuing uses the current view. Earlier messages stay on this Mac.",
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
    policy: "Le chat temporanee e i nuovi messaggi con cronologia disattivata restano in memoria. Disattivare la cronologia conserva le conversazioni precedenti. L’eliminazione locale lascia invariati attività, preferenze e tempi di conservazione del fornitore.",
    review: "Solo testo storico. Per continuare si usa la vista attuale. I messaggi precedenti restano sul Mac.",
    remove: "Elimina conversazione", confirm: "Elimina dal Mac", cancel: "Annulla", close: "Chiudi",
    error: "Impossibile leggere o salvare la conversazione. Controlla lo spazio locale e riapri l’elenco.",
    example: "Prova “Cosa è cambiato ieri?” o “Quanto spazio libero avevo il 2026-03-01?”",
    edit: "Proposta di modifica alla vista o alla selezione. Nessuna operazione sui file approvata.",
    local: "Dati locali", invalid: "Controlla i risultati salvati e usa date nel formato AAAA-MM-GG.",
    unavailable: "Chiedi delle attività locali o dello spazio salvato. Collega il telefono per una nuova misura.",
  },
};

type Turn = { time: string; question: string; answer: string };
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
  | { action: "append"; id: string | null; question: string; answer: string };

export function useConversations(serial: string | undefined, language: Language, clear: () => void) {
  const t = copy[language];
  const [chat, setChat] = useState<History>();
  const [temporary, setTemporary] = useState(false);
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
    setTemporary(request === "temporary");
    setChat(old => old && { ...old, turns: [], id: null });
    if (typeof request !== "string") void load(request);
  }

  async function save(snapshot: History | undefined, question: string, answer: string) {
    if (!serial || !snapshot) return;
    if (temporary || !snapshot.history) {
      const turn = { question, answer, time: new Date().toISOString() };
      setChat(old => old && { ...old, turns: [...old.turns, turn] });
      return;
    }
    await load({ action: "append", id: snapshot.id, question, answer });
  }

  function ask(question: string, connected: boolean) {
    return invoke<{ status: "answered"; answer: string } | { status: "unhandled" }>(
      "ask_history", { serial, question, connected },
    );
  }

  return { chat, t, temporary, change, loading, failed, save, ask, revision,
    ready: () => chat && !failed ? Promise.resolve(chat) : load({ action: "list" }) };
}

type Controller = ReturnType<typeof useConversations>;

export function ConversationButton({ state, toggle, disabled }: { state: Controller; toggle: () => void; disabled: boolean }) {
  const { t, chat, temporary } = state;
  return <button disabled={state.loading || disabled} onClick={toggle}>
    <MessagesSquare size={16} />{temporary ? t.temporary : chat?.history === false ? t.off : t.title}
  </button>;
}

export function Conversations({ state, close, language }: { state: Controller; close: () => void; language: Language }) {
  const { chat, t, change } = state;
  const [confirm, setConfirm] = useState(false);
  return <section className="assistant-panel conversations" aria-label={t.title}>
    <strong>{t.title}</strong>
    <button className="close" aria-label={t.close} onClick={close}><X size={17} /></button>
    <small>{t.policy}</small>
    {chat && <fieldset disabled={state.loading}>
      <label><input type="checkbox" checked={chat.history} onChange={event => {
        setConfirm(false);
        change({ action: "history", enabled: event.target.checked });
      }} />{t.save}</label>
      <div>
        <button onClick={() => { change("new"); close(); }}>{t.start}</button>
        <button onClick={() => { change("temporary"); close(); }}>{t.temporary}</button>
      </div>
      <small>{t.example}</small>
      {!chat.conversations.length ? <small>{t.empty}</small> :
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
      </article>)}
    </fieldset>}
  </section>;
}
