import { AnalysisPanel, type AnalysisState, type OpenFinding } from "./Analysis";
import { SpaceButton, SpacePlanner, useSpacePlan } from "./SpacePlan";
import { ArrowRight, Battery, HardDrive, Smartphone, Usb } from "lucide-react";
import { HealthIndicators } from "./Diagnostics";
import type { HealthState, Indicator } from "./useHealth";
import type { Phone } from "./bridge";
import { labels, size, type Language } from "./i18n";
import { StorageSuggestions } from "./StorageSuggestions";
import type { Goals } from "./useGoals";
import "./storage.css";

export function Capacity({ phone, language }: { phone: Phone; language: Language }) {
  const { free, total } = phone;
  const t = labels[language];
  if (free == null || total == null) return null;
  return <div className="capacity">
    <div><strong>{t.internal}</strong><small>{size(total, language)}</small></div>
    <progress aria-label={t.used} value={total - free} max={total} />
    <small>{size(free, language)} {t.available}</small>
  </div>;
}

export function Overview({ phone, displayName, language, open, goals, health, openHealth, analysis, finding }: {
  analysis: AnalysisState; finding: OpenFinding;
  health: HealthState; openHealth: (key: Indicator) => void;
  phone: Phone; displayName: string; language: Language;
  open: (view: "files" | "storage") => void; goals: Goals;
}) {
  const t = labels[language];
  const space = useSpacePlan();
  if (space?.visible) return <SpacePlanner language={language} />;
  return <div className="overview">
    <AnalysisPanel analysis={analysis} language={language} open={finding} blocked={goals.changingFiles} />
    <section className="phone-overview surface-card">
      <div className="phone-hero"><div className="handset" aria-hidden="true" />
        <div className="phone-hero-name">
          <small className="online">{t.connected}</small>
          <h2>{displayName}</h2>
          {displayName !== phone.model && <small>{phone.model}</small>}
        </div>
      </div>
      <dl>
        <div><dt><Smartphone />{t.android}</dt><dd>Android {phone.android}</dd></div>
        <div><dt><Battery />{t.battery}</dt><dd>{phone.battery === null ? t.unknown : phone.battery + "%"}</dd></div>
        <div><dt><Usb />{t.status}</dt><dd>ADB</dd></div>
      </dl>
      <details>
        <summary>{t.deviceDetails}</summary>
        <dl>
          <div><dt>{t.manufacturer}</dt><dd>{phone.manufacturer || t.unknown}</dd></div>
          <div><dt>{t.apiLevel}</dt><dd>{phone.api_level || t.unknown}</dd></div>
          <div><dt>{t.securityPatch}</dt><dd>{phone.security_patch || t.unknown}</dd></div>
          <div><dt>{t.adbVersion}</dt><dd>{phone.adb_version || t.unknown}</dd></div>
        </dl>
      </details>
      <HealthIndicators health={health} open={openHealth} language={language} />
    </section>
    <section className="overview-storage surface-card">
      <h3><HardDrive size={19} />{t.internal}</h3>
      {phone.free == null || phone.total == null ? <p>{t.unknown}</p> : <>
        <strong className="free">{size(phone.free, language)}</strong>
        <small>{t.available}</small>
        <progress aria-label={t.used} value={phone.total - phone.free} max={phone.total} />
        <dl>
          <div><dt>{t.used}</dt><dd>{size(phone.total - phone.free, language)}</dd></div>
          <div><dt>{t.total}</dt><dd>{size(phone.total, language)}</dd></div>
        </dl>
      </>}
      <button className="primary" onClick={() => open("storage")}>{t.viewStorage}<ArrowRight size={17} /></button>
      <SpaceButton language={language} disabled={goals.changingFiles || analysis.running} />
      <StorageSuggestions serial={phone.serial} language={language} browse={goals.browse} blocked={goals.snapshot.current.busy} />
    </section>
  </div>;
}
