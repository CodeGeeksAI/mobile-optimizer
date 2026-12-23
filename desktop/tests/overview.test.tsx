// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import App from "../src/App";
import { size } from "../src/i18n";
import type { Connection } from "../src/bridge";

const ready: Connection = {
  status: "ready",
  devices: [{ serial: "FAKE123", state: "device" }],
  phone: {
    model: "Test Phone", serial: "FAKE123", android: "15", battery: 75,
    manufacturer: "Example", api_level: "35", security_patch: "2026-01-01", adb_version: "1.0.41",
    free: 129391136 * 1024, total: 235730924 * 1024,
  },
};

beforeEach(() => {
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn(), clear: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({
    matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn(),
  }));
  vi.spyOn(navigator, "language", "get").mockReturnValue("en-US");
});

afterEach(() => {
  cleanup();
  clearMocks();
  localStorage.clear();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test("late attachment, authorization, ready and unplug only invoke local connection and ready-phone health checks", async () => {
  vi.useFakeTimers();
  const calls: string[] = [];
  let report: Connection = { status: "no_device", devices: [] };
  mockIPC(command => {
    if (command === "codex_status") return { status: "disconnected" };
    calls.push(command);
    return report;
  });
  async function poll(current: Connection) {
    report = current;
    await act(() => vi.advanceTimersByTimeAsync(3000));
  }
  await act(async () => { render(<App />); });
  expect(screen.getByText(/USB data cable/)).toBeTruthy();
  await poll({ status: "unauthorized", devices: [{ serial: "FAKE123", state: "unauthorized" }] });
  expect(screen.getByText("Not ready")).toBeTruthy();
  expect(screen.getByText(/Unlock your phone/)).toBeTruthy();
  expect(screen.queryByText("75%")).toBeNull();
  expect(screen.queryByText("Device details")).toBeNull();
  await poll(ready);
  const values = ["Test Phone", "Android 15", "75%", "123.4 GB", "224.8 GB", "Example", "35", "2026-01-01", "1.0.41"];
  for (const value of values) expect(screen.getAllByText(value).length).toBeGreaterThan(0);
  await poll({ status: "no_device", devices: [] });
  for (const value of values) expect(screen.queryByText(value)).toBeNull();
  await poll({ ...ready, phone: { ...ready.phone!, security_patch: "2026-02-01" } });
  expect(screen.getByText("2026-02-01")).toBeTruthy();
  expect(screen.queryByText("2026-01-01")).toBeNull();
  expect(calls).toEqual([
    "connection", "connection", "connection", "health_summary",
    "connection", "connection", "health_summary",
  ]);
});

test.each([
  ["en", "light", "Device details", "Security patch", "Unavailable"],
  ["it", "dark", "Dettagli dispositivo", "Patch di sicurezza", "Non disponibile"],
])("technical details keep missing readings separate from identity in %s", async (locale, theme, title, patch, missing) => {
  vi.spyOn(localStorage, "getItem").mockImplementation(key => key === "theme" ? theme : null);
  vi.spyOn(navigator, "language", "get").mockReturnValue(locale);
  mockIPC(command => command === "connection" ? {
    ...ready, profiles: [{ serial: "FAKE123", name: "Camera" }],
    phone: { ...ready.phone, security_patch: "", adb_version: undefined },
  } : { status: "disconnected" });
  const user = userEvent.setup();
  render(<App />);
  const summary = await screen.findByText(title);
  const details = summary.closest("details")!;
  expect(document.documentElement.dataset.theme).toBe(theme);
  expect(details.open).toBe(false);
  expect(screen.getByRole("heading", { name: "Camera" })).toBeTruthy();
  expect(screen.getByText("Test Phone")).toBeTruthy();
  await user.click(summary);
  expect(details.open).toBe(true);
  expect(within(details).getByText(patch)).toBeTruthy();
  expect(within(details).getByText("Example")).toBeTruthy();
  expect(within(details).getAllByText(missing)).toHaveLength(2);
});

test("attached on launch, system language, settings overrides and keyboard navigation", async () => {
  vi.spyOn(navigator, "language", "get").mockReturnValue("it-IT");
  mockIPC(() => ready);
  const user = userEvent.setup();
  render(<App />);
  expect(await screen.findByText("123,4 GB")).toBeTruthy();
  expect(document.documentElement.dataset.theme).toBe("dark");
  await user.tab();
  expect(document.activeElement).toBe(screen.getByRole("button", { name: "Panoramica" }));
  await user.tab();
  await user.keyboard("{Enter}");
  expect(screen.getByRole("heading", { name: "Spazio" })).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Impostazioni" }));
  await user.selectOptions(screen.getByLabelText("Lingua"), "en");
  await user.selectOptions(screen.getByLabelText("Appearance"), "light");
  expect(document.documentElement.dataset.theme).toBe("light");
  await user.selectOptions(screen.getByLabelText("Appearance"), "dark");
  expect(document.documentElement.dataset.theme).toBe("dark");
  await user.selectOptions(screen.getByLabelText("Language"), "it");
  expect(screen.getByLabelText("Lingua")).toBeTruthy();
  expect(document.documentElement.lang).toBe("it");
});

test("storage uses plugin units", () => {
  expect(size(800, "en")).toBe("800 B");
  expect(size(1024, "it")).toBe("1,0 KB");
  expect(size(2 ** 40, "en")).toBe("1.0 TB");
});

test.each([
  ["en", "light", "Choose phone", "Rename phone", "Phone name", "Save name", "Connected"],
  ["it", "dark", "Scegli telefono", "Rinomina telefono", "Nome telefono", "Salva nome", "Connesso"],
])("active alias updates both views, survives reconnect and can be cleared in %s", async (
  locale, theme, choose, rename, name, save, connected,
) => {
  vi.spyOn(localStorage, "getItem").mockImplementation(key => key === "theme" ? theme : null);
  vi.spyOn(navigator, "language", "get").mockReturnValue(locale);
  const serial = ready.phone!.serial;
  const second = "FAKE456";
  const profiles = [
    { serial, name: "", last_seen: "2026-03-05T12:00+00:00" },
    { serial: second, name: "Second phone", last_seen: "2026-03-05T12:00+00:00" },
  ];
  const devices = profiles.map(item => ({ serial: item.serial, state: "device" }));
  const names: string[] = [];
  mockIPC((command, args) => {
    const request = (args ?? {}) as { serial?: string; name?: string };
    if (command === "codex_status") return { status: "disconnected" };
    if (command === "rename_profile") {
      expect(request.serial).toBe(serial);
      names.push(request.name!);
      profiles[0].name = request.name!;
      return { profiles: [{ ...profiles[0] }] };
    }
    if (command === "health_summary") return null;
    expect(command).toBe("connection");
    return {
      status: "ready", devices, profiles: profiles.map(profile => ({ ...profile })),
      phone: { ...ready.phone, serial: request.serial ?? serial },
    };
  });
  const user = userEvent.setup();
  const sidebar = () => within(screen.getByRole("complementary"));
  const overview = () => within(screen.getByRole("main"));
  const title = (displayName: string) => waitFor(() => overview().getByRole("heading", { name: displayName }));
  const alias = "My family tablet with a very long name for testing the sidebar";
  const app = render(<App />);
  await title("Test Phone");
  expect(document.documentElement.dataset.theme).toBe(theme);
  expect(sidebar().getByText(connected)).toBeTruthy();
  await user.click(sidebar().getByRole("button", { name: rename }));
  expect(document.activeElement).toBe(sidebar().getByLabelText(name));
  await user.type(sidebar().getByLabelText(name), alias);
  await user.click(sidebar().getByRole("button", { name: save }));
  await title(alias);
  expect(sidebar().getByTitle(alias).textContent).toBe(alias);
  expect(overview().getByText("Test Phone")).toBeTruthy();
  await user.selectOptions(sidebar().getByLabelText(choose), second);
  await title("Second phone");
  expect(sidebar().queryByTitle(alias)).toBeNull();
  await user.selectOptions(sidebar().getByLabelText(choose), serial);
  await title(alias);
  app.unmount();
  render(<App />);
  await title(alias);
  await user.click(sidebar().getByRole("button", { name: rename }));
  await user.clear(sidebar().getByLabelText(name));
  await user.click(sidebar().getByRole("button", { name: save }));
  await title("Test Phone");
  expect(sidebar().getByTitle("Test Phone")).toBeTruthy();
  expect(names).toEqual([alias, ""]);
});

test.each([
  ["en-US", "Choose phone", "Rename phone", "Phone name", "Save name", "Last seen"],
  ["it-IT", "Scegli telefono", "Rinomina telefono", "Nome telefono", "Salva nome", "Ultimo contatto"],
])("same names, late check and offline rename in %s", async (locale, choose, rename, name, save, last) => {
  vi.spyOn(navigator, "language", "get").mockReturnValue(locale);
  const user = userEvent.setup();
  const profiles = ["FAKE123", "FAKE456", "FAKE789"].map(serial => ({
    name: "Camera", serial, last_seen: "2026-03-05T12:00+00:00",
  }));
  const devices = profiles.slice(0, 2).map(({ serial }) => ({ serial, state: "device" }));
  let reply!: (result: Connection) => void;
  const first = new Promise<Connection>(resolve => { reply = resolve; });
  mockIPC((command, args) => {
    const { serial, name } = args as { serial?: string; name?: string };
    if (command === "rename_profile") {
      expect(serial).toBe("FAKE789");
      profiles[2].name = name!;
      return { profiles: [profiles[2]] };
    }
    if (command === "health_summary") return null;
    expect(command).toBe("connection");
    if (serial === "FAKE123") return first;
    if (serial === "FAKE456") return {
      status: "ready", devices, profiles,
      phone: { ...ready.phone, serial, battery: 56, manufacturer: "Second brand" },
    };
    return { status: serial ? "no_device" : "multiple_devices", devices, profiles };
  });
  render(<App />);
  const chooser = () => screen.getByLabelText(choose);
  await screen.findByLabelText(choose);
  expect(screen.getAllByRole("option", { name: /Camera/ })).toHaveLength(3);
  await user.selectOptions(chooser(), "FAKE123");
  await user.selectOptions(chooser(), "FAKE456");
  expect(await screen.findByText("56%")).toBeTruthy();
  await act(async () => { reply(ready); });
  expect(screen.getByText("56%")).toBeTruthy();
  expect(screen.getByText("Second brand")).toBeTruthy();
  expect(screen.queryByText("Example")).toBeNull();
  expect(screen.queryByText("75%")).toBeNull();
  await user.selectOptions(chooser(), "FAKE789");
  expect(screen.queryByText("56%")).toBeNull();
  expect(screen.queryByText("Second brand")).toBeNull();
  expect(await screen.findByText(new RegExp(last))).toBeTruthy();
  await user.click(screen.getByLabelText(rename));
  await user.clear(screen.getByLabelText(name));
  await user.type(screen.getByLabelText(name), "Studio");
  await user.click(screen.getByLabelText(save));
  expect(await screen.findByRole("option", { name: /Studio.*FAKE789/ })).toBeTruthy();
});

test.each([
  {
    locale: "en-US", install: "Install ADB…", cancel: "Cancel", approve: "Agree and install",
    retry: "Check again", cable: /USB data cable/, debugging: /turn on USB debugging/,
    offline: /Unplug the phone/, unauthorized: /Unlock your phone/, error: /download from Google failed/,
  },
  {
    locale: "it-IT", install: "Installa ADB…", cancel: "Annulla", approve: "Accetta e installa",
    retry: "Controlla di nuovo", cable: /cavo USB per dati/, debugging: /attiva il debug USB/,
    offline: /Scollega il cavo USB/, unauthorized: /Sblocca il telefono/, error: /download da Google è fallito/,
  },
])("guide retries from missing prerequisites to ready in $locale", async copy => {
  vi.spyOn(navigator, "language", "get").mockReturnValue(copy.locale);
  const user = userEvent.setup();
  let report: Connection = { status: "missing_adb", devices: [] };
  let finish!: (result: { status: string }) => void;
  let confirmed = 0;
  mockIPC((command, args) => {
    if (command === "connection") return report;
    if (command === "health_summary") return null;
    expect(command).toBe("adb_setup");
    if (!(args as { confirm: boolean }).confirm) {
      return { status: "confirmation_required", version: "37.0.3", destination: "/fake/tools" };
    }
    confirmed += 1;
    return new Promise(resolve => { finish = resolve; });
  });
  const button = (name: string) => screen.getByRole("button", { name });
  render(<App />);
  await user.click(await screen.findByRole("button", { name: copy.install }));
  expect(screen.queryByText(/Device details|Dettagli dispositivo/)).toBeNull();
  expect(screen.getByText(/37\.0\.3.*\/fake\/tools/)).toBeTruthy();
  await user.click(button(copy.cancel));
  expect(confirmed).toBe(0);
  await user.click(button(copy.install));
  await user.dblClick(button(copy.approve));
  expect(confirmed).toBe(1);
  await act(async () => { finish({ status: "download_failed" }); });
  expect(screen.getByText(copy.error)).toBeTruthy();
  await user.click(button(copy.install));
  await user.click(button(copy.approve));
  report = { status: "no_device", devices: [] };
  await act(async () => { finish({ status: "installed" }); });
  expect(await screen.findByText(copy.cable)).toBeTruthy();
  expect(screen.queryByText(copy.debugging)).toBeNull();
  await user.click(button(copy.retry));
  expect(await screen.findByText(copy.debugging)).toBeTruthy();
  expect(screen.queryByText(copy.cable)).toBeNull();
  report = { status: "offline", devices: [{ serial: "FAKE123", state: "offline" }] };
  await user.click(button(copy.retry));
  expect(await screen.findByText(copy.offline)).toBeTruthy();
  report = { status: "unauthorized", devices: [{ serial: "FAKE123", state: "unauthorized" }] };
  await user.click(button(copy.retry));
  expect(await screen.findByText(copy.unauthorized)).toBeTruthy();
  report = ready;
  await user.click(button(copy.retry));
  expect(await screen.findAllByText("75%")).not.toHaveLength(0);
});
