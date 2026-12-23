export type Language = "en" | "it";

export const labels = {
  en: {
    overview: "Overview", diagnostics: "Diagnostics", storage: "Storage", files: "Files", apps: "Apps", activity: "Activity", trash: "Computer trash", settings: "Settings",
    device: "Phone", connected: "Connected", disconnected: "Not ready",
    available: "available", used: "Used", total: "Total", battery: "Charge",
    language: "Language", system: "System", theme: "Appearance", light: "Light", dark: "Dark",
    local: "On this Mac", goal: "What would you like to do?",
    viewStorage: "View storage", browse: "Browse files", internal: "Internal storage",
    android: "Android version", status: "Connection", unknown: "Unavailable",
    deviceDetails: "Device details", manufacturer: "Manufacturer", apiLevel: "Android API level",
    securityPatch: "Security patch", adbVersion: "ADB version",
    waiting: "Checking automatically", connect: "Connect your phone",
  },
  it: {
    overview: "Panoramica", diagnostics: "Diagnostica", storage: "Spazio", files: "File", apps: "Applicazioni", activity: "Attività", trash: "Cestino locale", settings: "Impostazioni",
    device: "Telefono", connected: "Connesso", disconnected: "Non pronto",
    available: "disponibili", used: "In uso", total: "Totale", battery: "Carica",
    language: "Lingua", system: "Sistema", theme: "Aspetto", light: "Chiaro", dark: "Scuro",
    local: "Su questo Mac", goal: "Cosa vuoi fare?",
    viewStorage: "Visualizza spazio", browse: "Sfoglia i file", internal: "Memoria interna",
    android: "Versione Android", status: "Connessione", unknown: "Non disponibile",
    deviceDetails: "Dettagli dispositivo", manufacturer: "Produttore", apiLevel: "Livello API Android",
    securityPatch: "Patch di sicurezza", adbVersion: "Versione ADB",
    waiting: "Verifica automatica", connect: "Collega il telefono",
  },
};

export function fileCount(count: number, language: Language) {
  return count.toLocaleString(language, { useGrouping: true }) + (language === "en" && count !== 1 ? " files" : " file");
}

export function size(bytes: number, language: Language) {
  const units = ["B", "KB", "MB", "GB", "TB"];
  let unit = 0;
  while (Math.abs(bytes) >= 1024 && unit < units.length - 1) {
    bytes /= 1024;
    unit++;
  }
  const digits = unit === 0 ? 0 : 1;
  const options = {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    roundingMode: "halfEven",
    useGrouping: false,
  } as const;
  return new Intl.NumberFormat(language, options).format(bytes) + " " + units[unit];
}
