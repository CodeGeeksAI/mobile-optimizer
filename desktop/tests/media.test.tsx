// @vitest-environment jsdom
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { MediaPreview } from "../src/MediaPreview";
import type { PhoneFile } from "../src/useFileScan";

const serial = "FAKE123";
const fixtures = resolve("../plugins/mobile-optimizer/tests/fixtures");
const file = (id: string, category: string) => ({ id, path: `/sdcard/${id}`, modified: 1700000000, size: 12, category }) as PhoneFile;
const wav = readFileSync(resolve(fixtures, "preview-note.wav")).toString("base64");
const pdf = readFileSync(resolve(fixtures, "preview-two-pages.pdf")).toString("base64");

afterEach(() => {
  cleanup();
  clearMocks();
  vi.restoreAllMocks();
});

test("explicit playback uses a local object URL, then stops and releases it on navigation", async () => {
  const pause = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
  const load = vi.spyOn(HTMLMediaElement.prototype, "load").mockImplementation(() => {});
  const create = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:local-audio");
  const revoke = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
  const commands: string[] = [];
  mockIPC((command, value) => {
    commands.push(command);
    if (command === "cancel_preview") return;
    const { request, events } = value as { request: { kind: string; file: PhoneFile }; events: { onmessage(data: unknown): void } };
    expect(request.kind).toBe("media");
    const valid = request.file.id === "Tone.wav";
    events.onmessage({ serial, id: request.file.id, status: valid ? "ready" : "unsupported", mime: "audio/wav", content: wav });
    return 7;
  });
  const user = userEvent.setup();
  const props = { serial, language: "en" as const, kind: "media" as const };
  const view = render(<MediaPreview key="tone" {...props} file={file("Tone.wav", "Audio")} />);
  expect(commands).toEqual([]);
  await user.click(screen.getByText("Open playback"));
  const player = screen.getByLabelText("Tone.wav") as HTMLAudioElement;
  expect(player.controls).toBe(true);
  expect(player.getAttribute("src")).toBe("blob:local-audio");
  expect(create.mock.calls[0][0]).toBeInstanceOf(Blob);
  expect((create.mock.calls[0][0] as Blob).type).toBe("audio/wav");
  view.rerender(<MediaPreview key="invalid" {...props} file={file("Invalid.wav", "Audio")} />);
  expect(pause).toHaveBeenCalledOnce();
  expect(load).toHaveBeenCalledOnce();
  expect(player.hasAttribute("src")).toBe(false);
  expect(revoke).toHaveBeenCalledWith("blob:local-audio");
  await user.click(screen.getByText("Open playback"));
  expect(screen.getByText("This file cannot be played or opened here.")).toBeTruthy();
  expect(commands).toEqual(["start_preview", "cancel_preview", "start_preview"]);
});

test("PDF pages render on demand without rereading the file", async () => {
  const pages: number[] = [];
  let reads = 0;
  mockIPC((command, value) => {
    if (command === "cancel_preview") return;
    if (command === "render_pdf_page") {
      const { content, page } = value as { content: string; page: number };
      expect(content).toBe(pdf);
      pages.push(page);
      return { pages: 2, png: page === 1 ? "AAAA" : "BBBB" };
    }
    expect(command).toBe("start_preview");
    const { request, events } = value as { request: { kind: string; file: PhoneFile }; events: { onmessage(data: unknown): void } };
    expect(request.kind).toBe("pdf");
    events.onmessage({ serial, id: request.file.id, status: "ready", mime: "application/pdf", content: pdf });
    return ++reads;
  });
  const user = userEvent.setup();
  render(<MediaPreview serial={serial} file={file("Pages.pdf", "Documents")} language="it" kind="pdf" />);
  await user.click(screen.getByText("Apri PDF"));
  expect(await screen.findByAltText("Pagina 1")).toBeTruthy();
  await user.click(screen.getByLabelText("Pagina PDF successiva"));
  expect((await screen.findByAltText("Pagina 2")).getAttribute("src")).toBe("data:image/png;base64,BBBB");
  expect((screen.getByLabelText("Pagina PDF successiva") as HTMLButtonElement).disabled).toBe(true);
  expect(reads).toBe(1);
  expect(pages).toEqual([1, 2]);
  await user.click(screen.getByText("Chiudi anteprima"));
  expect(screen.queryByAltText("Pagina 2")).toBeNull();
});

test("oversized videos explain the limit before playback and never start a read", () => {
  const commands: string[] = [];
  mockIPC(command => commands.push(command));
  const props = { serial, kind: "media" as const, language: "en" as const };
  const video = file("Demo.mp4", "Videos");
  const limit = Number(execFileSync("python3", ["-B", "-c",
    'from mobopt.preview import LIMITS; print(LIMITS["media"])',
  ], { cwd: resolve("../plugins/mobile-optimizer/scripts"), encoding: "utf8" }));
  const view = render(<MediaPreview {...props} file={{ ...video, size: limit + 1 }} />);
  expect(screen.queryByText("Open playback")).toBeNull();
  expect(screen.getByText(/48 MiB/)).toBeTruthy();
  view.rerender(<MediaPreview {...props} file={{ ...video, size: limit }} />);
  expect(screen.getByText("Open playback")).toBeTruthy();
  expect(commands).toEqual([]);
});
