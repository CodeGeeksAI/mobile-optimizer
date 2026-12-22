import type { OptimizationRequest } from "./Optimization";
import type { useSpacePlan } from "./SpacePlan";
import type { AppFilter } from "./useApps";
import type { Indicator } from "./useHealth";

export type Group = "temp-files" | "thumbnail-cache" | "gallery-bin" | "app-installers" |
  "whatsapp-sent" | "app-caches" | "empty-folders";

export type MaintenanceProposal =
  | { action: "analysis" | "priorities" }
  | { action: "space"; target_bytes: number; exclude_photos: boolean }
  | { action: "uninstall" | "clear-data"; package: string }
  | { action: "restore-access"; record: string }
  | OptimizationRequest
  | { action: "apps"; filter: AppFilter; days?: number }
  | { action: "cleanup"; group?: Group }
  | { action: "health"; indicator?: Indicator }
  | { action: "performance" }
  | { action: "diagnostics"; days: 7 | 30 | 90 }
  | { action: "diagnostics"; date_from: string; date_to: string };

export type MaintenanceRoute = {
  revision: { current: number };
  open: (proposal: MaintenanceProposal, space: ReturnType<typeof useSpacePlan>) => void;
};
