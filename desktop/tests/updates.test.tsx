// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Updates } from "../src/Updates";

afterEach(() => { cleanup(); clearMocks(); });

test("no automatic checks, browser opens on explicit actions for the reviewed version", async () => {
  const calls = vi.fn((command: string, _args: unknown) => command === "check_update" ? "1.1.0" : null);
  mockIPC(calls);
  render(<Updates language="it" />);
  expect(calls).not.toHaveBeenCalled();
  await userEvent.click(screen.getByText("Verifica aggiornamenti"));
  expect(calls).toHaveBeenCalledTimes(1);
  await userEvent.click(await screen.findByText("Novità"));
  expect(calls).toHaveBeenCalledWith("open_update", { release: "1.1.0", download: false });
  await userEvent.click(screen.getByText("Scarica ZIP"));
  expect(calls).toHaveBeenCalledWith("open_update", { release: "1.1.0", download: true });
});

test("offline errors allow retry and never report a false update", async () => {
  let offline = true;
  mockIPC(() => { if (offline) throw Error(); return null; });
  render(<Updates language="en" />);
  const button = screen.getByText("Check for updates");
  await userEvent.click(button);
  await screen.findByRole("alert");
  offline = false;
  await userEvent.click(button);
  await screen.findByText("You're up to date.");
  expect(screen.queryByRole("alert")).toBeNull();
});
