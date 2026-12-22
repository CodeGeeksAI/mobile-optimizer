import { ArrowRight, Battery, HardDrive, Smartphone, Usb } from "lucide-react";
import type { Phone } from "./bridge";
import { labels, size, type Language } from "./i18n";
import { StorageSuggestions } from "./StorageSuggestions";
import type { Goals } from "./useGoals";
import "./storage.css";

export function Capacity({ phone, language }: { phone: Phone; language: Language }) {
  const { free, total } = phone;
  const t = labels[language];
  return <div className="capacity">
    <div><strong>{t.internal}</strong><small>{size(total, language)}</small></div>
    <progress aria-label={t.used} value={total - free} max={total} />
    <small>{size(free, language)} {t.available}</small>
  </div>;
}

export function Overview({ phone, displayName, language, open, goals }: {
  phone: Phone; displayName: string; language: Language;
  open: (view: "files" | "storage") => void; goals: Goals;
}) {
  const t = labels[language];
  return <div className="overview">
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
    </section>
    <section className="overview-storage surface-card">
      <h3><HardDrive size={19} />{t.internal}</h3>
      <strong className="free">{size(phone.free, language)}</strong>
      <small>{t.available}</small>
      <progress aria-label={t.used} value={phone.total - phone.free} max={phone.total} />
      <dl>
        <div><dt>{t.used}</dt><dd>{size(phone.total - phone.free, language)}</dd></div>
        <div><dt>{t.total}</dt><dd>{size(phone.total, language)}</dd></div>
      </dl>
      <button className="primary" onClick={() => open("storage")}>{t.viewStorage}<ArrowRight size={17} /></button>
      <StorageSuggestions serial={phone.serial} language={language} browse={goals.browse} blocked={goals.snapshot.current.busy} />
    </section>
  </div>;
}
