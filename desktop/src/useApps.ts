import { invoke } from "@tauri-apps/api/core";
import type { ChangeResult } from "./AppChange";
import { useState } from "react";

export type AppEntry = {
  package: string;
  name: string | null;
  preinstalled: boolean;
  status: "installed" | "tested" | "untested" | "protected" | "unclassified";
  protection: "essential" | "family" | "keyboard" | "home" | null;
  note: string | null;
  note_it?: string | null;
  app_bytes: number | null;
  data_bytes: number | null;
  cache_bytes: number | null;
  total_bytes: number | null;
  last_used: string | null;
  idle_days: number | null;
};

export type AppInventory = { serial: string; measured_at: string; apps: AppEntry[] };
export type AppFilter = "all" | "unused" | "preinstalled";
export type AppSort = "total_bytes" | "held" | "cache_bytes" | "idle_days" | "name";

// The active workspace owns both inventory and view state across navigation.
export function useApps(serial?: string) {
  const [report, setReport] = useState<AppInventory>();
  const [status, setStatus] = useState<"idle" | "reading" | "failed">("idle");
  const [changing, setChanging] = useState(false);
  const [change, setChange] = useState<ChangeResult>();
  const [filter, setFilter] = useState<AppFilter>("all");
  const [days, setDays] = useState("60");
  const [sort, setSort] = useState<AppSort>("total_bytes");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string>();

  async function scan() {
    if (!serial || status === "reading") return;
    setStatus("reading");
    setSelected(undefined);
    try {
      const inventory = await invoke<AppInventory>("app_inventory", { serial });
      if (inventory.serial !== serial || !Number.isFinite(Date.parse(inventory.measured_at))) {
        throw new Error("invalid_report");
      }
      setReport(inventory);
      setStatus("idle");
      return inventory;
    } catch {
      setReport(undefined);
      setStatus("failed");
    }
  }

  function accept(inventory: AppInventory) {
    setSelected(undefined);
    setReport(inventory);
    setStatus("idle");
    setChange(undefined);
  }

  function changeFinished(result: ChangeResult) {
    setChanging(false);
    setChange(result);
    void scan();
  }

  function refreshAfterRestore() {
    setChanging(false);
    setChange(undefined);
    void scan();
  }

  return { changing, setChanging, change, changeFinished, refreshAfterRestore, serial, report, setReport, status, accept, scan, filter, setFilter, days, setDays,
    sort, setSort, query, setQuery, selected, setSelected };
}

export type AppsState = ReturnType<typeof useApps>;
