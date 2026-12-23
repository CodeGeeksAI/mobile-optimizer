import { useEffect, useState } from "react";
import { invoke } from "@tauri-apps/api/core";

export type Indicator = "charge_percent" | "battery_condition" | "temperature_c" | "available_ram_bytes" |
  "free_bytes" | "uptime_days" | "patch_age_days";
type Reading = { value: number | null; status: "ok" | "warning" | "info" | "unavailable" };
export type HealthSummary = Record<Indicator, Reading> & {
  serial: string;
  measured_at: string;
  security_patch: string | null;
};

const interval = 60_000;
// Allow one refresh plus the native timeout. Never show an old sample as current.
const lifetime = 90_000;
export type HealthState = { report?: HealthSummary; problem?: "failed" | "stale" };

export function useHealth(serial?: string) {
  const [state, setState] = useState<HealthState>({});
  useEffect(() => {
    if (!serial) return;
    let closed = false;
    let next: number;
    let expire: number;
    async function read() {
      try {
        const report = await invoke<HealthSummary>("health_summary", { serial });
        if (closed) return;
        const age = Date.now() - Date.parse(report.measured_at);
        if (report.serial !== serial || !Number.isFinite(age)) throw new Error("invalid_report");
        window.clearTimeout(expire);
        if (age < 0 || age >= lifetime) {
          setState({ problem: "stale" });
        } else {
          setState({ report });
          expire = window.setTimeout(() => setState({ problem: "stale" }), lifetime - age);
        }
      } catch {
        if (closed) return;
        window.clearTimeout(expire);
        setState({ problem: "failed" });
      }
      next = window.setTimeout(read, interval);
    }
    void read();
    return () => {
      closed = true;
      window.clearTimeout(next);
      window.clearTimeout(expire);
    };
  }, [serial]);
  return state;
}
