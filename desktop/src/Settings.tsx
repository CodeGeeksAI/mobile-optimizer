import { useEffect, useState } from "react";
import { clearThumbnails, keepThumbnails, setKeepThumbnails } from "./photoCache";
import { NamedDestinations } from "./NamedDestinations";
import { AssistantPhrases } from "./AssistantPhrases";
import { SessionButton, useOperator } from "./OperatorSession";
import { previewLabels } from "./PhotoPreview";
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
    {serial && <NamedDestinations key={`destinations-${serial}`} serial={serial} language={language} />}
    {serial && <div className="surface-card">
      <AssistantPhrases key={`phrases-${serial}`} serial={serial} language={language} professional={operator} />
    </div>}
    {!operator && serial && <ThumbnailSettings key={serial} serial={serial} language={language} />}
  </section>;
}
