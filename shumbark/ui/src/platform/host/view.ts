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

/** The largest file a card previews: Core's bound for a file it holds for a conversation (an attachment or an acquisition). */
export const MAX_PREVIEW_FILE_BYTES = 16 * 1024 * 1024;

/** The one saved file the host binds to a card's preview, read-only, with what the card says about it. */
export interface PreviewSubject {
  readonly name: string;
  readonly mediaType: string;
  readonly sizeBytes: number;
  readonly capturedAt?: string;
  readonly blob: Blob;
}

/** Why a card's file cannot be shown, phrased for the person. */
export class PreviewSubjectError extends Error {}

/** What the host bound to a card: a saved tool result (bridge 4) or one saved file (bridge 7). */
export type CardContext =
  | { readonly kind: "result"; readonly data: unknown }
  | { readonly kind: "file"; readonly subject: PreviewSubject };

/**
 * The card's context, from one `context.read`. A tool-result card's reply names its subject `tool_result` and carries
 * the saved snapshot as `data`. Any other reply must be the file a bridge-7 file card receives, which the vendored
 * API snapshot predates, so it is checked here: one bounded Blob and its name.
 */
export async function readCardContext(view: BraneView): Promise<CardContext> {
  const reply = await view.request<unknown>("context.read");
  if (reply !== null && typeof reply === "object" && !Array.isArray(reply)) {
    const { subject, data } = reply as Readonly<Record<string, unknown>>;
    if (subject !== null && typeof subject === "object" && (subject as Readonly<Record<string, unknown>>).kind === "tool_result") return { kind: "result", data };
  }
  return { kind: "file", subject: previewSubject(reply) };
}

export function previewSubject(value: unknown): PreviewSubject {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new PreviewSubjectError("The card did not receive a file.");
  const item = value as Record<string, unknown>;
  const { blob, name } = item;
  if (!(blob instanceof Blob)) throw new PreviewSubjectError("The card did not receive a file.");
  if (blob.size > MAX_PREVIEW_FILE_BYTES) throw new PreviewSubjectError("The file is larger than a card previews (16 MiB).");
  if (typeof name !== "string" || !name.trim() || name.length > 255 || /[\\/]/.test(name)) {
    throw new PreviewSubjectError("The card's file has no usable name.");
  }
  if (item.sizeBytes !== undefined && item.sizeBytes !== blob.size) throw new PreviewSubjectError("The card's file is not the size the card says.");
  const mediaType = typeof item.mediaType === "string" && item.mediaType.length <= 127 ? item.mediaType : "";
  const capturedAt = typeof item.capturedAt === "string" && item.capturedAt.length <= 64 ? item.capturedAt : undefined;
  return { name, mediaType, sizeBytes: blob.size, ...(capturedAt ? { capturedAt } : {}), blob };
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
