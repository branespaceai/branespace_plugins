import { encodeTimeline } from "./renderer";
import { workerSources, type RenderJob, type WorkerReply } from "./workerClient";

/**
 * The render worker: one job at a time, posted by the Studio through the host's `createWorker`. It owns no
 * state between jobs and never reaches outside its frame; the worker host's CSP forbids the network anyway.
 */
interface WorkerScope {
  postMessage(message: WorkerReply, transfer?: Transferable[]): void;
  addEventListener(type: "message", listener: (event: MessageEvent<unknown>) => void): void;
}
const scope = self as unknown as WorkerScope;
let busy = false;

function isRenderJob(value: unknown): value is RenderJob {
  return typeof value === "object" && value !== null && (value as { kind?: unknown }).kind === "render";
}
async function run(job: RenderJob): Promise<void> {
  try {
    const result = await encodeTimeline(job.document, workerSources(job.sources), {
      ...job.options, onProgress: (fraction, stage) => scope.postMessage({ kind: "progress", fraction, stage }),
    }, job.audio);
    scope.postMessage({ kind: "done", file: result.file, facts: result.facts });
  } catch (error) {
    scope.postMessage({ kind: "failed", message: error instanceof Error ? error.message : "The render failed." });
  }
}
scope.addEventListener("message", (event) => {
  const job = event.data;
  if (!isRenderJob(job)) return;
  if (busy) { scope.postMessage({ kind: "failed", message: "The render worker is busy." }); return; }
  busy = true;
  void run(job).finally(() => { busy = false; });
});
