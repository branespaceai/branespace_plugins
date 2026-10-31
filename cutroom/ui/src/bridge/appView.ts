import { recordTypes, viewTypeId } from "../app/config";
import type { BraneView } from "../types/braneView";
import { applyAppearance, applyDefaultAppearance, validateAppearance } from "./appearance";
import { BridgeError, type PresentationMethod, type PresentationOutcome, type StudioBridge } from "./client";
import { isObject, parseQueryResult, parseReadResult, type RecordPage, type RecordRead } from "./validation";

const presentationOutcomes: readonly string[] = ["completed", "cancelled", "conflict", "unavailable", "outcome_unknown"];
/** The fixed host refuses more than this many pending requests; the Studio stays under it instead of tripping the host. */
const MAX_PENDING = 16;
const CLOSED_CODES: readonly string[] = ["view_closed", "transport_unavailable"];

function errorCode(error: unknown): string | undefined {
  const code = (error as { code?: unknown } | null)?.code;
  return typeof code === "string" ? code : undefined;
}

/**
 * The Studio's record bridge over the ADR-153 v5 application host. `window.braneView` owns the handshake, the
 * envelope and the request identities; this validates every result the way the v1 client did, and treats an
 * invalid result as a broken host: the view closes rather than showing data it cannot vouch for.
 */
export function createBraneViewBridge(view: BraneView): StudioBridge {
  let ready = false;
  let closed = false;
  let requestNumber = 0;
  let pending = 0;
  const readyListeners = new Set<() => void>();
  const closedListeners = new Set<(message: string) => void>();

  function close(message: string) {
    if (closed) return;
    closed = true; ready = false;
    for (const listener of closedListeners) listener(message);
  }
  function invalid(message: string): never {
    close(message);
    view.dispose();
    throw new BridgeError(message);
  }
  async function request(method: string, parameters: Record<string, unknown>, recordTypeId?: string): Promise<unknown> {
    if (closed) throw new BridgeError("The Branespace connection is unavailable.");
    if (recordTypeId && !recordTypes.some((type) => type.id === recordTypeId)) throw new BridgeError("This record type is unavailable.");
    if (pending >= MAX_PENDING) throw new BridgeError("Too many requests are already in progress.");
    pending++; requestNumber++;
    try {
      return await view.request(method, recordTypeId ? { record_type_id: recordTypeId, ...parameters } : parameters);
    } catch (error) {
      const code = errorCode(error);
      if (code && CLOSED_CODES.includes(code)) {
        close(method.startsWith("domain_records.present_")
          ? "The connection closed. The operation may have completed; check its state in Branespace."
          : "The Branespace connection closed.");
      }
      throw new BridgeError(error instanceof Error && error.message ? error.message : "The request failed.", code);
    } finally { pending--; }
  }
  // A bundle installed under another view id would answer for records it was never written for; refuse before the first request.
  if (view.viewTypeId !== viewTypeId) queueMicrotask(() => { close("This bundle was installed for another view."); view.dispose(); });
  view.ready.then(() => {
    if (closed) return;
    ready = true;
    for (const listener of readyListeners) listener();
  }, () => close("The application view closed before it was ready."));
  void view.subscribeAppearance((value) => {
    try { applyAppearance(validateAppearance(value)); }
    catch { close("The host returned invalid appearance settings."); view.dispose(); }
  }).catch((error: unknown) => {
    if (errorCode(error) === "invalid_request") applyDefaultAppearance();
  });

  return {
    isReady: () => ready && !closed,
    onReady(listener) { readyListeners.add(listener); return () => readyListeners.delete(listener); },
    onClosed(listener) { closedListeners.add(listener); return () => closedListeners.delete(listener); },
    requestsUsed: () => requestNumber,
    async query(recordTypeId: string, cursor: string | null): Promise<RecordPage> {
      const result = await request("domain_records.query", { limit: 50, ...(cursor ? { cursor } : {}) }, recordTypeId);
      try { return parseQueryResult(result, recordTypeId); } catch { return invalid("The host returned invalid view data."); }
    },
    async read(recordTypeId: string, recordId: string): Promise<RecordRead> {
      const result = await request("domain_records.read", { record_id: recordId }, recordTypeId);
      try { return parseReadResult(result, recordTypeId, recordId); } catch { return invalid("The host returned invalid view data."); }
    },
    async present(method: PresentationMethod, recordTypeId: string, recordId?: string): Promise<{ outcome: PresentationOutcome }> {
      const result = await request(method, recordId ? { record_id: recordId } : {}, recordTypeId);
      // The host sends no result for a completed presentation, so the bootstrap resolves with nothing at all.
      if (result === undefined) return { outcome: "completed" };
      if (!isObject(result) || typeof result.outcome !== "string" || !presentationOutcomes.includes(result.outcome)) {
        return invalid("The host returned an invalid presentation response.");
      }
      return { outcome: result.outcome as PresentationOutcome };
    },
    dispose() {
      close("This view was closed.");
      readyListeners.clear(); closedListeners.clear();
      view.dispose();
    },
  };
}
