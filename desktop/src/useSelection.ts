import { useSpacePlan } from "./SpacePlan";
import { invoke } from "@tauri-apps/api/core";
import { useMemo, useRef, useState } from "react";
import type { PhoneFile, ScanEvent } from "./useFileScan";

type ScanStatus = Extract<ScanEvent, { event: "batch" }>["data"]["status"];
export type FileIdentity = Pick<PhoneFile, "id" | "path" | "modified" | "size">;

interface SelectionSnapshot {
  files: FileIdentity[];
  manual?: string[];
  set_aside?: string[];
  captured_ms?: Record<string, number>;
  excluded: string[];
  scope: { count: number; status: ScanStatus } | null;
}

export interface FileSelection extends SelectionSnapshot {
  needs_review?: string[];
  serial: string;
  count: number;
  bytes: number;
  previous: SelectionSnapshot | null;
}

type SelectionEdit =
  | { action: "mark"; id: string; files: FileIdentity[] }
  | { action: "unmark"; id: string }
  | { action: "select-matching" | "add-matching" | "narrow"; files: FileIdentity[]; scan_status: ScanStatus }
  | { action: "clear" | "undo" | "for-removal" };

export function useSelection(serial: string, onEdit?: () => void) {
  const space = useSpacePlan();
  const [selection, setSelection] = useState<FileSelection>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const editing = useRef(false);
  const selectedIds = useMemo(() => new Set(selection?.files.map(file => file.id)), [selection]);

  async function prepare(update: SelectionEdit, base: FileSelection | null | undefined = selection) {
    const next = await invoke<FileSelection>("edit_selection", { edit: { ...update, serial, selection: base } });
    if (next.serial !== serial) throw new Error("invalid_selection");
    return next;
  }

  async function edit(update: SelectionEdit) {
    if (editing.current) return;
    editing.current = true;
    setBusy(true);
    setFailed(false);
    try {
      const next = await prepare(update);
      setSelection(next);
      if (update.action === "unmark" && next.excluded.includes(update.id)) space?.exclude(update.id);
      onEdit?.();
      return next;
    } catch {
      setFailed(true);
    } finally {
      editing.current = false;
      setBusy(false);
    }
  }

  function toggle(file: FileIdentity) {
    return selectedIds.has(file.id)
      ? edit({ action: "unmark", id: file.id })
      : edit({ action: "mark", id: file.id, files: [file] });
  }

  // Only an in-memory snapshot previously returned by the selection engine.
  function restore(snapshot?: FileSelection) {
    if (!editing.current && (!snapshot || snapshot.serial === serial)) setSelection(snapshot);
  }

  return { selection, selectedIds, busy, failed, edit, toggle, restore, prepare };
}
