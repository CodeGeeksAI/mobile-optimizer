// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Settings } from "../src/Settings";

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

function settings(language: "it" | "en", theme: string) {
  document.documentElement.dataset.theme = theme;
  return render(<Settings language={language} locale={language} theme={theme}
    setLocale={() => {}} setTheme={() => {}} />);
}

test.each(["light", "dark"])("keyboard preference follows the engine without a phone in %s", async theme => {
  const user = userEvent.setup();
  const calls: unknown[] = [];
  let saved = false;
  mockIPC((command, data) => {
    if (command === "transfer_default_layout") return "year-month";
    calls.push([command, data]);
    const { enabled } = data as { enabled: boolean | null };
    if (enabled !== null) saved = enabled;
    return saved;
  });
  const first = settings("en", theme);
  const checkbox = screen.getByRole<HTMLInputElement>("checkbox", { name: "Search the entire destination for duplicates" });
  await waitFor(() => expect(checkbox.disabled).toBe(false));
  expect(checkbox.checked).toBe(false);
  expect(screen.getByText(/especially on a NAS/)).toBeTruthy();
  checkbox.focus();
  await user.keyboard(" ");
  await waitFor(() => expect(checkbox.checked).toBe(true));
  first.unmount();
  settings("it", theme);
  await screen.findByRole("checkbox", { name: "Cerca duplicati in tutta la destinazione", checked: true });
  expect(screen.getByText(/soprattutto su NAS/)).toBeTruthy();
  expect(calls).toEqual([null, true, null].map(enabled => ["transfer_duplicate_search", { enabled }]));
});

test("a failed save offers a fresh read without claiming success", async () => {
  const user = userEvent.setup();
  mockIPC((command, data) => {
    if (command === "transfer_default_layout") return "year-month";
    if ((data as {enabled: boolean | null}).enabled !== null) throw Error("offline");
    return true;
  });
  settings("it", "light");
  const checkbox = await screen.findByRole<HTMLInputElement>("checkbox", { checked: true });
  await user.click(checkbox);
  await screen.findByRole("alert");
  expect(checkbox.disabled).toBe(true);
  await user.click(screen.getByRole("button", { name: "Ricarica" }));
  await waitFor(() => expect(checkbox.disabled).toBe(false));
  expect(checkbox.checked).toBe(true);
});
