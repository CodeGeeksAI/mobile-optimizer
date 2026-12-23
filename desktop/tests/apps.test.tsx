// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { delimiter, resolve } from "node:path";
import { afterEach, beforeAll, expect, test, vi } from "vitest";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import App from "../src/App";
import { Apps } from "../src/Apps";
import { useApps, type AppInventory } from "../src/useApps";

// Generate the same simulated inventory once, then parse a fresh copy for each test.
let inventoryJson: string;
beforeAll(() => {
  const plugin = resolve("../plugins/mobile-optimizer");
  inventoryJson = execFileSync("python3",
    [resolve(plugin, "scripts/mobile_optimizer.py"), "--serial=FAKE123", "--json", "apps", "list", "--unused-days", "0"],
    { encoding: "utf8", env: {
      ...process.env, FAKE_ADB_STATE: "device", FAKE_SCAN: "apps",
      PATH: resolve(plugin, "tests/fixtures/bridge") + delimiter + process.env.PATH,
    } });
});

function inventory(): AppInventory {
  return JSON.parse(inventoryJson).data;
}

afterEach(() => {
  cleanup();
  clearMocks();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  delete document.documentElement.dataset.theme;
});

test.each([
  ["en", "light", "Apps", "List apps", "Unused", "Preinstalled", "Android needs this app to work.", "Tutorials about the phone."],
  ["it", "dark", "Applicazioni", "Elenca app", "Inutilizzate", "Preinstallate", "Android ha bisogno di questa app.", "Guide all’uso del telefono."],
])("uses the CLI inventory locally on explicit request in %s", async (locale, theme, title, list, unused, factory, reason, note) => {
  vi.stubGlobal("localStorage", { getItem: (key: string) => key === "theme" ? theme : null, setItem: vi.fn() });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  vi.spyOn(navigator, "language", "get").mockReturnValue(locale);
  const report = inventory();
  const calls: unknown[] = [];
  mockIPC((command, args) => {
    if (command === "connection") return { status: "ready", devices: [], phone: { serial: report.serial, model: "Phone", android: "15" } };
    if (command === "codex_status") return { status: "disconnected" };
    if (command === "health_summary") return null;
    calls.push([command, args]);
    return report;
  });
  const user = userEvent.setup();
  render(<App />);
  const open = await screen.findByRole("button", { name: title });
  expect(open.previousElementSibling?.textContent?.trim()).toMatch(/^Files?$/);
  await user.click(open);
  expect(document.documentElement.dataset.theme).toBe(theme);
  expect(calls).toEqual([]);
  screen.getByRole("button", { name: list }).focus();
  await user.keyboard("{Enter}");
  expect(await screen.findAllByText("Messenger")).toHaveLength(2);
  const row = (name: RegExp) => screen.getByRole("button", { name });
  const news = row(/com.example.news/);
  const bars = within(news).getByRole("progressbar", { hidden: true });
  expect(Number(bars.getAttribute("value"))).toBeGreaterThan(0);
  expect(Number(bars.getAttribute("max"))).toBeGreaterThan(Number(bars.getAttribute("value")));
  news.focus();
  await user.keyboard("{Enter}");
  expect(screen.getByText("0 B")).toBeTruthy();
  expect(screen.getByText("com.example.old")).toBeTruthy();
  await user.click(row(/com.example.chat/));
  expect(news.getAttribute("aria-expanded")).toBe("false");
  expect(screen.getByText("60")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: unused }));
  expect(screen.getAllByText("Messenger")).toHaveLength(1);
  expect(screen.queryByText("com.example.old")).toBeNull();
  const input = screen.getByRole("spinbutton") as HTMLInputElement;
  expect(input.value).toBe("60");
  await user.clear(input);
  expect(screen.getByRole("alert")).toBeTruthy();
  await user.type(input, "59");
  expect(screen.getByText("com.example.old")).toBeTruthy();
  expect(screen.queryByText("com.example.news")).toBeNull();
  await user.click(screen.getByRole("button", { name: factory }));
  await user.selectOptions(screen.getByRole("combobox"), "held");
  const ranked = screen.getAllByRole("button", { expanded: false }).filter(el => el.classList.contains("app-row"));
  expect(ranked[0].textContent).toContain("upday news");
  expect(ranked[1].textContent).toContain("com.sec.android.easyMover");
  await user.click(row(/Samsung Tips/));
  expect(screen.getByText(note)).toBeTruthy();
  await user.type(screen.getByRole("searchbox"), "SYSTEMUI");
  expect(screen.queryByText(note)).toBeNull();
  await user.click(row(/com.android.systemui/));
  expect(screen.getByText(reason)).toBeTruthy();
  expect(calls).toEqual([["app_inventory", { serial: "FAKE123" }]]);
});

function Workspace({ serial }: { serial: string }) {
  const state = useApps(serial);
  return <Apps state={state} language="en" />;
}

test("late result cannot repopulate another phone or customer view", async () => {
  let reply!: (result: AppInventory) => void;
  mockIPC(() => new Promise<AppInventory>(resolve => { reply = resolve; }));
  const user = userEvent.setup();
  const report = inventory();
  const { rerender } = render(<Workspace key="first" serial={report.serial} />);
  const start = () => user.click(screen.getByRole("button", { name: "List apps" }));
  await start();
  rerender(<Workspace key="next" serial="FAKE456" />);
  await act(async () => reply(report));
  expect(screen.queryByText("Messenger")).toBeNull();
  await start();
  await act(async () => reply(report));
  expect(screen.getByRole("alert")).toBeTruthy();
  expect(screen.queryByText("Messenger")).toBeNull();
});

test.each([
  ["en", "light", "List apps", "Review removal", "Cancel", "Uninstall app and delete data", "removed", /Removal verified/, "uninstall"],
  ["it", "dark", "Elenca app", "Esamina rimozione", "Annulla", "Rimuovi accesso ed elimina dati", "refused", /Android ha rifiutato/, "uninstall"],
  ["en", "dark", "List apps", "Review data reset", "Cancel", "Reset app and delete all local data", "cleared", /Size estimates may take a day/, "clear-data"],
  ["it", "light", "Elenca app", "Esamina azzeramento dati", "Annulla", "Azzera l’app ed elimina tutti i dati locali", "refused", /Android ha rifiutato l’azzeramento/, "clear-data"],
] as const)("reviews only the chosen package and refreshes after confirmation in %s, %s",
  async (language, theme, list, review, cancel, confirm, outcome, notice, action) => {
    const reset = action === "clear-data";
    const reviewCommand = reset ? "review_app_reset" : "review_app_removal";
    const confirmCommand = reset ? "confirm_app_reset" : "confirm_app_removal";
    document.documentElement.dataset.theme = theme;
    const report = inventory();
    const packageName = language === "en" ? "com.example.chat" : "com.samsung.android.app.tips";
    const app = report.apps.find(row => row.package === packageName)!;
    const target = { serial: report.serial, package: packageName };
    const preview = { ...app, ...target, action, user: 0, review: "a".repeat(64), outcome: "preview", version_code: "41" };
    const calls: unknown[] = [];
    mockIPC((command, args) => {
      calls.push([command, args]);
      if (command === "app_inventory") return report;
      if (command === reviewCommand) return preview;
      if (command === confirmCommand) return { ...preview, outcome };
      throw new Error("unexpected command");
    });
    function TestApps() {
      const state = useApps(report.serial);
      return <Apps state={state} language={language} phoneName="Mock Phone" />;
    }
    const user = userEvent.setup();
    render(<TestApps />);
    const button = (name: string | RegExp) => screen.getByRole("button", { name });
    await user.click(button(list));
    await user.click(button(/com.android.systemui/));
    expect(screen.queryByRole("button", { name: review })).toBeNull();
    const open = async () => {
      await user.click(button(new RegExp(packageName)));
      expect(screen.queryByRole("button", { name: confirm })).toBeNull();
      button(review).focus();
      await user.keyboard("{Enter}");
      const content = button(confirm).closest(".change-review")!.textContent;
      expect(content).toContain(packageName);
      expect(content).toContain("Mock Phone");
      expect(content).toContain(app.name);
      expect(content).toMatch(/user 0|utente 0/);
      expect(screen.queryByRole("button", { name: /Review removal|Esamina rimozione|Review data reset|Esamina azzeramento/ })).toBeNull();
      if (reset) {
        expect(content).toMatch(/stays installed|resta installata/);
        expect(content).toMatch(/local accounts, settings, offline content|account locali, impostazioni, contenuti offline/);
        expect(content).toContain(language === "en" ? "Data 16.9 MB · Cache 44.0 KB" : "Dati Non disponibile · Cache Non disponibile");
        expect(content).not.toContain("Rimozione non testata");
      } else {
        expect(content).toMatch(/permanently deleted|dati eliminati/);
        if (app.preinstalled) expect(content).toContain("Rimozione non testata");
      }
    };
    await open();
    await user.click(button(cancel));
    await open();
    expect(calls).toEqual([
      ["app_inventory", { serial: report.serial }],
      [reviewCommand, target],
      [reviewCommand, target],
    ]);
    await user.click(button(confirm));
    expect(await screen.findByText(notice)).toBeTruthy();
    expect(calls.slice(3)).toEqual([
      [confirmCommand, { ...target, review: preview.review }],
      ["app_inventory", { serial: report.serial }],
    ]);
    expect(screen.queryByRole("button", { name: confirm })).toBeNull();
  });
