import { useEffect, useRef, useState } from "react";
import { connection, renameProfile, type Connection } from "./bridge";

export function useConnection() {
  const [target, setTarget] = useState<string>();
  const [result, setResult] = useState<Connection>({ status: "checking", devices: [] });
  const checkNow = useRef<(() => void) | null>(null);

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
      const current = await connection(target);
      if (closed) return;
      checking = false;
      setResult(current);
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
  }, [target]);

  function choose(serial?: string) {
    if (serial === target) return;
    // Keep the chooser usable while awaiting a new, serial-bound reading.
    setResult({ status: "checking", devices: result.devices, profiles: result.profiles });
    setTarget(serial);
  }

  async function rename(serial: string, name: string) {
    const saved = await renameProfile(serial, name);
    setResult(previous => ({
      ...previous,
      profiles: previous.profiles?.map(item => item.serial === saved.serial ? saved : item),
    }));
    retry();
  }

  function retry() {
    checkNow.current?.();
  }

  const activeSerial = target ?? result.phone?.serial;
  return { result, activeSerial, target, choose, rename, retry };
}
