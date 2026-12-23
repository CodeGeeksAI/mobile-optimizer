import { size, type Language } from "./i18n";
import { filterSummary, type Criteria } from "./fileFilters";
import type { PhoneFile, Scan } from "./useFileScan";

type Coverage = Pick<Scan, "status" | "gaps" | "gap_reasons" | "measured_at">;
export interface FileMeasurement extends Coverage {
  scope: "visible" | "marked";
  count: number;
  bytes: number;
  extensions?: string[];
  uncertain?: number;
  excluded?: number;
  rankedCopy?: boolean;
  criteria?: Criteria;
  view?: { criteria: Criteria; files: Pick<PhoneFile, "id" | "size" | "modified">[] };
}

export function gapDescription(scan: Coverage, language: Language) {
  const it = language === "it";
  return scan.gaps.map(path => {
    const source = it && path === "Shared storage" ? "Memoria condivisa" : path;
    const reason = scan.gap_reasons?.[path];
    if (reason === "permission") return source + (it ? " (accesso negato)" : " (permission denied)");
    if (reason === "missing") return source + (it ? " (non più disponibile)" : " (no longer available)");
    return source + (it ? " (causa sconosciuta)" : " (reason unknown)");
  }).join(" · ");
}

export function failureReason(error: Scan["error"], language: Language) {
  const it = language === "it";
  if (error === "unauthorized") return it ? "Autorizza il debug USB sul telefono." : "Allow USB debugging on the phone.";
  if (error === "missing_adb") return it ? "Mancano gli strumenti Android." : "Android platform tools are missing.";
  if (error === "no_device" || error === "offline") return it ? "Telefono disconnesso." : "Phone disconnected.";
  return it ? "Causa sconosciuta." : "Reason unknown.";
}

export function fileAnswer(result: FileMeasurement, language: Language, preview = false) {
  const it = language === "it";
  const marked = result.scope === "marked";
  const one = result.count === 1;
  const number = result.count.toLocaleString(language);
  const bytes = result.bytes + (it || result.bytes === 1 ? " byte" : " bytes");
  const total = result.bytes < 1024 ? bytes : size(result.bytes, language);
  const suffix = result.extensions?.length === 1 ? result.extensions[0].toUpperCase() : "";
  const unit = suffix === "PDF" ? (it || one ? "PDF" : "PDFs") :
    (it || one ? "file" : "files") + (suffix ? " ." + suffix.toLowerCase() : "");
  const files = number + " " + unit;
  let text: string;
  if (!result.count && result.status === "partial") {
    text = it ? "Nessuna corrispondenza nelle cartelle accessibili." : "Nothing matched in the folders I could check.";
  } else if (preview || result.rankedCopy) {
    text = it ? `Puoi rivedere ${files} (${total}).` : `You can review ${files} (${total}).`;
    if (result.rankedCopy) return text;
  } else if (marked) {
    text = it ? `La selezione contiene ${files} (${total}).` : `The selection contains ${files} (${total}).`;
  } else if (result.view) {
    text = it ? `Ho trovato ${files} (${total}).` : `I found ${files} (${total}).`;
  } else {
    text = it ? `In totale, ${files} ${one ? "occupa" : "occupano"} ${total}.` :
      `In total, ${files} ${one ? "uses" : "use"} ${total}.`;
  }
  if (result.criteria) {
    const criteria = filterSummary(result.criteria, language).join(" · ");
    text += " " + criteria;
  }
  if (result.uncertain) {
    const n = result.uncertain.toLocaleString(language);
    text += it ? ` Ho escluso ${n} file di data o tipo incerto.` :
      ` I excluded ${n} ${result.uncertain === 1 ? "file" : "files"} with an uncertain date or type.`;
  }
  if (result.excluded) {
    const n = result.excluded.toLocaleString(language);
    text += it ? ` Hai escluso manualmente ${n} file.` :
      ` You manually excluded ${n} ${result.excluded === 1 ? "file" : "files"}.`;
  }
  if (result.status !== "complete") {
    text += it ? " Scansione parziale. Verifica gli accessi e ripeti la scansione." :
      " Partial scan. Check access and scan again.";
  }
  if (result.measured_at) {
    const time = new Date(result.measured_at);
    if (Number.isFinite(time.valueOf())) {
      text += (it ? " · Scansione del " : " · Scanned at ") + time.toLocaleString(language);
    }
  }
  return text;
}
