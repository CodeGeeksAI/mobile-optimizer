import { useState } from "react";
import { History, Trash2, Folder, HardDrive, LayoutGrid, SlidersHorizontal } from "lucide-react";
import { labels } from "./i18n";
import { Settings, usePreferences } from "./Settings";
import { ProfilePicker } from "./ProfilePicker";
import { SessionButton, useOperator } from "./OperatorSession";
import { useConnection } from "./useConnection";
import { ConnectionGuide } from "./ConnectionGuide";
import { Capacity, Overview } from "./Overview";
import { Assistant } from "./Assistant";
import { useGoals } from "./useGoals";
import type { StorageReport } from "./storageReport";
import { Storage } from "./Storage";
import { Files } from "./Files";
import { Trash } from "./Trash";
import { Activity } from "./Activity";

const sections = { overview: LayoutGrid, storage: HardDrive, files: Folder, activity: History, trash: Trash2, settings: SlidersHorizontal };
export type View = keyof typeof sections;

export default function App() {
  const connection = useConnection();
  // Never reuse a selection, preview or approval across phones or a disconnect.
  const key = JSON.stringify([connection.activeSerial, connection.result.status === "ready"]);
  return <Workspace key={key} connection={connection} />;
}

function Workspace({ connection }: { connection: ReturnType<typeof useConnection> }) {
  const operator = useOperator();
  const [committedView, show] = useState<View>("overview");
  const [storage, setStorage] = useState<StorageReport>();
  const [filesOpened, setFilesOpened] = useState(false);
  function setView(next: View) {
    if (next === "files") setFilesOpened(true);
    if (next !== "storage" && (next !== "overview" || connection.result.status === "ready")) setStorage(undefined);
    show(next);
  }
  const goals = useGoals(committedView, setView, filesOpened);
  const view = goals.request && goals.request.proposal.action !== "total" ? "files" : committedView;
  const preferences = usePreferences();
  const { language } = preferences;
  const t = labels[language];
  const { result, activeSerial } = connection;
  const phone = result.status === "ready" ? result.phone : undefined;
  const offlineProfile = !phone && result.status !== "checking" &&
    result.profiles?.some(profile => profile.serial === activeSerial);

  function navButton(section: View) {
    const Icon = sections[section];
    return <button aria-current={section === view ? "page" : undefined} onClick={() => { goals.stop(); setView(section); }}>
      <Icon size={18} /> {t[section]}
    </button>;
  }

  return <div className="workspace">
    <aside className="sidebar">
      {operator && <SessionButton language={language} />}
      <ProfilePicker language={language} connection={connection} />
      <nav aria-label={t.device}>
        <h2>{t.device}</h2>
        {navButton("overview")}
        {navButton("storage")}
        {navButton("files")}
        {activeSerial && navButton("activity")}
        {activeSerial && navButton("trash")}
      </nav>
      <div className="sidebar-bottom">
        {phone && view !== "storage" && <Capacity phone={phone} language={language} />}
        {navButton("settings")}
      </div>
    </aside>
    <main>
      <Assistant serial={activeSerial} goals={phone ? goals : undefined} language={language} title={t[view]} measuredAt={storage?.measured_at}
        report={storage ? {
          serial: storage.serial, total_bytes: storage.total_bytes, free_bytes: storage.free_bytes,
          phone_name: connection.profile?.name, phone_model: phone?.model,
          measured_at: storage.measured_at, historical: !phone,
          files: { status: storage.files.status, categories: storage.files.categories },
        } : phone && view !== "storage" ? {
          serial: phone.serial, total_bytes: phone.total, free_bytes: phone.free,
          phone_name: connection.profile?.name, phone_model: phone.model,
        } : undefined} />
      <div className="content">
        {view === "settings" ? <Settings {...preferences} serial={activeSerial} /> :
          view === "trash" && activeSerial ? <Trash key={activeSerial} serial={activeSerial} language={language} connected={phone?.serial === activeSerial} /> :
          view === "activity" && activeSerial ? <Activity key={activeSerial} serial={activeSerial} language={language} /> :
          offlineProfile && activeSerial && (view === "overview" || view === "storage") ?
            <Storage key={activeSerial} serial={activeSerial} language={language} onReport={setStorage} connected={false} /> :
          result.status !== "ready" ? <ConnectionGuide key={result.status} status={result.status}
            language={language} retry={connection.retry} /> :
          view === "overview" ? <Overview phone={result.phone} displayName={connection.displayName}
            language={language} open={setView} goals={goals} /> :
          view === "storage" ? <Storage onReport={setStorage} key={result.phone.serial} serial={result.phone.serial} language={language} /> :
          null}
        {phone && (filesOpened || goals.request) && <div hidden={view !== "files"} className="files-tab">
          <Files key={phone.serial} goals={goals} serial={phone.serial} language={language} active={view === "files"} />
        </div>}
      </div>
    </main>
  </div>;
}
