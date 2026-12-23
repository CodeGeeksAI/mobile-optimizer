// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { PhotoPreview, PhotoThumbnail } from "../src/PhotoPreview";
import { cacheThumbnail, cachedThumbnail, clearThumbnails, keepThumbnails, setKeepThumbnails } from "../src/photoCache";
import type { PhoneFile } from "../src/useFileScan";

const image = { id: "sample", path: "/sdcard/DCIM/Sample.png", modified: 1700000000, size: 12, category: "Images" } as PhoneFile;
const thumbnail = "data:image/jpeg;base64,YQ==";
beforeEach(() => {
  const storage: Record<string, string> = {};
  Object.defineProperties(storage, {
    getItem: { value: (key: string) => storage[key] ?? null },
    setItem: { value: (key: string, value: string) => { storage[key] = value; } },
    removeItem: { value: (key: string) => { delete storage[key]; } },
  });
  vi.stubGlobal("localStorage", storage);
});
afterEach(() => {
  cleanup();
  clearMocks();
  clearThumbnails("FAKE123");
  clearThumbnails("FAKE456");
  vi.unstubAllGlobals();
});

test("preview can zoom and navigate, then releases the prior read", async () => {
  const calls: string[] = [];
  const cancelled: number[] = [];
  const navigate = vi.fn();
  mockIPC((command, value) => {
    calls.push(command);
    if (command === "cancel_preview") {
      cancelled.push((value as { id: number }).id);
      return;
    }
    const { request, events } = value as { request: { serial: string; file: PhoneFile }; events: { onmessage(data: unknown): void } };
    const status = request.file.id === "sample" ? "ready" : "unsupported";
    events.onmessage({ serial: request.serial, id: request.file.id, status, mime: "image/png", content: "YWJjZA==" });
    return calls.length;
  });
  const user = userEvent.setup();
  const props = { serial: "FAKE123", file: image, fallback: <span>image icon</span>, language: "it" as const, navigate };
  const view = render(<PhotoPreview {...props} />);
  expect(screen.getByAltText("Sample.png").getAttribute("src")).toMatch(/^data:image\/png/);
  await user.click(screen.getByRole("button", { name: "Ingrandisci" }));
  expect(screen.getByText("200%")).toBeTruthy();
  screen.getByRole("region", { name: "Anteprima foto" }).focus();
  await user.keyboard("{ArrowRight}");
  expect(navigate).toHaveBeenLastCalledWith(1);
  view.rerender(<PhotoPreview {...props} file={{ ...image, id: "next" }} />);
  await user.keyboard("{ArrowLeft}");
  expect(navigate).toHaveBeenLastCalledWith(-1);
  expect(screen.getByText(/formato immagine non è supportato/)).toBeTruthy();
  expect(screen.getByText("image icon")).toBeTruthy();
  expect(cancelled).toEqual([1]);
  expect(calls.every(command => command === "start_preview" || command === "cancel_preview")).toBe(true);
});

test("only visible tiles request photos, with at most three thumbnail reads in flight", async () => {
  const observed: (() => void)[] = [];
  const started: string[] = [];
  vi.stubGlobal("IntersectionObserver", class {
    constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
      observed.push(() => callback([{ isIntersecting: true }]));
    }
    observe() {}
    disconnect() {}
  });
  mockIPC((command, value) => {
    if (command === "cancel_preview") return;
    expect(command).toBe("start_preview");
    started.push((value as { request: { file: PhoneFile } }).request.file.id);
    return started.length;
  });
  render(<>{Array.from({ length: 60 }, (_, i) => <PhotoThumbnail key={i} serial="FAKE123"
    file={{ ...image, id: String(i) }} fallback={<span>image icon</span>} />)}</>);
  expect(started).toEqual([]);
  await act(async () => observed.slice(0, 5).forEach(intersect => intersect()));
  expect(started).toEqual(["0", "1", "2"]);
});

test("thumbnail persistence is opt-in and clearing one phone preserves unrelated data", () => {
  window.localStorage.setItem("theme", "dark");
  cacheThumbnail("FAKE123", image, thumbnail);
  expect(cachedThumbnail("FAKE123", image)).toBe(thumbnail);
  expect(cachedThumbnail("FAKE456", image)).toBeUndefined();
  expect(Object.keys(window.localStorage)).toEqual(["theme"]);
  cacheThumbnail("FAKE456", image, thumbnail);
  setKeepThumbnails("FAKE456", true);
  expect(Object.keys(window.localStorage).some(key => key.startsWith("thumbnail.image.FAKE456:"))).toBe(true);
  clearThumbnails("FAKE123");
  expect(cachedThumbnail("FAKE123", image)).toBeUndefined();
  expect(cachedThumbnail("FAKE456", image)).toBe(thumbnail);
  clearThumbnails("FAKE456");
  expect(cachedThumbnail("FAKE456", image)).toBeUndefined();
  expect(keepThumbnails("FAKE456")).toBe(true);
  expect(window.localStorage.getItem("theme")).toBe("dark");
});
