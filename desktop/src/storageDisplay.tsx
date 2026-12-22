import { labels, size, type Language } from "./i18n";

export const unavailable = { en: labels.en.unknown, it: labels.it.unknown };

const categories = new Map(Object.entries({
  App: "App", "App Data": "Dati delle app", "App Cache": "Cache delle app",
  Photos: "Foto", Videos: "Video", Audio: "Audio", Downloads: "Download",
  System: "Sistema", Other: "Altro", Images: "Immagini", Documents: "Documenti",
  Archives: "Archivi", "App installers": "Pacchetti di installazione",
}));

export function storageCategory(name: string, language: Language) {
  return language === "it" ? categories.get(name) ?? name : name;
}

export function storageCount(value: number, language: Language) {
  return new Intl.NumberFormat(language, { useGrouping: true }).format(value);
}

export function StorageSize({ bytes, language }: { bytes: number; language: Language }) {
  const [value, unit] = size(bytes, language).split(" ");
  return <span className="storage-size">{value} <small>{unit}</small></span>;
}
