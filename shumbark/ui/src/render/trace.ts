/**
 * The Path Tracer at work: its own WebGL2 context keeps the running sum of samples in two floating-point targets,
 * adding a sample a pass in tiles so the Studio stays responsive (each batch of tiles waits for the graphics card
 * to finish the last, and batches grow or shrink with how long that takes). The picture it shows is the average
 * so far, refreshed a few times a second, until it has its samples, its time runs out or it is stopped.
 */
import { DataTexture, FloatType, GLSL3, NearestFilter, RawShaderMaterial, RGBAFormat, WebGLRenderer, WebGLRenderTarget, type IUniform } from "three";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import type { RenderSettings, Scene, ToneMapping } from "../document/scene";
import type { Compute } from "../platform/compute/client";
import type { ViewState } from "../viewports/views";
import { NODE_FLOATS } from "./bvh";
import { RenderError, type RenderResult } from "./render";
import { traceScene } from "./traceScene";
import { DISPLAY_SHADER, TRACE_SHADER, VERTEX_SHADER } from "./traceShader";

/** Texels a row of the data textures. */
const DATA_WIDTH = 2048;
/** Pixels a side of the tiles a pass draws, each a short job for the graphics card. */
const TILE = 256;
/** How often the picture refreshes while samples come in. */
const SHOW_EVERY_MS = 250;
/** The graphics card time a batch of tiles aims at, so the viewports keep their frames; and its most passes. */
const BATCH_MS = 12;
const MAX_PASSES = 16;
const TONE_MAPPERS: Readonly<Record<ToneMapping, number>> = { none: 0, neutral: 1, agx: 2, filmic: 3 };

export interface TraceProgress {
  /** Preparing the scene, tracing, or done. */
  readonly phase: "preparing" | "tracing" | "done";
  readonly samples: number;
  readonly target: number;
  readonly seconds: number;
}

export interface PathTrace {
  /** The picture so far at the output size; it changes in place as samples come in. */
  readonly canvas: HTMLCanvasElement;
  /** Ends at the end of the pass under way, keeping the samples it has. */
  stop(): void;
  /** The finished picture, once the samples or the time are used up or the trace is stopped. */
  readonly done: Promise<RenderResult>;
}

export interface TraceInput {
  readonly scene: Scene;
  readonly view: ViewState;
  readonly viewportAspect: number;
  readonly settings: Omit<RenderSettings, "extra">;
  /** Builds the hierarchy of triangles, in the compute worker where there is one. */
  readonly compute: Compute;
  onProgress(progress: TraceProgress): void;
}

/** Starts tracing at once, preparing the scene first; the picture is blank until the first samples are in. */
export function startTrace(input: TraceInput): PathTrace {
  const { width, height } = input.settings;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  let stopped = false;
  const done = trace(input, canvas, () => stopped);
  return { canvas, stop: () => { stopped = true; }, done };
}

async function trace(input: TraceInput, canvas: HTMLCanvasElement, stopped: () => boolean): Promise<RenderResult> {
  const { settings } = input;
  const { width, height } = settings;
  const started = performance.now();
  const seconds = () => (performance.now() - started) / 1000;
  const surface = document.createElement("canvas");
  let renderer: WebGLRenderer;
  try {
    renderer = new WebGLRenderer({ canvas: surface, alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: false, powerPreference: "high-performance" });
  } catch {
    throw new RenderError("This browser could not create a WebGL2 context for the Path Tracer.");
  }
  const disposables: { dispose(): void }[] = [];
  let failure: RenderError | undefined;
  surface.addEventListener("webglcontextlost", () => { failure = new RenderError("The graphics card stopped the Path Tracer; the scene may be too heavy for it."); });
  renderer.debug.onShaderError = (gl, _program, _vertex, fragment) => {
    const log = (gl.getShaderInfoLog(fragment) ?? "").trim().split("\n")[0] ?? "";
    failure = new RenderError(`The Path Tracer's shaders did not compile in this browser${log ? `: ${log.slice(0, 160)}` : "."}`);
  };
  try {
    const gl = renderer.getContext() as WebGL2RenderingContext;
    if (!renderer.extensions.has("EXT_color_buffer_float")) throw new RenderError("This browser cannot keep the Path Tracer's samples (it has no floating-point render targets).");
    const maxTexture = Number(gl.getParameter(gl.MAX_TEXTURE_SIZE));
    const limit = Math.min(maxTexture, Number(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE)));
    if (width > limit || height > limit) throw new RenderError(`This browser renders at most ${limit} pixels on a side.`);
    renderer.setPixelRatio(1);
    renderer.setSize(width, height, false);
    // three.js sets this uniform for every shader that has it; the display shader's tone mapping reads it.
    renderer.toneMappingExposure = 2 ** settings.exposure;

    const traced = traceScene(input.scene, input.view, input.viewportAspect, settings);
    const bvh = await input.compute.run("bvh.build", { positions: traced.positions.slice() });
    if (stopped()) return finished();
    const count = bvh.order.length;
    const triangles = new Float32Array(count * 12), normals = new Float32Array(count * 12);
    for (let at = 0; at < count; at += 1) {
      const from = bvh.order[at]! * 9, to = at * 12;
      const p = traced.positions, n = traced.normals;
      triangles.set([p[from]!, p[from + 1]!, p[from + 2]!, traced.surfaceOf[bvh.order[at]!]!,
        p[from + 3]! - p[from]!, p[from + 4]! - p[from + 1]!, p[from + 5]! - p[from + 2]!, 0,
        p[from + 6]! - p[from]!, p[from + 7]! - p[from + 1]!, p[from + 8]! - p[from + 2]!, 0], to);
      normals.set([n[from]!, n[from + 1]!, n[from + 2]!, 0, n[from + 3]!, n[from + 4]!, n[from + 5]!, 0, n[from + 6]!, n[from + 7]!, n[from + 8]!, 0], to);
    }
    const data = (values: Float32Array, texels: number) => {
      const rowWidth = Math.min(DATA_WIDTH, Math.max(1, texels)), rows = Math.max(1, Math.ceil(texels / rowWidth));
      if (rows > maxTexture) throw new RenderError("The scene has more triangles than the Path Tracer can hold in this browser.");
      const texture = new DataTexture(new Float32Array(rowWidth * rows * 4), rowWidth, rows, RGBAFormat, FloatType);
      (texture.image.data as Float32Array).set(values.subarray(0, rowWidth * rows * 4));
      texture.minFilter = texture.magFilter = NearestFilter;
      texture.generateMipmaps = false;
      texture.needsUpdate = true;
      disposables.push(texture);
      return texture;
    };
    const target = () => {
      const made = new WebGLRenderTarget(width, height, { type: FloatType, format: RGBAFormat, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false, generateMipmaps: false });
      disposables.push(made);
      renderer.setRenderTarget(made);
      renderer.setClearColor(0x000000, 0);
      renderer.clear(true, false, false);
      return made;
    };
    let read = target(), write = target();
    const uniform = <T>(value: T): IUniform<T> => ({ value });
    const sky = traced.sky;
    const tracing = new RawShaderMaterial({
      glslVersion: GLSL3, vertexShader: VERTEX_SHADER, fragmentShader: TRACE_SHADER, depthTest: false, depthWrite: false,
      uniforms: {
        uSize: uniform([width, height]), uPrevious: uniform(read.texture),
        uTriangles: uniform(data(triangles, count * 3)), uNormals: uniform(data(normals, count * 3)),
        uNodes: uniform(data(bvh.nodes, (bvh.nodes.length / NODE_FLOATS) * 2)), uSurfaces: uniform(data(traced.surfaces, traced.surfaces.length / 4)),
        uLights: uniform(data(traced.lights, Math.max(1, traced.lights.length / 4))), uLightCount: uniform(traced.lights.length / 16),
        uSample: uniform(0), uBounces: uniform(settings.bounces), uCameraWorld: uniform(traced.cameraWorld), uProjectionInverse: uniform(traced.projectionInverse),
        uEpsilon: uniform(traced.epsilon), uSky: uniform(sky ? 1 : 0), uZenith: uniform(sky?.zenith ?? [0, 0, 0]), uHorizon: uniform(sky?.horizon ?? [0, 0, 0]),
        uGround: uniform(sky?.ground ?? [0, 0, 0]), uSkyLight: uniform(sky?.light ?? 0), uBackground: uniform(traced.background), uAmbient: uniform(traced.ambient),
        uTransparent: uniform(settings.transparent),
      },
    });
    const display = new RawShaderMaterial({
      glslVersion: GLSL3, vertexShader: VERTEX_SHADER, fragmentShader: DISPLAY_SHADER, depthTest: false, depthWrite: false,
      uniforms: {
        uSize: uniform([width, height]), uSum: uniform(read.texture), uSamples: uniform(1), uToneMapping: uniform(TONE_MAPPERS[settings.toneMapping]),
        toneMappingExposure: uniform(2 ** settings.exposure),
      },
    });
    const traceQuad = new FullScreenQuad(tracing), displayQuad = new FullScreenQuad(display);
    disposables.push(tracing, display, traceQuad, displayQuad);
    const context = canvas.getContext("2d");
    if (!context) throw new RenderError("This browser could not hold the rendered image.");

    const tiles: [number, number, number, number][] = [];
    for (let y = 0; y < height; y += TILE) for (let x = 0; x < width; x += TILE) tiles.push([x, y, Math.min(TILE, width - x), Math.min(TILE, height - y)]);
    let samples = 0, shown = 0, next = 0, batch = 1, issuedAt = 0, shownAt = -Infinity;
    let fence: WebGLSync | null = null;
    const show = () => {
      if (samples === shown) return;
      display.uniforms.uSum!.value = read.texture;
      display.uniforms.uSamples!.value = samples;
      renderer.setRenderTarget(null);
      displayQuad.render(renderer);
      context.clearRect(0, 0, width, height);
      context.drawImage(surface, 0, 0);
      shown = samples;
      shownAt = performance.now();
      input.onProgress({ phase: "tracing", samples, target: settings.samples, seconds: seconds() });
    };
    const over = () => samples >= settings.samples || stopped() || (settings.timeLimit > 0 && seconds() >= settings.timeLimit);
    await new Promise<void>((resolve, reject) => {
      // Timers rather than animation frames, which a covered or hidden window gets once a second at most.
      const step = () => {
        try {
          if (failure) throw failure;
          if (fence) {
            if (gl.getSyncParameter(fence, gl.SYNC_STATUS) !== gl.SIGNALED) return void setTimeout(step, 2);
            gl.deleteSync(fence);
            fence = null;
            const took = performance.now() - issuedAt;
            batch = took < BATCH_MS / 2 ? Math.min(tiles.length * MAX_PASSES, batch * 2) : took > BATCH_MS * 2 ? Math.max(1, batch >> 1) : batch;
          }
          if (samples === 1 || performance.now() - shownAt >= SHOW_EVERY_MS) show();
          if (next === 0 && over()) return resolve();
          for (let k = 0; k < batch && !(next === 0 && k > 0 && over()); k += 1) {
            const [x, y, w, h] = tiles[next]!;
            tracing.uniforms.uPrevious!.value = read.texture;
            tracing.uniforms.uSample!.value = samples;
            write.scissor.set(x, y, w, h);
            write.scissorTest = true;
            renderer.setRenderTarget(write);
            traceQuad.render(renderer);
            next += 1;
            if (next === tiles.length) {
              [read, write] = [write, read];
              samples += 1;
              next = 0;
            }
          }
          fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
          gl.flush();
          issuedAt = performance.now();
          setTimeout(step, 4);
        } catch (error) {
          reject(error instanceof Error ? error : new RenderError("The Path Tracer stopped."));
        }
      };
      step();
    });
    if (fence) gl.deleteSync(fence);
    show();
    return finished(samples);
  } finally {
    for (const item of disposables.reverse()) item.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
  }

  function finished(samples = 0): RenderResult {
    input.onProgress({ phase: "done", samples, target: settings.samples, seconds: seconds() });
    return { canvas, width, height, milliseconds: performance.now() - started, supersample: 1, transparent: settings.transparent, samples };
  }
}
