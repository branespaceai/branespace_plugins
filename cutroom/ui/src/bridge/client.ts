import type { RecordPage, RecordRead } from "./validation";

export type PresentationMethod = "domain_records.present_create" | "domain_records.present_update" | "domain_records.present_delete";
export type PresentationOutcome = "completed" | "cancelled" | "conflict" | "unavailable" | "outcome_unknown";

export class BridgeError extends Error {
  constructor(message: string, readonly code?: string) { super(message); }
}
/**
 * What the Studio asks of its host: record pages and documents, the host's forms, and the connection's lifecycle.
 * The v5 application host implements it in appView.ts over `window.braneView`; tests supply fakes.
 */
export interface StudioBridge {
  isReady(): boolean;
  onReady(listener: () => void): () => void;
  onClosed(listener: (message: string) => void): () => void;
  /** Requests sent so far in this mount. */
  requestsUsed(): number;
  query(recordTypeId: string, cursor: string | null): Promise<RecordPage>;
  read(recordTypeId: string, recordId: string): Promise<RecordRead>;
  present(method: PresentationMethod, recordTypeId: string, recordId?: string): Promise<{ outcome: PresentationOutcome }>;
  dispose(): void;
}
