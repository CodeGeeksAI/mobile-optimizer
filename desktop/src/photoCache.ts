import { useEffect, useState } from "react";
import type { FileIdentity } from "./useSelection";

const MAX_IN_SESSION = 120;
const MAX_PER_PHONE = 60;
const memory = new Map<string, string>();
const event = "thumbnail-cache-change";
const preference = (serial: string) => `thumbnail.keep.${serial}`;
const prefix = (serial: string) => `thumbnail.image.${encodeURIComponent(serial)}:`;
const cacheKey = (serial: string, file: FileIdentity) => `${prefix(serial)}${file.id}-${file.size}-${file.modified}`;

function persisted(serial: string) {
  return Object.keys(window.localStorage).filter(key => key.startsWith(prefix(serial)));
}

export function clearThumbnails(serial: string) {
  for (const key of memory.keys()) if (key.startsWith(prefix(serial))) memory.delete(key);
  for (const key of persisted(serial)) window.localStorage.removeItem(key);
  window.dispatchEvent(new CustomEvent(event, { detail: serial }));
}

export function keepThumbnails(serial: string) {
  return window.localStorage.getItem(preference(serial)) === "true";
}

export function setKeepThumbnails(serial: string, keep: boolean) {
  if (keep) {
    window.localStorage.setItem(preference(serial), "true");
    for (const [key, image] of memory) {
      if (key.startsWith(prefix(serial))) saveThumbnail(serial, key, image);
    }
  } else {
    window.localStorage.removeItem(preference(serial));
    clearThumbnails(serial);
  }
}

export function useThumbnailRevision(serial: string) {
  const [revision, advance] = useState(0);
  useEffect(() => {
    function changed(change: Event) {
      if ((change as CustomEvent<string>).detail === serial) advance(value => value + 1);
    }
    window.addEventListener(event, changed);
    return () => window.removeEventListener(event, changed);
  }, [serial]);
  return revision;
}

export function cachedThumbnail(serial: string, file: FileIdentity) {
  const key = cacheKey(serial, file);
  const hit = memory.get(key) ?? (keepThumbnails(serial) ? window.localStorage.getItem(key) : null);
  return hit?.startsWith("data:image/jpeg;base64,") ? hit : undefined;
}

export async function makeThumbnail(source: string) {
  const image = new Image();
  image.src = source;
  await image.decode();
  const canvas = document.createElement("canvas");
  const scale = Math.min(1, 320 / Math.max(image.naturalWidth, image.naturalHeight));
  canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
  const context = canvas.getContext("2d");
  if (!context) throw Error("unsupported");
  context.fillStyle = "#eef3f8";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", 0.75);
}

export function cacheThumbnail(serial: string, file: FileIdentity, source: string) {
  if (source.length > 100_000 || !source.startsWith("data:image/jpeg;base64,")) return;
  const key = cacheKey(serial, file);
  memory.delete(key);
  memory.set(key, source);
  if (memory.size > MAX_IN_SESSION) memory.delete(memory.keys().next().value!);
  if (keepThumbnails(serial)) saveThumbnail(serial, key, source);
}

function saveThumbnail(serial: string, key: string, source: string) {
  const entries = persisted(serial).filter(existing => existing !== key);
  if (entries.length >= MAX_PER_PHONE) window.localStorage.removeItem(entries[0]);
  try { window.localStorage.setItem(key, source); } catch { /* The in-memory thumbnail remains available. */ }
}
