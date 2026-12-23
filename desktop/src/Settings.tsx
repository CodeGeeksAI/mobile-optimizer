import { Updates } from "./Updates";
import { useEffect, useState } from "react";
import { clearThumbnails, keepThumbnails, setKeepThumbnails } from "./photoCache";
import { LayoutSelect, layoutNames } from "./FolderLayout";
import { NamedDestinations } from "./NamedDestinations";
import { AssistantPhrases } from "./AssistantPhrases";
import { SessionButton, useOperator } from "./OperatorSession";
import { previewLabels } from "./PhotoPreview";
import { defaultLayout, duplicateSearch, type Layout } from "./transferBridge";
import { labels, type Language } from "./i18n";

export function usePreferences() {
  const [locale, setLocale] = useState(() => localStorage.getItem("locale") || "system");
  const [theme, setTheme] = useState(() => localStorage.getItem("theme") || "system");
  const [system, setSystem] = useState(navigator.language);
  const language: Language = (locale === "system" ? system : locale).startsWith("it") ? "it" : "en";

  useEffect(() => {
    const changed = () => setSystem(navigator.language);
    window.addEventListener("languagechange", changed);
    return () => window.removeEventListener("languagechange", changed);
  }, []);

  useEffect(() => {
    localStorage.setItem("locale", locale);
    localStorage.setItem("theme", theme);
    document.documentElement.lang = language;
    const dark = window.matchMedia("(prefers-color-scheme: dark)");
    const applyTheme = () => {
      const current = dark.matches ? "dark" : "light";
      document.documentElement.dataset.theme = theme === "system" ? current : theme;
    };
    applyTheme();
    dark.addEventListener("change", applyTheme);
    return () => dark.removeEventListener("change", applyTheme);
  }, [language, locale, theme]);

  return { language, locale, setLocale, theme, setTheme };
}

const transfers = {
  en: {
    title: "Transfers", label: "Search the entire destination for duplicates",
    help: "Finds renamed files too. Searching can slow down transfers, especially on a NAS.",
    error: "Could not verify this preference. Check local storage.", retry: "Reload",
  },
  it: {
    title: "Trasferimenti", label: "Cerca duplicati in tutta la destinazione",
    help: "Trova anche i file rinominati. La ricerca può rallentare i trasferimenti, soprattutto su NAS.",
    error: "Impossibile verificare la preferenza. Controlla lo spazio locale.", retry: "Ricarica",
  },
};

function TransferSettings({ language, layout, onLayout }: {
  language: Language; layout?: Layout; onLayout: (value: Layout) => void;
}) {
  const t = transfers[language];
  const [savingLayout, setSavingLayout] = useState(true);
  const [layoutError, setLayoutError] = useState(false);
  async function updateLayout(value?: Layout) {
    setSavingLayout(true);
    setLayoutError(false);
    try {
      onLayout(await defaultLayout(value));
    } catch {
      setLayoutError(true);
    } finally { setSavingLayout(false); }
  }
  const [enabled, setEnabled] = useState<boolean>();
  const [busy, setBusy] = useState(true);
  const [failed, setFailed] = useState(false);

  async function update(change?: boolean) {
    setBusy(true);
    setFailed(false);
    try {
      setEnabled(await duplicateSearch(change));
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => { void update(); void updateLayout(); }, []);
  return <section className="transfer-settings surface-card" aria-label={t.title} aria-busy={busy}>
    <h3>{t.title}</h3>
    {layout && <>
      <LayoutSelect scope="general" language={language} layout={layout} disabled={savingLayout || layoutError}
        onChange={value => void updateLayout(value)} />
      <small>{layoutNames[language].help}</small>
    </>}
    {layoutError && <div role="alert">{t.error} <button onClick={() => void updateLayout()}>{t.retry}</button></div>}
    <label>
      <input type="checkbox" checked={enabled ?? false} disabled={busy || failed}
        aria-describedby="duplicate-search-help" onChange={event => void update(event.target.checked)} />
      {t.label}
    </label>
    <small id="duplicate-search-help">{t.help}</small>
    {failed && <div role="alert">{t.error} <button onClick={() => void update()}>{t.retry}</button></div>}
  </section>;
}

function ThumbnailSettings({ serial, language }: { serial: string; language: Language }) {
  const t = previewLabels[language];
  const [keep, setKeep] = useState(() => keepThumbnails(serial));
  const [cleared, announce] = useState(false);
  return <section className="thumbnail-settings surface-card" aria-label={t.cache}>
    <h3>{t.cache}</h3>
    <label><input type="checkbox" checked={keep} onChange={event => {
      setKeepThumbnails(serial, event.target.checked);
      setKeep(event.target.checked);
      announce(false);
    }} />{t.keep}</label>
    <button className="primary" onClick={() => { clearThumbnails(serial); announce(true); }}>{t.clear}</button>
    {cleared && <small role="status">{t.cleared}</small>}
  </section>;
}

export function Settings({ language, locale, setLocale, theme, setTheme, serial }: ReturnType<typeof usePreferences> & { serial?: string }) {
  const t = labels[language];
  const operator = useOperator();
  const [layout, setLayout] = useState<Layout>();
  return <section className="settings">
    {!operator && <SessionButton language={language} />}
    <div className="preferences surface-card">
      <label>{t.language}
        <select value={locale} onChange={event => setLocale(event.target.value)}>
          <option value="system">{t.system}</option>
          <option value="en">English</option>
          <option value="it">Italiano</option>
        </select>
      </label>
      <label>{t.theme}
        <select value={theme} onChange={event => setTheme(event.target.value)}>
          <option value="system">{t.system}</option>
          <option value="light">{t.light}</option>
          <option value="dark">{t.dark}</option>
        </select>
      </label>
    </div>
    {!operator && <TransferSettings language={language} layout={layout} onLayout={setLayout} />}
    {serial && <NamedDestinations fallback={layout} key={`destinations-${serial}`} serial={serial} language={language} />}
    {serial && <div className="surface-card">
      <AssistantPhrases key={`phrases-${serial}`} serial={serial} language={language} professional={operator} />
    </div>}
    {!operator && serial && <ThumbnailSettings key={serial} serial={serial} language={language} />}
    {!operator && <Updates language={language} />}
  </section>;
}
