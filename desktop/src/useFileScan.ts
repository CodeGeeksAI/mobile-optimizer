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
  uncertain?: string[];
}

interface Scan {
  files: PhoneFile[];
  status: "scanning" | "complete" | "partial" | "cancelled" | "failed";
  count: number;
  bytes: number;
  sources: string[];
  gaps: string[];
}

export type ScanEvent =
  | { event: "batch"; data: Scan & { serial: string } }
  | { event: "final"; data: Omit<Scan, "files"> & { serial: string } }
  | { event: "failure" };

const initial: Scan = {
  files: [], status: "scanning", count: 0, bytes: 0, sources: [], gaps: [],
};

export function useFileScan(serial: string) {
  const [scan, update] = useState<Scan>(initial);
  const stop = useRef(() => {});

  useEffect(() => {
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
          ? { ...previous, status }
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
    stop.current = cancel;
    return cancel;
  }, [serial]);

  return { scan, cancel() {
    stop.current();
    update(previous => ({ ...previous, status: "cancelled" }));
  }};
}
