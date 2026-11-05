/**
 * A viewport's live Path Tracer: its picture refines in the viewport while the scene stands still, to Render
 * Setup's samples, time limit or noise threshold, with its noise filter. A change to a material, a light, the sky or
 * the render settings starts the sums over at once, keeping the hierarchy of triangles and the scene's data that
 * stayed the same; while changes keep coming, as when a spinner or the view is dragged, it traces a quarter of the
 * pixels, and the whole picture once they rest. When objects move or change shape, the viewport shows its ordinary
 * shading while the gesture lasts and until they stand still a moment; then the hierarchy is built again in the
 * worker and the trace starts over. Playback shows ordinary shading too, and a render under way pauses the trace.
 */
import type { Scene } from "../document/scene";
import type { Compute } from "../platform/compute/client";
import type { ViewState } from "../viewports/views";
import { RenderError } from "./render";
import { PathTracer, sameValues, type TraceProgress } from "./trace";
import { lightFollowsView, retraced, type TraceScene } from "./traceScene";

/** How long changes rest before the whole picture traces; until then a quarter of its pixels do. */
export const REST_MS = 200;
/** How long moved objects stand still before their hierarchy is built again. */
export const STILL_MS = 150;

export interface LiveRequest {
  readonly scene: Scene;
  readonly view: ViewState;
  /** The viewport's size in CSS pixels, which the whole picture traces at. */
  readonly width: number;
  readonly height: number;
  /** A drag, a creation or another gesture is under way: objects it moves wait for its end. */
  readonly gesturing: boolean;
  /** Playback runs: the viewport shows its ordinary shading. */
  readonly playing: boolean;
  /** A render is under way: the trace pauses, keeping its picture. */
  readonly rendering: boolean;
}

export interface LiveState {
  /** Whether the viewport shows the picture rather than its ordinary shading. */
  readonly showing: boolean;
  readonly progress?: TraceProgress;
  readonly paused?: "playback" | "render";
  /** Why the Path Tracer stopped; it tries again once the scene changes. */
  readonly failure?: string;
}

/** What the live trace needs of a Path Tracer. */
export type LiveTracer = Pick<PathTracer, "prepare" | "trace" | "dispose">;

interface Shown {
  readonly request: LiveRequest;
  readonly traced: TraceScene;
  /** Whether it traces the whole picture rather than a quarter of its pixels. */
  readonly whole: boolean;
  /** Whether its trace ended by itself, with its samples, time or noise threshold. */
  ended: boolean;
}

/** The viewport's text for its live trace. */
export function liveLabel(state: LiveState): string {
  const { progress } = state;
  if (state.failure) return "Path Traced: stopped";
  if (state.paused === "playback") return "Path Traced: paused for playback";
  if (!state.showing || !progress) return "Path Traced: updating…";
  if (state.paused === "render") return `Path Traced: ${progress.samples} samples, paused for the render`;
  if (progress.phase === "done") return `Path Traced: ${progress.refining === undefined ? "" : "up to "}${progress.samples} samples in ${progress.seconds.toFixed(1)} s`;
  return `Path Traced: ${progress.samples} of ${progress.target} samples${progress.refining === undefined ? "" : `, ${Math.ceil(progress.refining * 100)}% refining`}`;
}

export class LiveTrace {
  /** The picture, at the viewport's size in CSS pixels. */
  readonly canvas = document.createElement("canvas");
  #tracer: LiveTracer | undefined;
  #latest: LiveRequest | undefined;
  #shown: Shown | undefined;
  /** The scene last prepared, which tells whether objects have moved since. */
  #prepared: { readonly scene: Scene; readonly view: ViewState; readonly traced: TraceScene } | undefined;
  #run: { abandoned: boolean; done: Promise<void> } | undefined;
  #state: LiveState = { showing: false };
  /** When the last change came that started a trace, and when objects last moved. */
  #changedAt = -Infinity;
  #movedAt = -Infinity;
  /** A gesture moves objects: the rest of it waits without preparing the scene each time. */
  #held = false;
  #failedScene: Scene | undefined;
  #deciding = false;
  #again = false;
  #timer: ReturnType<typeof setTimeout> | undefined;
  #disposed = false;

  constructor(private readonly compute: Compute, private readonly onState: (state: LiveState) => void, private readonly makeTracer: () => LiveTracer = () => new PathTracer()) {}

  update(request: LiveRequest): void {
    this.#latest = request;
    this.#kick();
  }

  dispose(): void {
    this.#disposed = true;
    clearTimeout(this.#timer);
    void this.#stop().then(() => { this.#tracer?.dispose(); this.#tracer = undefined; });
  }

  /** Decides what to trace, one decision at a time, again while requests came during the last. */
  #kick(): void {
    if (this.#deciding) { this.#again = true; return; }
    this.#deciding = true;
    void (async () => {
      try {
        do { this.#again = false; await this.#decide(); } while (this.#again && !this.#disposed);
      } finally {
        this.#deciding = false;
      }
    })();
  }

  async #decide(): Promise<void> {
    const request = this.#latest;
    if (!request || this.#disposed) return;
    clearTimeout(this.#timer);
    // Objects a gesture moved stand still once it ends.
    const released = this.#held && !request.gesturing;
    if (!request.gesturing) this.#held = false;
    if (request.playing) {
      await this.#stop();
      this.#shown = undefined;
      return this.#set({ showing: false, paused: "playback" });
    }
    if (request.rendering) {
      await this.#stop();
      return this.#set({ ...this.#state, paused: this.#shown?.ended ? undefined : "render" });
    }
    if (this.#failedScene) {
      if (this.#failedScene === request.scene) return;
      this.#failedScene = undefined;
    }
    const now = Date.now(), shown = this.#shown, aspect = request.width / request.height;
    if (shown?.request.scene === request.scene && shown.request.view === request.view && shown.request.width === request.width && shown.request.height === request.height) {
      // Nothing changed: the whole picture traces once changes have rested, and a trace a render paused goes on.
      if (shown.whole && (this.#run || shown.ended)) return this.#state.paused ? this.#set({ ...this.#state, paused: undefined }) : undefined;
      const rest = this.#changedAt + REST_MS - now;
      if (!shown.whole && rest > 0) return this.#later(rest);
      return this.#start(request, shown.traced, true);
    }
    let traced: TraceScene;
    if (shown?.request.scene === request.scene && (shown.request.view === request.view || !lightFollowsView(request.scene))) {
      // Only the view or the size changed: the trace works the camera out again and keeps the rest.
      traced = shown.traced;
    } else {
      if (this.#held) return;
      const prepared = this.#prepared;
      try {
        traced = prepared?.scene === request.scene && prepared.view === request.view ? prepared.traced
          : await this.#tracerNow().prepare(request.scene, request.view, aspect, this.#settings(request, request.width, request.height));
      } catch (error) {
        return this.#fail(request.scene, error);
      }
      if (this.#disposed) return;
      if (prepared && prepared.scene !== request.scene && !sameValues(traced.positions, prepared.traced.positions)) this.#movedAt = now;
      this.#prepared = { scene: request.scene, view: request.view, traced };
      if (this.#latest !== request) return;
      if (!shown || !sameValues(traced.positions, shown.traced.positions)) {
        // Objects moved or changed shape: ordinary shading while the gesture lasts and until they stand still.
        const still = released ? 0 : this.#movedAt + STILL_MS - now;
        if (request.gesturing || still > 0) {
          this.#held = request.gesturing;
          await this.#stop();
          this.#set({ showing: false });
          if (!request.gesturing) this.#later(still);
          return;
        }
      }
    }
    const rapid = now - this.#changedAt < REST_MS;
    this.#changedAt = now;
    await this.#start(request, traced, !rapid);
    if (rapid) this.#later(REST_MS);
  }

  /** Starts tracing `traced` once the trace under way has ended: the whole picture, or a quarter of its pixels. */
  async #start(request: LiveRequest, traced: TraceScene, whole: boolean): Promise<void> {
    await this.#stop();
    if (this.#disposed || this.#latest !== request) return;
    const [width, height] = whole ? [request.width, request.height] : [Math.max(1, Math.round(request.width / 2)), Math.max(1, Math.round(request.height / 2))];
    const settings = this.#settings(request, width, height), aspect = request.width / request.height;
    if (this.canvas.width !== request.width || this.canvas.height !== request.height) resize(this.canvas, request.width, request.height);
    if (this.#state.paused) this.#set({ ...this.#state, paused: undefined });
    const shown: Shown = { request, traced, whole, ended: false };
    const run = { abandoned: false, done: Promise.resolve() };
    this.#shown = shown;
    this.#run = run;
    let tracing: Promise<unknown>;
    try {
      tracing = this.#tracerNow().trace({
        scene: request.scene, view: request.view, viewportAspect: aspect, settings, compute: this.compute,
        traced: retraced(traced, request.scene, request.view, aspect, settings), abandoned: () => run.abandoned,
        onProgress: (progress) => {
          if (run.abandoned || this.#run !== run || (progress.samples === 0 && !this.#state.showing)) return;
          this.#set({ showing: true, progress });
        },
      }, this.canvas, () => run.abandoned);
    } catch (error) {
      tracing = Promise.reject(error);
    }
    run.done = tracing.then(() => { if (!run.abandoned) shown.ended = true; }, (error: unknown) => { if (!run.abandoned) this.#fail(request.scene, error); })
      .finally(() => { if (this.#run === run) this.#run = undefined; });
  }

  /** Ends the trace under way at once and waits until it has. */
  async #stop(): Promise<void> {
    const run = this.#run;
    if (!run) return;
    run.abandoned = true;
    await run.done;
  }

  /** The viewport shows its ordinary shading until the scene changes; it does not wait, as a failed run calls it. */
  #fail(scene: Scene, error: unknown): void {
    this.#failedScene = scene;
    this.#shown = undefined;
    // A context the graphics card took away, or shaders that failed, cannot trace again; a new context may.
    const tracer = this.#tracer;
    this.#tracer = undefined;
    void this.#stop().then(() => tracer?.dispose());
    this.#set({ showing: false, failure: error instanceof RenderError ? error.message : "The Path Tracer stopped." });
  }

  #settings(request: LiveRequest, width: number, height: number) {
    return { ...request.scene.render, width, height, transparent: false };
  }

  #tracerNow(): LiveTracer {
    this.#tracer ??= this.makeTracer();
    return this.#tracer;
  }

  #later(milliseconds: number): void {
    clearTimeout(this.#timer);
    this.#timer = setTimeout(() => this.#kick(), milliseconds);
  }

  #set(state: LiveState): void {
    this.#state = state;
    this.onState(state);
  }
}

/** Sizes the picture's canvas, keeping what it shows stretched over it until the next picture. */
function resize(canvas: HTMLCanvasElement, width: number, height: number): void {
  const copy = document.createElement("canvas");
  [copy.width, copy.height] = [canvas.width, canvas.height];
  if (copy.width > 0 && copy.height > 0) copy.getContext("2d")?.drawImage(canvas, 0, 0);
  [canvas.width, canvas.height] = [width, height];
  if (copy.width > 0 && copy.height > 0) canvas.getContext("2d")?.drawImage(copy, 0, 0, width, height);
}
