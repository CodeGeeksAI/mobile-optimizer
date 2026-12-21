// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { afterEach, expect, test } from "vitest";
import { Trash } from "../src/Trash";

afterEach(() => {
  cleanup();
  clearMocks();
});

const serial = "SAMPLE";
const item = { id: "item", path: "Photo.jpg", size: 40, stored_at: 1700000000, expires_at: 1702592000,
  eligible: true, status: "available" };
const volume = { id: "disk", path: "External", available: true, days: "30", free_bytes: 4096,
  used_bytes: 40, recoverable: 1, items: [item] };

test.each([
  ["en", "Retention", "Save retention", "Review emptying trash", "Remove permanently", "Shortening retention", "Volume unavailable"],
  ["it", "Conservazione", "Salva conservazione", "Rivedi svuotamento", "Elimina definitivamente", "Accorciare la durata", "Volume non disponibile"],
] as const)("review changes with the phone absent in %s", async (language, policy, save, empty, remove, warning, offline) => {
  const calls: string[] = [];
  let days = volume.days;
  mockIPC((command, args) => {
    const input = args as { serial: string; request: { action: string; confirm: boolean; days: string; review: string } };
    expect(input.serial).toBe(serial);
    if (command === "list_trash") return { serial, volumes: [{ ...volume, days },
      { ...volume, id: "offline", available: false, free_bytes: null, used_bytes: null, recoverable: null, items: [] }] };
    expect(command).toBe("change_trash");
    const { action, confirm, review } = input.request;
    calls.push(action + "/" + String(confirm));
    if (confirm) {
      expect(review).toBe(action);
      if (action === "retention") days = input.request.days;
    }
    return { serial, action, volume: volume.id, previous: days, days: input.request.days ?? days,
      review: action, status: confirm ? "complete" : "preview", count: 1, bytes: 40, items: [item] };
  });
  const user = userEvent.setup();
  render(<Trash serial={serial} language={language} />);
  expect(await screen.findByText(new RegExp(offline))).toBeTruthy();
  await user.selectOptions(screen.getByLabelText(policy), "7");
  expect(await screen.findByText(new RegExp(warning))).toBeTruthy();
  expect(days).toBe("30");
  await user.click(screen.getByText(save));
  expect(days).toBe("7");
  await user.click(await screen.findByText(empty));
  expect(calls).toEqual(["retention/false", "retention/true", "empty/false"]);
  await user.click(await screen.findByText(remove));
  expect(calls.at(-1)).toBe("empty/true");
});

test.each([
  ["en","Recover to computer…","Recover this copy","Cancel","Verified copy saved","A file already has this name"],
  ["it","Recupera sul computer…","Recupera questa copia","Annulla","Copia verificata e salvata","Esiste già un file"],
] as const)("recover to chosen folder, cancellation and collision in %s", async (language, choose, confirm, cancel, saved, conflict) => {
  const calls: boolean[] = [];
  let collision = false;
  mockIPC((command,args) => {
    if (command === "list_trash") return { serial, volumes: [volume] };
    if (command === "choose_folder") return "/Output";
    expect(command).toBe("recover_trash");
    const { record, review, confirm, folder } = args as {record: string; review?:string; confirm:boolean; folder:string};
    expect(record).toBe(item.id);
    expect(folder).toBe("/Output");
    expect(review).toBe(confirm ? "exact" : undefined);
    calls.push(confirm);
    return { ...item, record, serial, destination: "/Output/Photo.jpg",
      status: collision ? "blocked" : confirm ? "complete" : "preview", review: collision ? null : "exact",
      outcome: collision ? "collision" : confirm ? "recovered" : "ready" };
  });
  const user = userEvent.setup();
  render(<Trash serial={serial} language={language} />);
  await user.click(await screen.findByText(choose));
  expect(await screen.findByText("/Output/Photo.jpg")).toBeTruthy();
  await user.click(screen.getByText(cancel));
  expect(calls).toEqual([false]);
  await user.click(screen.getByText(choose));
  await user.click(await screen.findByText(confirm));
  expect(await screen.findByText(saved)).toBeTruthy();
  collision = true;
  await user.click(screen.getByText(choose));
  expect(await screen.findByText(new RegExp(conflict))).toBeTruthy();
  expect(screen.queryByText(saved)).toBeNull();
  expect(calls).toEqual([false,false,true,false]);
});

test.each([
  ["en", "Restore to phone…", "Restore to this phone", "Cancel", "Restored and verified on the phone", "original path is occupied", "computer instead"],
  ["it", "Ripristina sul telefono…", "Ripristina su questo telefono", "Annulla", "File ripristinato e verificato sul telefono", "percorso originale è occupato", "sul computer"],
] as const)("restore only to the reviewed phone location in %s", async (language, open, apply, cancel, done, conflict, alternative) => {
  const calls: boolean[] = [];
  let occupied = false;
  mockIPC((command, args) => {
    if (command === "list_trash") return { serial, volumes: [volume] };
    expect(command).toBe("restore_trash");
    const { confirm } = args as { confirm: boolean };
    expect(args).toEqual({ serial, record: item.id, confirm, review: confirm ? "exact" : undefined });
    calls.push(confirm);
    return { ...item, record: item.id, serial, destination: item.path,
      status: occupied ? "blocked" : confirm ? "complete" : "preview", review: occupied ? null : "exact",
      outcome: occupied ? "collision" : confirm ? "restored" : "ready" };
  });
  const user = userEvent.setup();
  const view = render(<Trash serial={serial} language={language} />);
  expect((await screen.findByText(open) as HTMLButtonElement).disabled).toBe(true);
  view.rerender(<Trash serial={serial} language={language} connected />);
  await user.click(screen.getByText(open));
  expect(await screen.findByText(new RegExp(serial))).toBeTruthy();
  await user.click(screen.getByText(cancel));
  expect(calls).toEqual([false]);
  await user.click(screen.getByText(open));
  await user.click(await screen.findByText(apply));
  expect(await screen.findByText(done)).toBeTruthy();
  occupied = true;
  await user.click(screen.getByText(open));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain(conflict);
  expect(alert.textContent).toContain(alternative);
  expect(screen.queryByText(apply)).toBeNull();
  expect(calls).toEqual([false,false,true,false]);
});

test("a redirected restore preview cannot be approved", async () => {
  mockIPC((command) => command === "list_trash" ? { serial, volumes: [volume] } :
    { ...item, record: item.id, serial, destination: "/other", status: "preview", review: "wrong", outcome: "ready" });
  render(<Trash serial={serial} language="en" connected />);
  await userEvent.click(await screen.findByText("Restore to phone…"));
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.queryByText("Restore to this phone")).toBeNull();
});
