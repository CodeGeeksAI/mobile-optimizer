import { AnalysisRunning } from "./ChangeReview";
import { AnalysisProgress, useAnalysis, type Check, type FindingKind } from "./Analysis";
import { useLayoutEffect, useRef, useState } from "react";
import { AppChange } from "./AppChange";
import type { MaintenanceProposal, MaintenanceRoute } from "./Maintenance";
import { AppWindow, HeartPulse, History, Trash2, Folder, HardDrive, LayoutGrid, SlidersHorizontal } from "lucide-react";
import { labels } from "./i18n";
import { Settings, usePreferences } from "./Settings";
import { ProfilePicker } from "./ProfilePicker";
import { SessionButton, useOperator } from "./OperatorSession";
import { useConnection } from "./useConnection";
import { ConnectionGuide } from "./ConnectionGuide";
import { Capacity, Overview } from "./Overview";
import { Diagnostics } from "./Diagnostics";
import { DiagnosticHistory } from "./DiagnosticHistory";
import { OptimizationProvider } from "./Optimization";
import { usePerformance } from "./usePerformance";
import { useHealth, type Indicator } from "./useHealth";
import { SpaceProvider } from "./SpacePlan";
import { Assistant } from "./Assistant";
import { useGoals } from "./useGoals";
import type { StorageReport } from "./storageReport";
import { Storage } from "./Storage";
import { Apps } from "./Apps";
import { useApps } from "./useApps";
import { Files } from "./Files";
import { reviewPhoneName } from "./ReviewRoute";
import { Trash } from "./Trash";
import { Activity } from "./Activity";

const sections = { overview: LayoutGrid, storage: HardDrive, files: Folder, apps: AppWindow, diagnostics: HeartPulse, activity: History, trash: Trash2, settings: SlidersHorizontal };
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
  const [indicator, setIndicator] = useState<Indicator>();
  const [finding, setFinding] = useState<Check>();
  const revision = useRef(0);
  const [destination, setDestination] = useState<MaintenanceProposal>();
  const [maintenanceRevision, resetPage] = useState(0);
  function edited() { revision.current++; }
  function setView(next: View) {
    edited();
    setDestination(undefined);
    setFinding(undefined);
    setIndicator(undefined);
    if (next === "files") setFilesOpened(true);
    if (next !== "storage" && (next !== "overview" || connection.result.status === "ready")) setStorage(undefined);
    show(next);
  }
  const goals = useGoals(setView, filesOpened);
  const view = goals.request && goals.request.proposal.action !== "total" ? "files" : committedView;
  const content = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (content.current) content.current.scrollTop = 0;
  }, [view]);
  const preferences = usePreferences();
  const { language } = preferences;
  const t = labels[language];
  const { result, activeSerial } = connection;
  const phoneName = activeSerial
    ? reviewPhoneName(connection.displayName, activeSerial, result.profiles)
    : connection.displayName;
  const phone = result.status === "ready" ? result.phone : undefined;
  const health = useHealth(phone?.serial);
  const performance = usePerformance(phone?.serial);
  const apps = useApps(phone?.serial);
  const analysis = useAnalysis(phone?.serial, apps, performance);

  function filesChanged() {
    analysis.invalidate();
    setStorage(undefined);
  }

  function discardHiddenFiles() {
    // Files stays mounted across tabs. Drop its old scan and selection after external changes.
    if (!goals.changingFiles && view !== "files") setFilesOpened(false);
  }

  function openFinding(key: Check, kind?: FindingKind) {
    setView(key === "apps" ? "apps" : key === "storage" || key === "cleanup" ? "storage" : "diagnostics");
    setFinding(key);
    if (key === "health" && kind) setIndicator(kind === "heat" ? "temperature_c" : "free_bytes");
    if (kind === "cache" || kind === "empty_folders") {
      setDestination({ action: "cleanup", group: kind === "cache" ? "app-caches" : "empty-folders" });
    }
    if (kind === "idle_apps") {
      apps.setFilter("unused");
      apps.setDays("60");
      apps.setSort("total_bytes");
      apps.setQuery("");
      apps.setSelected(undefined);
    }
  }
  const offlineProfile = !phone && result.status !== "checking" &&
    result.profiles?.some(profile => profile.serial === activeSerial);

  const openMaintenance: MaintenanceRoute["open"] = (proposal, space) => {
    if (!activeSerial || (!phone && !(offlineProfile && proposal.action === "diagnostics"))) throw "unavailable";
    if (apps.changing || analysis.running) throw "stale";
    switch (proposal.action) {
      case "analysis":
      case "priorities":
        if (analysis.busy || goals.changingFiles) throw "stale";
        space?.close();
        setView("overview");
        if (proposal.action === "analysis" || !analysis.reports.findings) analysis.start();
        break;
      case "space":
        if (!space || !Number.isSafeInteger(proposal.target_bytes) || proposal.target_bytes < 1) throw "clarify";
        setView("overview");
        void space.open(proposal.target_bytes, proposal.exclude_photos, analysis.reports.space);
        break;
      case "uninstall":
      case "clear-data":
        if (!proposal.package || apps.status === "reading") throw "stale";
        apps.setFilter("all");
        apps.setQuery(proposal.package);
        apps.setSelected(proposal.package);
        setView("apps");
        break;
      case "restore-access":
      case "restore-animations":
        setView("activity");
        break;
      case "apps":
        if (proposal.filter === "unused" && !proposal.days) throw "clarify";
        apps.setFilter(proposal.filter);
        if (proposal.days) apps.setDays(String(proposal.days));
        apps.setQuery("");
        apps.setSelected(undefined);
        if (!apps.report) void apps.scan();
        setView("apps");
        break;
      case "cleanup":
        setView("storage");
        break;
      case "trim-caches":
      case "kill-background":
      case "compile":
      case "animations":
      case "diagnostics":
      case "health":
      case "performance":
        setView("diagnostics");
        if (proposal.action === "health") setIndicator(proposal.indicator);
        if (proposal.action === "performance" && !performance.report) void performance.measure();
        break;
      default:
        throw "clarify";
    }
    resetPage(value => value + 1);
    setDestination(proposal);
  };

  const optimization = destination?.action === "trim-caches" || destination?.action === "kill-background" ||
    destination?.action === "compile" || destination?.action === "animations" ? destination : undefined;

  const historyRange = destination?.action !== "diagnostics" ? undefined :
    "days" in destination ? { days: destination.days } : { dateFrom: destination.date_from, dateTo: destination.date_to };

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
        {phone && navButton("apps")}
        {(phone || offlineProfile) && navButton("diagnostics")}
        {activeSerial && navButton("activity")}
        {activeSerial && navButton("trash")}
      </nav>
      <div className="sidebar-bottom">
        {phone && view !== "storage" && <Capacity phone={phone} language={language} />}
        {navButton("settings")}
      </div>
    </aside>
    <main>
      <SpaceProvider serial={phone?.serial} analysisSpace={analysis.reports.space} changed={() => {
        apps.setReport(undefined);
        performance.invalidate();
        analysis.invalidate();
        setStorage(undefined);
        connection.retry();
      }}>
      <OptimizationProvider language={language} serial={phone?.serial} phoneName={phoneName} changed={() => {
        performance.invalidate();
        analysis.invalidate();
        setStorage(undefined);
        connection.retry();
      }}>
      <Assistant maintenance={{ revision, open: openMaintenance }} serial={activeSerial} goals={phone ? goals : undefined} language={language} title={t[view]} measuredAt={storage?.measured_at}
        report={storage ? {
          serial: storage.serial, total_bytes: storage.total_bytes, free_bytes: storage.free_bytes,
          phone_name: connection.profile?.name, phone_model: phone?.model,
          measured_at: storage.measured_at, historical: !phone,
          files: { status: storage.files.status, categories: storage.files.categories },
        } : phone && phone.total != null && phone.free != null ? {
          serial: phone.serial, total_bytes: phone.total, free_bytes: phone.free,
          phone_name: connection.profile?.name, phone_model: phone.model,
        } : undefined} />
      <AnalysisProgress analysis={analysis} language={language} overview={view === "overview"}
        back={() => { goals.stop(); setView("overview"); }} />
      <AnalysisRunning.Provider value={analysis.running}>
      <div ref={content} className="content" onChangeCapture={edited} onClickCapture={edited}>
        {view === "settings" ? <Settings {...preferences} serial={activeSerial} /> :
          view === "trash" && activeSerial ? <Trash onPhoneChanged={() => { filesChanged(); discardHiddenFiles(); }} key={activeSerial} serial={activeSerial} language={language}
            phoneName={phoneName}
            connected={phone?.serial === activeSerial} /> :
          view === "activity" && activeSerial ? <Activity key={maintenanceRevision} serial={activeSerial} language={language}
            restoreRecord={destination?.action === "restore-access" ? destination.record : undefined}
            animationRecord={destination?.action === "restore-animations" ? destination.record : undefined}
            apps={apps} phoneName={phoneName} /> :
          offlineProfile && activeSerial && view === "diagnostics" ?
            <div className="diagnostics"><DiagnosticHistory key={maintenanceRevision} initialRange={historyRange} serial={activeSerial} language={language} offline /></div> :
          offlineProfile && activeSerial && (view === "overview" || view === "storage") ?
            <Storage key={activeSerial} serial={activeSerial} language={language} onReport={setStorage} connected={false} /> :
          result.status !== "ready" ? <ConnectionGuide key={result.status} status={result.status}
            language={language} retry={connection.retry} /> :
          view === "overview" ? <Overview analysis={analysis} finding={openFinding} phone={result.phone} displayName={connection.displayName}
            language={language} open={setView} goals={goals} health={health}
            openHealth={key => { setView("diagnostics"); setIndicator(key); }} /> :
          view === "apps" && (destination?.action === "uninstall" || destination?.action === "clear-data") ?
            <AppChange key={maintenanceRevision} serial={result.phone.serial} phoneName={phoneName}
              packageName={destination.package} initial={destination.action} language={language}
              onStart={() => apps.setChanging(true)}
              onFinish={change => { setDestination(undefined); apps.changeFinished(change); }}
              onCancel={() => { setDestination(undefined); if (!apps.report) void apps.scan(); }} /> :
          view === "apps" ? <Apps state={apps} language={language}
            phoneName={phoneName} /> :
          view === "diagnostics" ? <Diagnostics key={maintenanceRevision} historyRange={historyRange} serial={result.phone.serial} language={language}
            health={finding === "health" && analysis.reports.health ? { report: analysis.reports.health } : health}
            initial={optimization} performance={performance} focus={indicator}
            initialPage={historyRange ? "history" : finding === "performance" || optimization || destination?.action === "performance" ? "performance" : "health"} /> :
          view === "storage" ? <Storage analysis={analysis} onCleanupChanged={discardHiddenFiles} cleanupRequest={destination?.action === "cleanup" ? destination : undefined} openCleanup={finding === "cleanup"} phoneName={phoneName} onReport={setStorage} key={result.phone.serial} serial={result.phone.serial} language={language} /> :
          null}
        {phone && (filesOpened || goals.request) && <div hidden={view !== "files"} className="files-tab">
          <Files onChanged={filesChanged} key={phone.serial} goals={goals} serial={phone.serial} language={language} active={view === "files"}
            phoneName={phoneName} />
        </div>}
      </div>
      </AnalysisRunning.Provider>
      </OptimizationProvider>
      </SpaceProvider>
    </main>
  </div>;
}
