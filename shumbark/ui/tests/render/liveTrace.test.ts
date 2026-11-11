/** A Path Traced viewport: what restarts the trace, what waits, what is kept, and what the viewport says. */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { addNode, setParam, setTransform } from "../../src/document/edits";
import type { SceneNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { ComputeClient } from "../../src/platform/compute/client";
import { liveLabel, LiveTrace, REST_MS, STILL_MS, type LiveRequest, type LiveState, type LiveTracer } from "../../src/render/liveTrace";
import { RenderError, type RenderResult } from "../../src/render/render";
import type { TraceInput } from "../../src/render/trace";
import { lightFollowsView, retraced, traceScene, type TraceSettings } from "../../src/render/traceScene";
import { homeView, type PerspectiveState } from "../../src/viewports/views";

const node = (kind: string, params: Record<string, unknown>, position: [number, number, number], id: string) =>
  nodeFromJson({ id, kind, name: id, color: "#808080", params, transform: { position, rotation: [0, 0, 0], scale: [1, 1, 1] } }) as SceneNode;
const lit = (): Scene => [node("box", { length: 20, width: 20, height: 20 }, [0, 0, 0], "box"), node("omni_light", {}, [40, -40, 60], "omni")].reduce(addNode, newScene());
const moved = (scene: Scene, x: number) => setTransform(scene, "box", { position: [x, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1] });
const view = (scene: Scene) => homeView("perspective", scene.grid) as PerspectiveState;

/** A Path Tracer that draws nothing: it prepares the real traced scene, shows a first picture, then traces until abandoned. */
class FakeTracer implements LiveTracer {
  prepared: Scene[] = [];
  traces: TraceInput[] = [];
  disposed = false;
  constructor(private readonly failure?: Error) {}
  async prepare(scene: Scene, shown: Parameters<LiveTracer["prepare"]>[1], aspect: number, settings: TraceSettings) {
    this.prepared.push(scene);
    return traceScene(scene, shown, aspect, settings);
  }
  trace(input: TraceInput): Promise<RenderResult> {
    this.traces.push(input);
    if (this.failure) return Promise.reject(this.failure);
    return new Promise((resolve) => {
      setTimeout(() => input.onProgress({ phase: "tracing", samples: 1, target: 64, seconds: 0 }), 1);
      const tick = setInterval(() => {
        if (!input.abandoned?.()) return;
        clearInterval(tick);
        resolve({ canvas: document.createElement("canvas"), width: 1, height: 1, milliseconds: 0, supersample: 1, transparent: false });
      }, 2);
    });
  }
  dispose() { this.disposed = true; }
}

let states: LiveState[] = [], tracers: FakeTracer[] = [], live: LiveTrace | undefined;
const start = (failure?: Error) => {
  live = new LiveTrace(new ComputeClient(), (state) => states.push(state), () => { const made = new FakeTracer(failure); tracers.push(made); return made; });
  return live;
};
const request = (scene: Scene, changes: Partial<LiveRequest> = {}): LiveRequest =>
  ({ scene, view: view(scene), width: 320, height: 240, gesturing: false, playing: false, rendering: false, ...changes });
const settle = (milliseconds = 20) => vi.advanceTimersByTimeAsync(milliseconds);
const last = () => states[states.length - 1]!;
const sizes = (tracer: FakeTracer) => tracer.traces.map((input) => `${input.settings.width}x${input.settings.height}`);

beforeEach(() => {
  // jsdom has no canvas drawing; return null instead of logging "not implemented".
  HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;
  vi.useFakeTimers();
  states = [];
  tracers = [];
});
afterEach(async () => { live?.dispose(); live = undefined; await settle(); vi.useRealTimers(); });

describe("a Path Traced viewport", () => {
  it("traces the whole picture at once, and starts the sums over for a light without hiding the picture or building the hierarchy again", async () => {
    const scene = lit(), trace = start();
    trace.update(request(scene));
    await settle();
    const [tracer] = tracers;
    expect([sizes(tracer!), last().showing, last().progress?.samples]).toEqual([["320x240"], true, 1]);
    states = [];
    const brighter = setParam(scene, "omni", "multiplier", 2);
    trace.update(request(brighter, { view: tracer!.traces[0]!.view }));
    await settle();
    // Soon after the last change a quarter of the pixels trace, the same positions sent again, and the picture stays.
    expect([tracer!.prepared.length, sizes(tracer!)[1], states.every((state) => state.showing)]).toEqual([2, "160x120", true]);
    expect(tracer!.traces[1]!.traced!.positions).toEqual(tracer!.traces[0]!.traced!.positions);
    await settle(REST_MS);
    expect(sizes(tracer!)).toEqual(["320x240", "160x120", "320x240"]);
  });

  it("traces a quarter of the pixels while the view moves, keeping the scene as traced, and the whole picture once it rests", async () => {
    const scene = lit(), trace = start(), first = view(scene);
    trace.update(request(scene, { view: first }));
    await settle();
    trace.update(request(scene, { view: { ...first, yaw: first.yaw + 0.1 } }));
    await settle();
    trace.update(request(scene, { view: { ...first, yaw: first.yaw + 0.2 } }));
    await settle(REST_MS + 20);
    const [tracer] = tracers;
    expect([tracer!.prepared.length, sizes(tracer!)]).toEqual([1, ["320x240", "160x120", "160x120", "320x240"]]);
    // Only the camera is worked out again: the arrays are the very same, so nothing else goes to the graphics card again.
    const [a, , , d] = tracer!.traces.map((input) => input.traced!);
    expect([d!.positions === a!.positions, d!.surfaces === a!.surfaces, d!.cameraWorld.equals(a!.cameraWorld)]).toEqual([true, true, false]);
  });

  it("prepares the scene again for another view where the default lights follow the view", async () => {
    const bare = addNode(newScene(), node("box", {}, [0, 0, 0], "box")), trace = start(), first = view(bare);
    trace.update(request(bare, { view: first }));
    await settle();
    trace.update(request(bare, { view: { ...first, pitch: first.pitch + 0.2 } }));
    await settle();
    expect([lightFollowsView(bare), lightFollowsView(lit()), tracers[0]!.prepared.length]).toEqual([true, false, 2]);
  });

  it("shows ordinary shading while a gesture moves objects, preparing nothing more, and traces as soon as it ends", async () => {
    const scene = lit(), trace = start();
    trace.update(request(scene));
    await settle();
    const [tracer] = tracers;
    trace.update(request(moved(scene, 5), { gesturing: true }));
    await settle();
    expect([last().showing, tracer!.traces.length, tracer!.prepared.length]).toEqual([false, 1, 2]);
    const end = moved(scene, 10);
    trace.update(request(end, { gesturing: true }));
    await settle();
    expect([tracer!.prepared.length, tracer!.traces.length]).toEqual([2, 1]);
    trace.update(request(end));
    await settle(10);
    expect([tracer!.prepared.length, tracer!.traces.length, last().showing]).toEqual([3, 2, true]);
  });

  it("waits for moved objects to stand still without a gesture, as when the time slider is dragged", async () => {
    const scene = lit(), trace = start();
    trace.update(request(scene));
    await settle(REST_MS);
    trace.update(request(moved(scene, 5)));
    await settle(10);
    const [tracer] = tracers;
    expect([last().showing, tracer!.traces.length]).toEqual([false, 1]);
    await settle(STILL_MS);
    expect([tracer!.traces.length, last().showing]).toEqual([2, true]);
  });

  it("shows ordinary shading during playback and pauses for a render, going on after it", async () => {
    const scene = lit(), trace = start();
    trace.update(request(scene));
    await settle();
    trace.update(request(scene, { rendering: true }));
    await settle();
    expect([last().paused, last().showing, liveLabel(last())]).toEqual(["render", true, "Path Traced: 1 samples, paused for the render"]);
    trace.update(request(scene));
    await settle();
    expect([tracers[0]!.traces.length, last().paused]).toEqual([2, undefined]);
    trace.update(request(scene, { playing: true }));
    await settle();
    expect([last(), liveLabel(last())]).toEqual([{ showing: false, paused: "playback" }, "Path Traced: paused for playback"]);
  });

  it("says why the Path Tracer stopped, and tries again with a new context only once the scene changes", async () => {
    const scene = lit(), trace = start(new RenderError("This browser has no floating-point render targets."));
    trace.update(request(scene));
    await settle();
    expect([last(), tracers[0]!.disposed, liveLabel(last())]).toEqual([{ showing: false, failure: "This browser has no floating-point render targets." }, true, "Path Traced: stopped"]);
    trace.update(request(scene, { view: { ...view(scene), yaw: 1 } }));
    await settle();
    expect(tracers.length).toBe(1);
    trace.update(request(setParam(scene, "omni", "multiplier", 2)));
    await settle();
    expect([tracers.length, tracers[1]!.traces.length]).toEqual([2, 1]);
  });

  it("says how far the trace has come", () => {
    const progress = { phase: "tracing" as const, samples: 64, target: 1024, seconds: 0.4 };
    expect([
      liveLabel({ showing: false }), liveLabel({ showing: true, progress }), liveLabel({ showing: true, progress: { ...progress, refining: 0.351 } }),
      liveLabel({ showing: true, progress: { ...progress, phase: "done", samples: 1024, seconds: 2.25 } }),
      liveLabel({ showing: true, progress: { ...progress, phase: "done", refining: 0, seconds: 1.04 } }),
    ]).toEqual([
      "Path Traced: updating…", "Path Traced: 64 of 1024 samples", "Path Traced: 64 of 1024 samples, 36% refining",
      "Path Traced: 1024 samples in 2.3 s", "Path Traced: up to 64 samples in 1.0 s",
    ]);
  });
});

describe("the traced scene from another view", () => {
  it("works out only the camera again, as tracing the scene for that view and size does", () => {
    const scene = lit(), settings = { width: 320, height: 240, transparent: false, depthOfField: true, fStop: 2.8 };
    const first = view(scene), other: PerspectiveState = { ...first, yaw: first.yaw + 0.5, distance: first.distance / 2 };
    const traced = traceScene(scene, first, 4 / 3, settings), small = { ...settings, width: 160, height: 120 };
    const moved = retraced(traced, scene, other, 4 / 3, small), fresh = traceScene(scene, other, 4 / 3, small);
    expect([moved.cameraWorld.equals(fresh.cameraWorld), moved.projectionInverse.equals(fresh.projectionInverse), moved.pixel, moved.lens, moved.positions === traced.positions])
      .toEqual([true, true, fresh.pixel, fresh.lens, true]);
    expect(retraced(traced, scene, homeView("top", scene.grid), 4 / 3, settings).lens).toBeUndefined();
  });
});
