import { Fragment } from "react";
import { FolderOpen, Smartphone, type LucideIcon } from "lucide-react";
import type { Language } from "./i18n";
import type { Profile } from "./bridge";

export function reviewPhoneName(name: string, serial: string, profiles: Profile[] = []) {
  const ambiguous = profiles.some(profile => profile.serial !== serial &&
    profile.name.localeCompare(name, undefined, { sensitivity: "base" }) === 0);
  return ambiguous ? `${name} · ${serial}` : name;
}

// Prefer a folder boundary over a break in the middle of a filename.
function wrapPath(label: string) {
  return label.split("/").map((part, index) =>
    <Fragment key={index}>{index > 0 && <>/<wbr /></>}{part}</Fragment>);
}

export function ReviewRoute({ language, from, fromLabel, to, From = Smartphone, To = FolderOpen }: {
  language: Language; from: string; fromLabel?: string; to?: string; From?: LucideIcon; To?: LucideIcon;
}) {
  return <div className="review-route">
    <p><From size={16} aria-hidden="true" /><span><strong>{fromLabel ?? (language === "it" ? "Da" : "From")}</strong> {wrapPath(from)}</span></p>
    {to && <p><To size={16} aria-hidden="true" /><span><strong>{language === "it" ? "A" : "To"}</strong> {wrapPath(to)}</span></p>}
  </div>;
}

export function reviewSource(files: { path: string }[], language: Language) {
  if (files.length === 1) return files[0].path;
  const folders = new Set(files.map(({ path }) => path.slice(0, path.lastIndexOf("/") + 1)));
  if (folders.size === 1) return [...folders][0];
  return `${folders.size.toLocaleString(language)} ${language === "it" ? "cartelle" : "folders"}`;
}
