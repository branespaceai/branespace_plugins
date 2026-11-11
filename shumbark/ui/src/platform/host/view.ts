/** Access to the host API that Core's fixed ADR-153 v5 bootstrap installs before this bundle runs. */
import type { AppFileSnapshot, BraneView, FileActionOutcome } from "../../../vendor/branespace_app_api/plugin-app-api";

export type { AppFileSnapshot, BraneView, FileActionOutcome };
export const COMPUTE_WORKER_RESOURCE = "compute.worker";

/** The host API, or undefined when the bundle runs outside a v5 app host (for example in jsdom). */
export function hostView(): BraneView | undefined {
  const candidate = (globalThis as { braneView?: unknown }).braneView;
  return candidate !== null && typeof candidate === "object" ? (candidate as BraneView) : undefined;
}

/** Waits for the host handshake; a host that never becomes ready is treated as absent. */
export async function readyHost(view: BraneView | undefined, timeoutMs = 15000): Promise<BraneView | undefined> {
  if (!view) return undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<"timeout">((resolve) => { timer = setTimeout(() => resolve("timeout"), timeoutMs); });
  try {
    const result = await Promise.race([view.ready.then(() => "ready" as const), timeout]);
    return result === "ready" ? view : undefined;
  } catch {
    return undefined;
  } finally {
    clearTimeout(timer);
  }
}
