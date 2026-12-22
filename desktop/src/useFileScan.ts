import { Channel, invoke } from "@tauri-apps/api/core";
import { useEffect, useRef, useState } from "react";

export interface PhoneFile {
  id: string;
  path: string;
  size: number;
  modified: number;
  captured?: string | null;
  captured_ms?: number | null;
  downloaded_ms?: number | null;
  downloaded?: string | null;
  date?: { day: string | null; source: string };
  category: string;
  origin?: string;
  categories?: string[];
  photo_evidence?: string;
  uncertain?: string[];
}

export interface Scan {
  files: PhoneFile[];
  measured_at?: string | null;
  status: "scanning" | "complete" | "partial" | "cancelled" | "failed";
  count: number;
  bytes: number;
  sources: string[];
  gaps: string[];
  gap_reasons?: Record<string, string>;
  error?: string | null;
}

export type ScanEvent =
  | { event: "batch"; data: Scan & { serial: string } }
  | { event: "final"; data: Omit<Scan, "files"> & { serial: string } }
  | { event: "failure" };

const initial: Scan = {
  files: [], status: "scanning", count: 0, bytes: 0, sources: [], gaps: [],
};

function stream(serial: string, publish: (scan: Scan) => void) {
  let snapshot = initial;
  function update(change: (previous: Scan) => Scan) {
    snapshot = change(snapshot);
    publish(snapshot);
  }
  let active = true;
  const events = new Channel<ScanEvent>(message => {
    if (!active) return;
    if (message.event === "failure" || message.data.serial !== serial) {
      active = false;
      update(previous => ({ ...previous, status: "failed" }));
    } else if (message.event === "batch") {
      update(previous => ({ ...message.data, files: previous.files.concat(message.data.files) }));
    } else {
      active = false;
      const { status } = message.data;
      update(previous => status === "failed" || status === "cancelled"
        ? { ...previous, status, error: message.data.error }
        : { ...message.data, files: previous.files });
    }
  });
  const job = invoke<number>("scan_files", { serial, events });
  job.catch(() => {
    if (active) update(previous => ({ ...previous, status: "failed" }));
    active = false;
  });
  function cancel() {
    if (!active) return;
    active = false;
    job.then(id => invoke("cancel_scan", { id })).catch(() => {
      update(previous => ({ ...previous, status: "failed" }));
    });
  }
  return cancel;
}

export function useFileScan(serial: string) {
  const [scan, update] = useState<Scan>(initial);
  const stop = useRef(() => {});

  useEffect(() => {
    stop.current = stream(serial, update);
    return stop.current;
  }, [serial]);

  // A saved query starts a new scan. Keep the existing view until the new
  // scan, filters and any selection have all succeeded.
  function stage(ready: (fresh: Scan) => void) {
    return stream(serial, fresh => {
      if (fresh.status !== "scanning") ready(fresh);
    });
  }

  return { scan, stage, publish: update, cancel() {
    stop.current();
    update(previous => ({ ...previous, status: "cancelled" }));
  }};
}
