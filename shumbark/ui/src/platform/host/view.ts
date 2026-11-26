/** Access to the host API that Core's fixed ADR-153 workspace app bootstrap installs before this bundle runs. */
import type { AppFileSnapshot, BraneView, FileActionOutcome } from "../../../vendor/branespace_app_api/plugin-app-api";

export type { AppFileSnapshot, BraneView, FileActionOutcome };
export const COMPUTE_WORKER_RESOURCE = "compute.worker";

/** The host API, or undefined when the bundle runs outside a workspace app host (for example in jsdom). */
export function hostView(): BraneView | undefined {
  const candidate = (globalThis as { braneView?: unknown }).braneView;
  return candidate !== null && typeof candidate === "object" ? (candidate as BraneView) : undefined;
}

/**
 * Opens this window's own Branespace conversation, or undefined when the host cannot. Branespace adds
 * `agent.openConversation()` for a person's menu choice; older hosts lack it, so the AI menu stays disabled there.
 * The vendored API snapshot predates the call, hence the local type.
 */
export function conversationOpener(view: BraneView | undefined): (() => void) | undefined {
  const agent = view?.agent as { readonly openConversation?: unknown } | undefined;
  const open = agent?.openConversation;
  return typeof open === "function" ? () => { open.call(agent); } : undefined;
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
