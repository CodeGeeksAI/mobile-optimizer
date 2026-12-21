import { useEffect, useRef, useState } from "react";
import { connection, renameProfile, type Connection } from "./bridge";
import { useOperatorSession } from "./OperatorSession";

export function useConnection() {
  const session = useOperatorSession();
  const original = useRef(session?.original);
  const [target, setTarget] = useState<string | undefined>(session?.original);
  const [result, setResult] = useState<Connection>({ status: "checking", devices: [] });
  const checkNow = useRef<(() => void) | null>(null);
  const profileRevision = useRef(0);

  useEffect(() => {
    let closed = false;
    let timer: number;
    let checking = false;
    let requested = false;
    async function check() {
      window.clearTimeout(timer);
      if (checking) {
        requested = true;
        return;
      }
      checking = true;
      const revision = profileRevision.current;
      const current = await connection(target);
      if (closed) return;
      checking = false;
      if (session?.operator) {
        if (original.current && current.phone?.serial !== original.current) {
          session.pause(original.current);
          return;
        }
        original.current ??= current.phone?.serial;
      }
      // An earlier doctor response can contain the name from before a save.
      if (revision === profileRevision.current) setResult(current);
      const delay = requested ? 0 : 3000;
      requested = false;
      timer = window.setTimeout(check, delay);
    }
    checkNow.current = check;
    void check();
    return () => {
      closed = true;
      checkNow.current = null;
      window.clearTimeout(timer);
    };
  }, [target, session]);

  function choose(serial?: string) {
    if (serial === target) return;
    if (session?.operator && original.current && serial !== original.current) {
      session.change("end");
      return;
    }
    // Keep the chooser usable while awaiting a new, serial-bound reading.
    setResult({ status: "checking", devices: result.devices, profiles: result.profiles });
    setTarget(serial);
  }

  async function rename(serial: string, name: string) {
    const saved = await renameProfile(serial, name);
    profileRevision.current++;
    setResult(previous => {
      const profiles = previous.profiles ?? [];
      return {
        ...previous,
        profiles: profiles.some(item => item.serial === saved.serial)
          ? profiles.map(item => item.serial === saved.serial ? saved : item)
          : [...profiles, saved],
      };
    });
    retry();
  }

  function retry() {
    checkNow.current?.();
  }

  const activeSerial = session?.operator ? result.phone?.serial : target ?? result.phone?.serial;
  const profile = result.profiles?.find(item => item.serial === activeSerial);
  const displayName = profile?.name || result.phone?.model || "Android";
  return { result, activeSerial, profile, displayName, target, choose, rename, retry };
}
