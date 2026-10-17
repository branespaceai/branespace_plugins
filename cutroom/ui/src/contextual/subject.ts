import { createSignal, type Accessor } from "solid-js";
import type { Document } from "../bridge/validation";
import type { ContextBridge, ProposalOutcome } from "./bridge";
import type { ContextRead } from "./context";

/** Status of the one bound record: reads, reviewed saves, and the locks a conflict or an uncertain outcome impose. */
export interface SubjectStore<T> {
  context: Accessor<ContextRead | null>;
  model: Accessor<T | null>;
  busy: Accessor<boolean>;
  connected: Accessor<boolean>;
  /** The record changed elsewhere; saving stays blocked until an explicit reload. */
  conflict: Accessor<boolean>;
  /** A save may or may not have applied; saving stays blocked for this mount. */
  uncertain: Accessor<boolean>;
  status: Accessor<{ text: string; error: boolean }>;
  requests: Accessor<number>;
  /** Number of completed loads, so views can reset drafts when the record is re-read. */
  loads: Accessor<number>;
  canSave(): boolean;
  load(explicit: boolean): Promise<void>;
  save(document: Document): Promise<ProposalOutcome | null>;
  dispose(): void;
}
export interface SubjectCopy { ready: string; reloaded: string }

const outcomeMessages: Record<Exclude<ProposalOutcome, "completed">, string> = {
  cancelled: "Save cancelled. Your draft is preserved.",
  conflict: "This record changed elsewhere. Your draft is preserved. Reload the latest revision before saving.",
  unavailable: "Saving is unavailable right now. Your draft is preserved.",
  outcome_unknown: "The save may have been applied. Do not repeat it. Reconcile the record in Branespace before further changes.",
};

export function createSubjectStore<T>(bridge: ContextBridge, parse: (document: Document) => T, copy: SubjectCopy): SubjectStore<T> {
  const [context, setContext] = createSignal<ContextRead | null>(null);
  const [model, setModel] = createSignal<T | null>(null);
  const [busy, setBusy] = createSignal(false);
  const [connected, setConnected] = createSignal(bridge.isReady());
  const [conflict, setConflict] = createSignal(false);
  const [uncertain, setUncertain] = createSignal(false);
  const [status, setStatus] = createSignal({ text: "Connecting to Branespace…", error: false });
  const [requests, setRequests] = createSignal(bridge.requestsUsed());
  const [loads, setLoads] = createSignal(0);
  let disposed = false;
  let saving = false;
  let generation = 0;
  const report = (text: string, error = false) => { setStatus({ text, error }); setRequests(bridge.requestsUsed()); };

  async function load(explicit: boolean): Promise<void> {
    if (disposed || !bridge.isReady() || saving) return;
    const current = ++generation;
    setBusy(true);
    report("Reading the record…");
    try {
      const read = await bridge.readContext();
      if (disposed || current !== generation) return;
      const parsed = parse(read.document);
      setContext(read);
      setModel(() => parsed);
      if (explicit) setConflict(false);
      setLoads((count) => count + 1);
      report(uncertain() ? outcomeMessages.outcome_unknown : explicit ? copy.reloaded : copy.ready, uncertain());
    } catch (error) {
      if (disposed || current !== generation) return;
      if (bridge.isReady()) report(error instanceof Error ? error.message : "The record could not be read.", true);
    } finally { if (!disposed && current === generation) setBusy(false); }
  }
  function canSave(): boolean { return connected() && !busy() && !conflict() && !uncertain() && context() !== null; }
  async function save(document: Document): Promise<ProposalOutcome | null> {
    const bound = context();
    if (!canSave() || !bound) return null;
    saving = true;
    setBusy(true);
    report("Review the proposed changes in Branespace…");
    try {
      const { outcome } = await bridge.proposeUpdate(bound.record.revision, document);
      if (disposed) return null;
      saving = false;
      if (outcome === "completed") { report("Saved in Branespace. Reading the new revision…"); await load(false); return outcome; }
      if (outcome === "conflict") setConflict(true);
      if (outcome === "outcome_unknown") setUncertain(true);
      report(outcomeMessages[outcome], outcome !== "cancelled");
      return outcome;
    } catch (error) {
      if (disposed) return null;
      // No reply means the effect is unknown: keep the draft and never retry on the view's own initiative.
      setUncertain(true);
      report(error instanceof Error && !/connection closed/i.test(error.message) ? `${error.message} The save may have been applied. Do not repeat it. Reconcile the record in Branespace before further changes.` : outcomeMessages.outcome_unknown, true);
      return null;
    } finally { saving = false; if (!disposed) setBusy(false); }
  }
  const removeReady = bridge.onReady(() => { if (disposed) return; setConnected(true); void load(false); });
  const removeClosed = bridge.onClosed((message) => {
    if (disposed) return;
    setConnected(false); setBusy(false);
    report(saving ? `${message} The save may have completed; check the record in Branespace.` : `${message} Your draft is preserved.`, true);
  });
  if (bridge.isReady()) void load(false);
  return { context, model, busy, connected, conflict, uncertain, status, requests, loads, canSave, load, save,
    dispose() { disposed = true; generation++; removeReady(); removeClosed(); } };
}
