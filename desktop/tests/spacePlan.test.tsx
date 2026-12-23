// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { SpaceButton, SpacePlanner, SpaceProvider, useSpacePlan, type SpacePlan } from "../src/SpacePlan";
import type { Language } from "../src/i18n";
import { useSelection } from "../src/useSelection";

const GB = 1024 ** 3;
const file = { id: "a".repeat(64), path: "/sdcard/Movies/clip.mp4", size: Math.round(8.2 * GB), modified: 123 };
const sent = { ...file, id: "b".repeat(64), path: "/sdcard/WhatsApp/Media/Images/Sent/only.jpg" };

function Surface({ language }: { language: Language }) {
  const state = useSpacePlan()!;
  const marks = useSelection("FAKE123");
  if (state.visible) return <SpacePlanner language={language} />;
  return <>
    <SpaceButton language={language} />
    <button onClick={() => marks.edit({ action: "unmark", id: sent.id })}>Keep file</button>
    <button onClick={() => state.open(10 * GB, true)}>Typed request</button>
  </>;
}

function run(serial = "FAKE123", language: Language = "en", analysisSpace?: string) {
  return <SpaceProvider serial={serial} analysisSpace={analysisSpace}><Surface language={language} /></SpaceProvider>;
}

function response(params: unknown) {
  const { serial, edit } = params as { serial: string; edit: SpacePlan };
  const action = edit.selected[0]?.action;
  const amount = action === "move" ? file.size : 0;
  const row = { file, id: file.id, actions: ["move", "copy", "trash"], kind: "file", estimated_bytes: file.size };
  return {
    ...edit, serial, plan_id: edit.plan_id ?? "plan", measured_at: "2026-01-02T03:04:05Z",
    estimated_bytes: amount, shortfall_bytes: edit.target_bytes - amount,
    coverage: { files: "partial", cleanup: "partial", apps: "unavailable" },
    selected: action ? [{ ...row, action, estimated_bytes: amount }] : [],
    candidates: [...(action ? [] : [row]), { ...row, file: sent, id: sent.id,
      blocked: edit.exclude_photos || edit.excluded.includes(sent.id) }],
    pages: 1,
  };
}

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

test.each(["light", "dark"])("edit and reopen an inert goal, with prior exclusions (%s)", async theme => {
  document.documentElement.dataset.theme = theme;
  const calls: string[] = [];
  mockIPC((command, parameters) => {
    calls.push(command);
    if (command === "edit_selection") return { serial: "FAKE123", files: [], excluded: [sent.id] };
    expect(command).toBe("space_plan");
    return response(parameters);
  });
  const user = userEvent.setup();
  const view = render(run());
  await user.tab();
  await user.keyboard("{Enter}");
  expect(calls).toEqual([]);
  await user.click(screen.getByText("Overview"));
  await user.click(screen.getByText("Keep file"));
  await user.click(screen.getByText("Plan to free space"));
  await user.click(screen.getByText("Measure options"));
  await screen.findByText(/Files · Partial/);
  expect((screen.getByLabelText(sent.path) as HTMLSelectElement).disabled).toBe(true);
  await user.selectOptions(screen.getByLabelText(file.path), "move");
  expect(await screen.findByText("Remaining · 1.8 GB")).toBeTruthy();
  expect((screen.getByRole("progressbar") as HTMLProgressElement).value).toBe(file.size);
  await user.click(screen.getByText("Overview"));
  view.rerender(run("FAKE123", "it"));
  await user.click(screen.getByText("Piano per liberare spazio"));
  expect(screen.getByText("Mancano · 1,8 GB")).toBeTruthy();
  await user.selectOptions(screen.getByLabelText(file.path), "copy");
  await screen.findByText("Mancano · 10,0 GB");
  await user.selectOptions(screen.getByLabelText(file.path), "");
  await screen.findByText("Inclusi (0)");
  expect(calls).toEqual(["edit_selection", ...Array(4).fill("space_plan")]);
});

test("typed scope can reuse the analysis, and a late plan cannot cross phones", async () => {
  let resolve!: () => void;
  mockIPC((command, parameters) => {
    expect(command).toBe("space_plan");
    expect(parameters).toMatchObject({ serial: "FAKE123", edit: {
      selected: [], plan_id: "analysis", exclude_photos: true, target_bytes: 10 * GB,
    } });
    return new Promise(done => { resolve = () => done(response(parameters)); });
  });
  const view = render(run("FAKE123", "en", "analysis"));
  const user = userEvent.setup();
  await user.click(screen.getByText("Typed request"));
  await screen.findByText("Preparing estimates…");
  view.rerender(run("OTHER"));
  await act(async () => resolve());
  await user.click(screen.getByText("Plan to free space"));
  expect(screen.queryByRole("progressbar")).toBeNull();
  expect((screen.getByLabelText("Keep photos") as HTMLInputElement).checked).toBe(false);
  expect(screen.getByText("Measure options")).toBeTruthy();
});
