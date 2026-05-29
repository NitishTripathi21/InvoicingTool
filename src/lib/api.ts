import { invoke } from "@tauri-apps/api/core";
import { demoCommand } from "./demoApi";
import type { AnyRecord } from "../types";

declare global {
  interface Window {
    __TAURI_INTERNALS__?: unknown;
  }
}

interface ApiEnvelope<T> {
  ok: boolean;
  data?: T;
  error?: string;
}

export async function apiCommand<T>(command: string, payload: AnyRecord = {}): Promise<T> {
  if (typeof window !== "undefined" && window.__TAURI_INTERNALS__) {
    const envelope = await invoke<ApiEnvelope<T>>("python_api", { command, payload });
    if (!envelope.ok) {
      throw new Error(envelope.error || "Backend command failed");
    }
    return envelope.data as T;
  }
  return demoCommand<T>(command, payload);
}
