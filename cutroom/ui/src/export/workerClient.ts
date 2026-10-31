import type { IsoMedia } from "../media/iso";
import type { SourceLookup } from "../media/source";
import type { TimelineDocument } from "../timeline/model";
import type { MixedAudio, RenderFacts, RenderOptions, RenderResult } from "./renderer";

/**
 * What crosses into the render worker. An ISO source travels as its File and parsed sample tables (structured
 * clone handles both); a still travels as a cloned bitmap, so the monitor keeps its own. Decoded plain audio
 * never crosses: it is mixed on the main thread and arrives as planes.
 */
export type WorkerSource =
  | { id: string; kind: "iso"; iso: IsoMedia }
  | { id: string; kind: "image"; file: File; bitmap: ImageBitmap; width: number; height: number };
export type WorkerRenderOptions = Pick<RenderOptions, "width" | "height" | "fps" | "videoBitrate" | "audioBitrate">;
export interface RenderJob { kind: "render"; document: TimelineDocument; sources: WorkerSource[]; options: WorkerRenderOptions; audio: MixedAudio | null }
export type WorkerReply =
  | { kind: "progress"; fraction: number; stage: string }
  | { kind: "done"; file: File; facts: RenderFacts }
  | { kind: "failed"; message: string };

/** The sources a render needs, in their worker form. Titles and shapes have no source; decoded audio stays behind. */
export function serializeSources(document: TimelineDocument, sources: SourceLookup): WorkerSource[] {
  const out: WorkerSource[] = [];
  for (const media of document.media) {
    const source = sources.media(media.id);
    if (source?.kind === "iso") out.push({ id: media.id, kind: "iso", iso: source.iso });
    else if (source?.kind === "image") out.push({ id: media.id, kind: "image", file: source.file, bitmap: source.bitmap, width: source.width, height: source.height });
  }
  return out;
}
/** The worker's view of the serialized sources. */
export function workerSources(list: readonly WorkerSource[]): SourceLookup {
  const byId = new Map(list.map((source) => [source.id, source] as const));
  return {
    media(id) {
      const source = byId.get(id);
      if (!source) return null;
      return source.kind === "iso" ? { kind: "iso", file: source.iso.file, iso: source.iso }
        : { kind: "image", file: source.file, bitmap: source.bitmap, width: source.width, height: source.height };
    },
  };
}
export function isWorkerReply(value: unknown): value is WorkerReply {
  return typeof value === "object" && value !== null && typeof (value as { kind?: unknown }).kind === "string";
}

/**
 * Runs one render in a dedicated worker and resolves with the finished file. Cancelling through the signal
 * terminates the worker: there is no partial file to clean up, because the result only exists after `done`.
 */
export function renderInWorker(worker: Worker, job: Omit<RenderJob, "kind">, onProgress?: (fraction: number, stage: string) => void, signal?: AbortSignal): Promise<RenderResult> {
  return new Promise<RenderResult>((resolve, reject) => {
    let settled = false;
    const finish = (settle: () => void) => {
      if (settled) return;
      settled = true;
      worker.removeEventListener("message", onMessage);
      worker.removeEventListener("error", onError);
      signal?.removeEventListener("abort", onAbort);
      settle();
    };
    const fail = (message: string) => finish(() => reject(new Error(message)));
    const onMessage = (event: MessageEvent<unknown>) => {
      const reply = event.data;
      if (!isWorkerReply(reply)) return;
      if (reply.kind === "progress") onProgress?.(reply.fraction, reply.stage);
      else if (reply.kind === "done") finish(() => resolve({ file: reply.file, facts: reply.facts }));
      else if (reply.kind === "failed") fail(reply.message);
    };
    const onError = (event: ErrorEvent) => fail(event.message || "The render worker failed.");
    const onAbort = () => { worker.terminate(); fail("Render cancelled."); };
    if (signal?.aborted) { onAbort(); return; }
    worker.addEventListener("message", onMessage);
    worker.addEventListener("error", onError);
    signal?.addEventListener("abort", onAbort, { once: true });
    // Audio planes are transferred, not copied; a mono mix shares one buffer between both planes.
    const transfer = job.audio ? [...new Set<ArrayBufferLike>([job.audio.left.buffer, job.audio.right.buffer])] : [];
    try { worker.postMessage({ kind: "render", ...job } satisfies RenderJob, transfer as Transferable[]); }
    catch (error) { fail(error instanceof Error ? error.message : "The render could not start."); }
  });
}
