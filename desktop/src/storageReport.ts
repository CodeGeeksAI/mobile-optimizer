import { invoke } from "@tauri-apps/api/core";

export interface StorageReport {
  serial: string;
  measured_at: string;
  root: string;
  total_bytes: number;
  used_bytes: number;
  free_bytes: number;
  android_categories: {
    status: "cached" | "unavailable";
    rows: { name: string; bytes: number }[];
  };
  files: {
    status: "complete" | "partial" | "unavailable";
    count: number | null;
    bytes: number | null;
    categories: { name: string; count: number; bytes: number }[];
    folders: { path: string; count: number; bytes: number }[];
    largest: { path: string; category: string; modified: string; bytes: number }[];
  };
}

export function readStorage(serial: string) {
  return invoke<StorageReport>("storage_report", { serial });
}

export function readSavedStorage(serial: string) {
  return invoke<StorageReport | null>("saved_storage_report", { serial });
}
