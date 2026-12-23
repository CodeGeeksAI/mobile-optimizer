import { invoke } from "@tauri-apps/api/core";
import { useState } from "react";
import type { SearchRequest } from "./assistantBridge";
import { filterSummary, type Criteria } from "./fileFilters";
import type { Language } from "./i18n";

const copy = {
  en: {
    professional: "Professional shortcuts", choose: "Choose a shortcut", share: "Save for all customers",
    shared: "Shared across operator sessions. Choose a phrase and enter an independent request by category or source. You can include the largest or latest 1–100 files and a registered professional destination. Each use needs a fresh review.",
    title: "Saved phrases", privacy: "Only on this phone’s profile. Unfamiliar words are hidden. Repeat the exact phrase to scan again. Operations always need review.",
    pattern: "Phrase", meaning: "Meaning", example: "heavy rotation", search: "Show the 5 largest videos", keep: "Leave empty to keep this meaning",
    review: "Review meaning", confirm: "This is what I mean", save: "Remember phrase", cancel: "Cancel",
    enable: "Enable", disable: "Disable", forget: "Forget", edit: "Edit", disabled: "Disabled", unavailable: "Unavailable phrase",
    invalid: "Try a unique phrase and a complete file request. Avoid names and paths. Check any named destination.",
    skipped: "I couldn’t verify the meaning or destination. Check saved folders or forget this phrase and teach it again.",
    show: "Show", total: "Total", select: "Select", copy: "Prepare copy", move: "Prepare move", delete: "Prepare deletion",
  },
  it: {
    professional: "Scorciatoie professionali", choose: "Scegli una scorciatoia", share: "Salva per tutti i clienti",
    shared: "Valgono per tutte le sessioni operatore. Scegli una frase e scrivi una richiesta autonoma per categoria o origine. Puoi indicare da 1 a 100 file più grandi o recenti e una destinazione professionale registrata. Ogni uso richiede una nuova verifica.",
    title: "Frasi salvate", privacy: "Solo nel profilo di questo telefono. Le parole sconosciute restano nascoste. Ripeti la frase esatta per una nuova scansione. Le operazioni richiedono sempre una verifica.",
    pattern: "Frase", meaning: "Significato", example: "pezzi grossi", search: "Mostra i 5 video più grandi", keep: "Lascia vuoto per mantenere il significato",
    review: "Verifica significato", confirm: "È quello che intendo", save: "Ricorda frase", cancel: "Annulla",
    enable: "Attiva", disable: "Disattiva", forget: "Dimentica", edit: "Modifica", disabled: "Disattivata", unavailable: "Frase non disponibile",
    invalid: "Prova una frase univoca e una richiesta completa sui file. Evita nomi e percorsi. Verifica la destinazione.",
    skipped: "Non ho potuto verificare il significato o la destinazione. Controlla le cartelle salvate oppure dimentica e registra di nuovo la frase.",
    show: "Mostra", total: "Totale", select: "Seleziona", copy: "Prepara copia", move: "Prepara spostamento", delete: "Prepara eliminazione",
  },
};

type Meaning = { action: "show" | "total" | "select"; criteria: Criteria } |
  { action: "prepare"; operation: "copy" | "move" | "delete"; destination_alias?: string; criteria: Criteria };
type Rule = { id: string; enabled: boolean; pattern?: string; proposal: Meaning | null };
type Review = { status: "review"; interpretation: Meaning; pattern: string; review: string };
type Result = Review | { status: "phrases"; rules: Rule[]; patterns?: string[] };
export type PhraseDraft = { question: string; criteria?: SearchRequest["criteria"] };

export function AssistantPhrases({ serial, language, meaning, professional }: {
  serial: string; language: Language; meaning?: PhraseDraft; professional: boolean;
}) {
  const t = copy[language];
  const [rules, setRules] = useState<Rule[]>();
  const [patterns, setPatterns] = useState<string[]>([]);
  const [editing, setEditing] = useState<Rule>();
  const [pattern, setPattern] = useState(meaning?.question ?? "");
  const [suggested, setSuggested] = useState(meaning?.criteria);
  const [definition, setDefinition] = useState(suggested ? "" : meaning?.question ?? "");
  const [review, setReview] = useState<Review>();
  const [confirmed, setConfirmed] = useState(false);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);

  function describe(result: Meaning) {
    const action = result.action === "prepare" ? result.operation : result.action;
    return [t[action], ...filterSummary(result.criteria, language),
      result.action === "prepare" && result.destination_alias].filter(Boolean).join(" · ");
  }

  function reset() {
    setFailed(false);
    setReview(undefined);
    setConfirmed(false);
  }

  function edit(rule?: Rule) {
    reset();
    setEditing(rule);
    setSuggested(undefined);
    setPattern(rule?.pattern ?? "");
    setDefinition("");
  }

  async function send(request: object) {
    setBusy(true);
    reset();
    try {
      const result = await invoke<Result>("assistant_phrases", { serial, request, professional });
      if (result.status === "review") setReview(result);
      else if (result.status === "phrases") {
        if (rules) edit();
        setRules(result.rules);
        setPatterns(result.patterns ?? []);
      } else setFailed(true);
    } catch { setFailed(true); }
    finally { setBusy(false); }
  }

  const draft = { id: editing?.id, pattern, meaning: definition.trim() || (suggested && { criteria: suggested }) };
  return <details className="saved-phrases" onToggle={event => {
    if (event.currentTarget.open && !busy) void send({ action: "list" });
  }}>
    <summary>{professional ? t.professional : t.title}</summary>
    <fieldset disabled={busy}>
      <small>{professional ? t.shared : t.privacy}</small>
      {editing?.proposal && <small>{describe(editing.proposal)}</small>}
      {suggested && !definition.trim() && !review &&
        <small>{[t.show, ...filterSummary(suggested, language)].join(" · ")}</small>}
      <label>{t.pattern}{professional ?
        <select value={pattern} onChange={event => { reset(); setPattern(event.target.value); }}>
          <option value="">{t.choose}</option>
          {patterns.map(item => <option key={item} disabled={rules?.some(rule => rule.pattern === item && rule.id !== editing?.id)}>{item}</option>)}
        </select> :
        <input placeholder={t.example} value={pattern} maxLength={160}
          onChange={event => { reset(); setPattern(event.target.value); }} />}</label>
      <label>{t.meaning}<input placeholder={editing || suggested ? t.keep : t.search} value={definition} maxLength={320}
        onChange={event => { reset(); setDefinition(event.target.value); }} /></label>
      {failed && <small role="alert">{t.invalid}</small>}
      {review && <article>
        <strong>{review.pattern}</strong><p>{describe(review.interpretation)}</p>
        <label><input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />{t.confirm}</label>
      </article>}
      <div>
        {!review && <button disabled={!pattern.trim() || (!editing && !draft.meaning)}
          onClick={() => void send({ action: "review", ...draft })}>{t.review}</button>}
        {review && confirmed && <button onClick={() => void send({ action: "save", ...draft, review: review.review })}>{professional ? t.share : t.save}</button>}
        {(editing || review) && <button onClick={() => edit()}>{t.cancel}</button>}
      </div>
      {rules?.map(rule => <article key={rule.id}>
        <strong>{rule.pattern ?? t.unavailable}</strong> {!rule.enabled && t.disabled}
        <p>{rule.proposal ? describe(rule.proposal) : t.skipped}</p>
        {rule.proposal && <>
          <button onClick={() => edit(rule)}>{t.edit}</button>
          <button onClick={() => void send({ action: rule.enabled ? "disable" : "enable", id: rule.id })}>
            {rule.enabled ? t.disable : t.enable}
          </button>
        </>}
        <button onClick={() => void send({ action: "forget", id: rule.id })}>{t.forget}</button>
      </article>)}
    </fieldset>
  </details>;
}
