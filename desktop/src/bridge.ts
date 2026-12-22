import { invoke } from "@tauri-apps/api/core";

export interface Phone {
  serial: string;
  model: string;
  android: string;
  manufacturer?: string;
  api_level?: string;
  security_patch?: string;
  adb_version?: string;
  battery: number | null;
  total: number | null;
  free: number | null;
}

export type Problem = "checking" | "no_device" | "unauthorized" | "offline" |
  "missing_adb" | "multiple_devices" | "adb_error" | "engine_unavailable";

export interface Profile {
  serial: string;
  name: string;
  last_seen: string;
}

export type Connection = {
  profiles?: Profile[];
  profile_error?: boolean;
  devices: { serial: string; state: string }[];
} & ({ status: "ready"; phone: Phone } | { status: Problem; phone?: never });

export async function connection(serial?: string): Promise<Connection> {
  try {
    const result = await invoke<Connection>("connection", { serial });
    if (result.status === "ready" && (!result.phone?.serial || (serial && result.phone.serial !== serial))) {
      return { status: "adb_error", devices: [] };
    }
    return result;
  } catch (error) {
    return {
      status: error === "engine_unavailable" ? error : "adb_error",
      devices: [],
    };
  }
}

export async function renameProfile(serial: string, name: string): Promise<Profile> {
  const result = await invoke<{ profiles: Profile[] }>("rename_profile", { serial, name });
  const saved = result.profiles.find(profile => profile.serial === serial);
  if (!saved) throw new Error("invalid_profile");
  return saved;
}

export type AdbSetupFailure = "busy" | "download_failed" | "invalid_archive" |
  "local_error" | "unsupported_platform" | "engine_unavailable";

export type AdbSetup = { status: "confirmation_required"; version: string; destination: string } |
  { status: "available" | "installed" | AdbSetupFailure };

export async function adbSetup(confirm: boolean): Promise<AdbSetup> {
  try {
    return await invoke<AdbSetup>("adb_setup", { confirm });
  } catch {
    return { status: "engine_unavailable" };
  }
}

export async function openAdbLicense(): Promise<void> {
  await invoke("open_adb_license");
}
