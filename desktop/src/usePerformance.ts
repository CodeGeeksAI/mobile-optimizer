import { useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";

export type PerformanceReport = {
  serial: string;
  top: number;
  measured_at: string;
  total_ram_bytes: number | null;
  available_ram_bytes: number | null;
  swap_free_bytes: number | null;
  swap_total_bytes: number | null;
  total_bytes: number | null;
  free_bytes: number | null;
  temperature_c: number | null;
  cpu_percent: number | null;
  cores: number | null;
  sample_seconds: number;
  hot: boolean;
  low_storage: boolean;
  load: [number, number, number] | null;
  animations: {
    window_animation_scale: string | null;
    transition_animation_scale: string | null;
    animator_duration_scale: string | null;
  };
  by_memory: { name: string; pss_bytes: number }[] | null;
  by_cpu: { name: string; core_percent: number; resident_bytes: number }[] | null;
};

// Workspace remounts on disconnect, phone or customer change. Keep results here
// across navigation, without caching private process information on disk.
export function usePerformance(serial?: string) {
  const generation = useRef(0);
  const [count, setCount] = useState("5");
  const [report, setReport] = useState<PerformanceReport>();
  const [status, setStatus] = useState<"idle" | "reading" | "failed">("idle");

  async function measure() {
    const top = Number(count);
    if (!serial || status === "reading" || !Number.isInteger(top) || top < 1 || top > 100) return;
    const revision = generation.current;
    setStatus("reading");
    try {
      const reading = await invoke<PerformanceReport>("performance_report", { serial, top });
      if (generation.current !== revision) return;
      if (reading.serial !== serial || reading.top !== top || !Number.isFinite(Date.parse(reading.measured_at))) {
        throw new Error("invalid_report");
      }
      setReport(reading);
      setStatus("idle");
    } catch {
      if (generation.current === revision) setStatus("failed");
    }
  }

  function invalidate() {
    generation.current++;
    setReport(undefined);
    setStatus("idle");
  }

  function accept(result: PerformanceReport) {
    generation.current++;
    setCount(String(result.top));
    setReport(result);
    setStatus("idle");
  }

  return { count, setCount, report, status, measure, invalidate, accept };
}

export type PerformanceState = ReturnType<typeof usePerformance>;
