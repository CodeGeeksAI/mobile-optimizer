import { Channel, invoke } from "@tauri-apps/api/core";
import type { FileIdentity } from "./useSelection";

export type Failure = "unavailable" | "unsupported" | "too_large" | "changed" | "cancelled";
export type Preview = { status: "ready"; source: string; mime: string } | { status: Failure };

export function readPreview(serial: string, file: FileIdentity, kind: "photo" | "media" | "pdf", receive: (result: Preview) => void) {
  const events = new Channel<null | ({ serial: string; id: string } & (
    { status: "ready"; mime: string; content: string } | { status: Failure }
  ))>(result => {
    if (!active) return;
    if (!result || result.serial !== serial || result.id !== file.id) receive({ status: "unavailable" });
    else if (result.status === "ready") receive({ status: "ready", source: `data:${result.mime};base64,${result.content}`, mime: result.mime });
    else receive({ status: result.status });
  });
  let active = true;
  const request = invoke<number>("start_preview", { request: { serial, file, kind }, events });
  request.catch(() => { if (active) receive({ status: "unavailable" }); });
  return () => {
    active = false;
    request.then(id => invoke("cancel_preview", { id })).catch(() => {});
  };
}
