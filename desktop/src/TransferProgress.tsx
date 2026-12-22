import { Copy, HardDrive, Search, ShieldCheck, Smartphone, Trash2 } from "lucide-react";
import type { Language } from "./i18n";
import type { ProgressState } from "./transferBridge";

const phases = {
  destination: { icon: HardDrive, en: "Checking destination", it: "Controllo destinazione" },
  source: { icon: Smartphone, en: "Checking files on phone", it: "Controllo file sul telefono" },
  search: { icon: Search, en: "Searching for duplicates", it: "Ricerca duplicati" },
  copy: { icon: Copy, en: "Copying", it: "Copia in corso" },
  verify: { icon: ShieldCheck, en: "Verifying copy", it: "Verifica della copia" },
  remove: { icon: Trash2, en: "Removing original", it: "Rimozione originale" },
};

export function TransferProgress({ language, progress }: { language: Language; progress: ProgressState }) {
  const { phase, done, count } = progress;
  const { icon: Icon, [language]: label } = phases[phase];
  return <span className="transfer-progress" role="status" aria-atomic="true">
    <Icon aria-hidden="true" size={17} />
    <span>{label}</span>
    {done != null && count != null && <span>{done}/{count}</span>}
    <progress aria-label={label} value={done} max={count} />
  </span>;
}
