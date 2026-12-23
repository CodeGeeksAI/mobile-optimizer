// @vitest-environment jsdom
import { afterEach, expect, test } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { Storage } from "../src/Storage";
import type { CleanupGroup, CleanupPlan } from "../src/cleanupReport";

const media: CleanupGroup = {
  id: "whatsapp-sent", title: "WhatsApp sent media", note: "Copies of sent files.",
  contains_media: true, handling: "personal", action: "delete-files", coverage: "partial",
  bytes: 1326, count: 51,
};
const plan: CleanupPlan = {
  serial: "FAKE123", plan_id: "example-plan", measured_at: "2026-01-02T03:04:05+00:00", coverage: "partial",
  groups: [
    media,
    { ...media, id: "app-installers", title: "Installers", note: "Used to install apps.",
      contains_media: false, handling: "review", bytes: 663, count: 1 },
    { ...media, id: "app-caches", title: "App caches", note: "Apps rebuild these.",
      contains_media: false, handling: "regenerable", action: "trim-caches", coverage: "unavailable", bytes: null, count: null },
    { ...media, id: "empty-folders", title: "Empty folders", note: "No space gain.",
      contains_media: false, handling: "folders", action: "remove-folders", coverage: "complete", bytes: 0, count: 1 },
  ],
};

afterEach(() => {
  cleanup();
  clearMocks();
  delete document.documentElement.dataset.theme;
});

test.each(["light", "dark"])("inspect only, open the largest 50 and request more (%s)", async theme => {
  document.documentElement.dataset.theme = theme;
  const calls: string[] = [];
  mockIPC((command, parameters) => {
    calls.push(command);
    if (command === "storage_report") return null;
    if (command === "cleanup_plan") return plan;
    if (command === "cleanup_group") {
      const { limit } = parameters as { limit: number };
      expect(parameters).toEqual({ serial: plan.serial, group: media.id, planId: plan.plan_id, limit });
      return {
        serial: plan.serial, group: media,
        items: Array.from({ length: Math.min(51, limit) }, (_, index) => ({
          path: "/sdcard/Sent/example-" + index + ".jpg", size: 51 - index, modified: 1700000000,
        })),
      };
    }
    throw new Error(command);
  });
  const user = userEvent.setup();
  const view = render(<Storage serial={plan.serial} language="en" />);
  await screen.findByText(/Connect this phone/);
  expect(calls).toEqual(["storage_report"]);
  await user.tab();
  await user.tab();
  expect(document.activeElement).toBe(screen.getByRole("button", { name: "Cleanup" }));
  await user.keyboard("{Enter}");
  await screen.findByText(/Partial scan/);
  expect(screen.getByText("Personal content")).toBeTruthy();
  expect(screen.getByText(/Contains media/)).toBeTruthy();
  expect(screen.getByText("Unavailable")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Empty folders" }).textContent).toContain("0 B");
  expect(screen.queryByRole("checkbox")).toBeNull();
  expect(Array.from(view.container.querySelectorAll<HTMLElement>(".cleanup-comparison span"), el => el.style.width))
    .toEqual(["50%", "100%"]);
  await user.click(screen.getByRole("button", { name: "App caches" }));
  expect(screen.getByText(/without individual files/)).toBeTruthy();
  expect(calls).toEqual(["storage_report", "cleanup_plan"]);
  await user.click(screen.getByRole("button", { name: media.title }));
  await screen.findByText("/sdcard/Sent/example-49.jpg");
  expect(screen.queryByText("/sdcard/Sent/example-50.jpg")).toBeNull();
  view.rerender(<Storage serial={plan.serial} language="it" />);
  expect(screen.getByText("Contenuti personali")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Mostra altri" }));
  await screen.findByText("/sdcard/Sent/example-50.jpg");
  await user.click(screen.getByRole("button", { name: "Report dello spazio" }));
  await user.click(screen.getByRole("button", { name: "Pulizia" }));
  expect(screen.getByText("Cartelle vuote")).toBeTruthy();
  expect(calls).toEqual(["storage_report", "cleanup_plan", "cleanup_group", "cleanup_group"]);
});

test("reject another phone's report and ignore late results after a switch", async () => {
  let finish: (value: CleanupPlan) => void = () => { throw new Error("not started"); };
  let delayed = false;
  mockIPC(command => {
    if (command === "storage_report") return null;
    if (command === "cleanup_plan" && delayed) return new Promise(resolve => { finish = resolve; });
    return { ...plan, serial: "FAKE456" };
  });
  const user = userEvent.setup();
  const view = render(<Storage serial={plan.serial} language="it" />);
  await screen.findByText(/Collega questo telefono/);
  await user.click(screen.getByRole("button", { name: "Pulizia" }));
  await screen.findByRole("alert");
  expect(screen.queryByText("Contenuti personali")).toBeNull();
  delayed = true;
  await user.click(screen.getByRole("button", { name: "Ripeti scansione" }));
  await screen.findByRole("status");
  view.rerender(<Storage serial="FAKE456" language="it" />);
  await act(async () => finish(plan));
  expect(screen.queryByText("Contenuti personali")).toBeNull();
  expect(screen.getByRole("heading").textContent).toBe("Memoria interna");
});
