import type { Language } from "./i18n";

// Keep controls in the app language. Ambiguous fragments (e.g. "PDF?")
// use the same fallback when neither language has a clear signal.
export function questionLanguage(question: string, fallback: Language): Language {
  const words = question.toLowerCase().match(/\p{L}+/gu) ?? [];
  const it = /^(filtra(mi)?|prepara|totale|dimensione|pesano|occupano|oltre|almeno|torna|vista|riapri|precedenti|mostra(mi)?|trova(mi)?|cerca(mi)?|seleziona(mi)?|sposta(mi)?|copia(mi)?|elimina|cancella|escludi|annulla|prendimi|libera|quanti|quanto|quante|quali|come|cosa|perché|sono|spazio|telefono|foto|ultim[ei]|più|grandi|tutt[ei]|solo|aiuto|puoi|ci|il|gli|dei|delle|sul|sulla|è)$/;
  const en = /^(total|size|filter|prepare|return|reopen|previous|view|show|find|search|select|move|copy|delete|exclude|undo|free|how|many|much|which|what|why|are|there|space|storage|phone|photos|videos|latest|recent|largest|all|only|help|can|you|the|of|on|is)$/;
  let score = 0;
  if (/\b(sposta|copia|elimina|cancella)(me)?l[ie]\b/i.test(question)) score++;
  if (/\b(anzi|intendevo|correggi|mi porti|portami|trasferisci|aggiungi|fra questi|fra queste|tra questi|tra queste|aiutami|liberare|recuperare|fotografie|lento)\b/i.test(question)) score++;
  if (/\b(actually|i meant|instead|transfer|bring|add|among these|within these|of these|from these|reclaim|recover|slow)\b/i.test(question)) score--;
  for (const word of words) {
    if (it.test(word)) score++;
    if (en.test(word)) score--;
  }
  return score > 0 ? "it" : score < 0 ? "en" : fallback;
}
