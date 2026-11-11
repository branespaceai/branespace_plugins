/**
 * The Path Tracer at work: its own WebGL2 context keeps the running sums of samples in floating-point targets
 * (the light, and each pixel's first surface colour, normal and depth for the noise filter), adding a sample a pass
 * in tiles so the Studio stays responsive: each batch of tiles waits for the graphics card to finish the last, and
 * batches grow or shrink with how long that takes. The maps decode first and join one texture array. The picture
 * it shows is the average so far, filtered when the noise filter is on, refreshed a few times a second, until it
 * has its samples, its time runs out, it is stopped or, with a noise threshold, every pixel has stopped refining.
 * A sequence traces every frame in one context, and a viewport's live trace each of its pictures (see `PathTracer`).
 */
import {
  ClampToEdgeWrapping, DataArrayTexture, DataTexture, DataUtils, FloatType, GLSL3, HalfFloatType, LinearFilter, NearestFilter, RawShaderMaterial, RedFormat,
  RepeatWrapping, RGBAFormat, UnsignedByteType, WebGLRenderer, WebGLRenderTarget, type Texture,
} from "three";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import { exposureScale, type RenderSettings, type Scene, type ToneMapping } from "../document/scene";
import type { Compute } from "../platform/compute/client";
import { MapTextures } from "../textures/cache";
import { pictureScale } from "../textures/environment";
import { MAP_SLOTS } from "../textures/maps";
import type { ViewState } from "../viewports/views";
import { NODE_FLOATS, type Bvh } from "./bvh";
import { SCATTER_SIZE, scatterTable } from "./energy";
import { RENDER_MAP_SIZE, RenderError, type RenderResult } from "./render";
import { LIGHT_TEXELS, traceScene, type TraceScene, type TraceSettings } from "./traceScene";
import { Glare, GLARE_SHARE } from "./glare";
import { CONVERGE_SHADER, DATA_WIDTH, DISPLAY_SHADER, FILTER_SHADER, PREPARE_SHADER, REDUCE_BLOCK, REDUCE_SHADER, TRACE_SHADER, VERTEX_SHADER } from "./traceShader";

/** Pixels a side of the tiles a pass draws, each a short job for the graphics card. */
const TILE = 256;
/** How often the picture refreshes while samples come in, after it has shown each of its first 1, 2, 4, 8 and 16 as it passed them. */
const SHOW_EVERY_MS = 250;
const EARLY_SHOWS = 16;
const early = (samples: number, shown: number) => samples <= EARLY_SHOWS && Math.clz32(samples) < Math.clz32(shown);
/** The graphics card time a batch of tiles aims at, so the viewports keep their frames; and its most passes. */
const BATCH_MS = 6;
const MAX_PASSES = 16;
/**
 * Batches the graphics card has queued at once: while it works on one, the next waits, so it never stands idle
 * while the trace waits for a timer to see that a batch is done. The viewports wait for about this many batches.
 */
const IN_FLIGHT = 2;
/**
 * A timer this many milliseconds late means the page's timers are slowed, as a hidden or covered page's are (to
 * ten a second or fewer). The trace then waits for the graphics card itself after each batch and goes on by
 * message, which is not slowed, until a timer keeps time again.
 */
const LATE_MS = 40;
const CHECK_EVERY_MS = 500;
/** While timers are slowed nobody is watching the viewports, so batches grow this many times larger, for fewer waits. */
const SLOWED_GROWTH = 4;
/** Maps one render holds, each a layer of RENDER_MAP_SIZE pixels a side. */
const MAX_MAPS = 64;
/** The noise filter's passes, their taps 1, 2, 4, 8 and 16 pixels apart. */
const FILTER_PASSES = 5;
const TONE_MAPPERS: Readonly<Record<ToneMapping, number>> = { none: 0, neutral: 1, agx: 2, filmic: 3 };
/** With a noise threshold, which pixels stop is looked at every this many passes, once each pixel has its least samples. */
const CHECK_EVERY = 8;
/** The fewest samples a pixel takes before the noise threshold may stop it: four times the square root of the samples, at least 16. */
export const leastSamples = (samples: number): number => Math.min(samples, Math.max(16, Math.ceil(4 * Math.sqrt(samples))));

export interface TraceProgress {
  /** Preparing the scene, tracing, or done. */
  readonly phase: "preparing" | "tracing" | "done";
  readonly samples: number;
  readonly target: number;
  readonly seconds: number;
  /** With a noise threshold, the share of the pixels still refining, as last counted. */
  readonly refining?: number;
}

export interface PathTrace {
  /** The picture so far at the output size; it changes in place as samples come in. */
  readonly canvas: HTMLCanvasElement;
  /** Ends at the end of the batch under way, keeping the samples it has (the first pass, if under way, is finished). */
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
  /** The frame's place in a sequence, so that each frame's samples fall differently. */
  readonly frame?: number;
  /** The scene as the Path Tracer reads it, when the caller has it already (from `PathTracer.prepare`). */
  readonly traced?: TraceScene;
  /** Ends the trace at once, without finishing the pass under way or showing it, for another trace to take its place. */
  abandoned?(): boolean;
  onProgress(progress: TraceProgress): void;
}

/** Starts tracing at once, preparing the scene first; the picture is blank until the first samples are in. */
export function startTrace(input: TraceInput): PathTrace {
  const { width, height } = input.settings;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  let stopped = false;
  const done = (async () => {
    const tracer = new PathTracer();
    try {
      return await tracer.trace(input, canvas, () => stopped);
    } finally {
      tracer.dispose();
    }
  })();
  return { canvas, stop: () => { stopped = true; }, done };
}

/**
 * One WebGL2 context for the Path Tracer with its decoded maps, kept for every frame of a sequence and every picture
 * of a viewport's live trace; a single trace makes and drops one. Between traces it keeps its passes, so their
 * shaders compile once, the hierarchy of triangles while the positions hold the same values, the scene's data while
 * it comes from the same arrays, and its sums while the size stays the same.
 */
export class PathTracer {
  readonly #surface = document.createElement("canvas");
  readonly #renderer: WebGLRenderer;
  readonly #textures = new MapTextures({ size: RENDER_MAP_SIZE });
  readonly #kept = new Map<string, { readonly key: readonly unknown[]; readonly value: unknown }>();
  #hierarchy: { positions: Float32Array; readonly bvh: Promise<Bvh> } | undefined;
  #failure: RenderError | undefined;

  /** Throws a RenderError when the browser cannot create a WebGL2 context. */
  constructor() {
    try {
      this.#renderer = new WebGLRenderer({ canvas: this.#surface, alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: false, powerPreference: "high-performance" });
    } catch {
      throw new RenderError("This browser could not create a WebGL2 context for the Path Tracer.");
    }
    this.#surface.addEventListener("webglcontextlost", () => { this.#failure = new RenderError("The graphics card stopped the Path Tracer; the scene may be too heavy for it."); });
    this.#renderer.debug.onShaderError = (gl, _program, _vertex, fragment) => {
      const log = (gl.getShaderInfoLog(fragment) ?? "").trim().split("\n")[0] ?? "";
      this.#failure = new RenderError(`The Path Tracer's shaders did not compile in this browser${log ? `: ${log.slice(0, 160)}` : "."}`);
    };
  }

  /** The scene as the Path Tracer reads it, framed as `view` shows it, once the maps its materials wear have decoded. */
  async prepare(scene: Scene, view: ViewState, viewportAspect: number, settings: TraceSettings): Promise<TraceScene> {
    for (const material of scene.materials) for (const slot of MAP_SLOTS) this.#textures.channel(material, slot);
    await this.#textures.ready();
    return traceScene(scene, view, viewportAspect, settings, this.#textures);
  }

  /** Traces a picture into `canvas`, scaled to its size, until it has its samples, its time runs out or `stopped` says so. */
  trace(input: TraceInput, canvas: HTMLCanvasElement, stopped: () => boolean): Promise<RenderResult> {
    return trace(input, canvas, stopped, {
      surface: this.#surface, renderer: this.#renderer, failure: () => this.#failure,
      prepare: (scene, view, viewportAspect, settings) => this.prepare(scene, view, viewportAspect, settings),
      keep: (name, key, make) => this.#keep(name, key, make),
      hierarchy: (positions, compute) => this.#bvh(positions, compute),
    });
  }

  dispose(): void {
    for (const { value } of this.#kept.values()) disposeOf(value);
    this.#kept.clear();
    this.#textures.dispose();
    this.#renderer.dispose();
    this.#renderer.forceContextLoss();
  }

  /** What `make` made last time when each part of `key` is the same, else what it makes now, the old one disposed. */
  #keep<T>(name: string, key: readonly unknown[], make: () => T): T {
    const kept = this.#kept.get(name);
    if (kept && kept.key.length === key.length && kept.key.every((part, index) => part === key[index])) return kept.value as T;
    this.#kept.delete(name);
    disposeOf(kept?.value);
    const value = make();
    this.#kept.set(name, { key, value });
    return value;
  }

  /** The hierarchy of triangles, built in the worker unless the positions hold the same values as last time. */
  #bvh(positions: Float32Array, compute: Compute): Promise<Bvh> {
    const last = this.#hierarchy;
    if (last && (last.positions === positions || sameValues(last.positions, positions))) {
      last.positions = positions;
      return last.bvh;
    }
    const hierarchy = { positions, bvh: compute.run("bvh.build", { positions: positions.slice() }) };
    this.#hierarchy = hierarchy;
    // A build that fails is not kept, so the next trace builds again.
    hierarchy.bvh.catch(() => { if (this.#hierarchy === hierarchy) this.#hierarchy = undefined; });
    return hierarchy.bvh;
  }
}

/** Whether two arrays hold the same values in the same places. */
export function sameValues(a: ArrayLike<number>, b: ArrayLike<number>): boolean {
  if (a.length !== b.length) return false;
  for (let index = 0; index < a.length; index += 1) if (a[index] !== b[index]) return false;
  return true;
}

const disposeOf = (value: unknown): void => { (value as { dispose?: () => void } | null | undefined)?.dispose?.(); };

interface TraceContext {
  readonly surface: HTMLCanvasElement;
  readonly renderer: WebGLRenderer;
  failure(): RenderError | undefined;
  prepare(scene: Scene, view: ViewState, viewportAspect: number, settings: TraceSettings): Promise<TraceScene>;
  /** A resource kept between traces (see `PathTracer`). */
  keep<T>(name: string, key: readonly unknown[], make: () => T): T;
  hierarchy(positions: Float32Array, compute: Compute): Promise<Bvh>;
}

/** A full-screen pass with a uniform for each of `keys`, whose values each trace sets. */
function shaderPass(fragmentShader: string, keys: readonly string[]): { material: RawShaderMaterial; quad: FullScreenQuad; dispose(): void } {
  const material = new RawShaderMaterial({
    glslVersion: GLSL3, vertexShader: VERTEX_SHADER, fragmentShader, depthTest: false, depthWrite: false,
    uniforms: Object.fromEntries(keys.map((key) => [key, { value: null }])),
  });
  const quad = new FullScreenQuad(material);
  return { material, quad, dispose: () => { material.dispose(); quad.dispose(); } };
}

async function trace(input: TraceInput, canvas: HTMLCanvasElement, stopped: () => boolean, tracer: TraceContext): Promise<RenderResult> {
  const { settings } = input;
  const { width, height } = settings;
  const { surface, renderer, keep } = tracer;
  const started = performance.now();
  const seconds = () => (performance.now() - started) / 1000;
  const abandoned = () => input.abandoned?.() === true;
  // Each frame of a sequence numbers its samples from its own start, a place no other frame reaches.
  const firstSample = ((input.frame ?? 0) % 32768) * 65536;
  const gl = renderer.getContext() as WebGL2RenderingContext;
  if (!renderer.extensions.has("EXT_color_buffer_float")) throw new RenderError("This browser cannot keep the Path Tracer's samples (it has no floating-point render targets).");
  const maxTexture = Number(gl.getParameter(gl.MAX_TEXTURE_SIZE));
  const limit = Math.min(maxTexture, Number(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE)));
  if (width > limit || height > limit) throw new RenderError(`This browser renders at most ${limit} pixels on a side.`);
  renderer.setPixelRatio(1);
  renderer.setSize(width, height, false);
  // three.js sets this uniform for every shader that has it. The trace applies the exposure to each sample, so
  // its sums stay in the range the noise filter's half floats hold, and the display's tone mapping takes them as they are.
  renderer.toneMappingExposure = 1;

  const traced = input.traced ?? await tracer.prepare(input.scene, input.view, input.viewportAspect, settings);
  if (traced.maps.length > MAX_MAPS) throw new RenderError(`The Path Tracer holds at most ${MAX_MAPS} maps in one render.`);
  const bvh = await tracer.hierarchy(traced.positions, input.compute);
  if (stopped() || abandoned()) return finished();
  // The scene's data, a texture each, kept while it comes from the same arrays (`key`).
  const data = (name: string, values: Float32Array, texels: number, key: readonly unknown[] = [values]) => keep(name, key, () => {
    // Rows of one width, which the shader finds a texel's place in with a mask and a shift.
    const rows = Math.max(1, Math.ceil(texels / DATA_WIDTH));
    if (rows > maxTexture) throw new RenderError("The scene has more triangles than the Path Tracer can hold in this browser.");
    const texture = new DataTexture(new Float32Array(DATA_WIDTH * rows * 4), DATA_WIDTH, rows, RGBAFormat, FloatType);
    (texture.image.data as Float32Array).set(values.subarray(0, DATA_WIDTH * rows * 4));
    texture.minFilter = texture.magFilter = NearestFilter;
    texture.generateMipmaps = false;
    texture.needsUpdate = true;
    return texture;
  });
  const laid = keep("layout", [traced.positions, traced.normals, traced.uvs, traced.surfaceOf, traced.glow, bvh], () => layout(traced, bvh.order));
  // The targets are kept while the size stays the same, and start each trace empty.
  const target = (name: string, count: number, type: typeof FloatType | typeof HalfFloatType, format: typeof RGBAFormat | typeof RedFormat = RGBAFormat) => {
    const made = keep(name, [width, height], () => new WebGLRenderTarget(width, height, { count, type, format, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false, generateMipmaps: false }));
    // The last trace's tiles left their scissor on it.
    made.scissorTest = false;
    renderer.setRenderTarget(made);
    renderer.setClearColor(0x000000, 0);
    renderer.clear(true, false, false);
    return made;
  };
  let read = target("sums", 3, FloatType), write = target("sums 2", 3, FloatType);
  // With a noise threshold, the samples each pixel had when it stopped (0 while it refines), in two maps, each written from the other.
  const least = leastSamples(settings.samples), adaptive = settings.noiseThreshold > 0 && least < settings.samples;
  let masks = adaptive ? [target("stopped", 1, FloatType, RedFormat), target("stopped 2", 1, FloatType, RedFormat)] : [];
  const none = keep("none", [], () => {
    const texture = new DataTexture(new Float32Array(1), 1, 1, RedFormat, FloatType);
    texture.needsUpdate = true;
    return texture;
  });
  const stoppedMap = () => masks[0]?.texture ?? none;
  const [countWidth, countHeight] = [Math.ceil(width / REDUCE_BLOCK), Math.ceil(height / REDUCE_BLOCK)];
  const counts = adaptive
    ? keep("counts", [countWidth, countHeight], () => new WebGLRenderTarget(countWidth, countHeight, { type: FloatType, format: RGBAFormat, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false }))
    : undefined;
  const filters = settings.denoise ? [target("filter", 1, HalfFloatType), target("filter 2", 1, HalfFloatType)] : [];
  // With glare the picture is drawn in linear light first, for its light to spread.
  const glare = settings.glare > 0 ? keep("glare", [width, height], () => new Glare(width, height)) : undefined, linear = glare ? target("linear", 1, HalfFloatType) : undefined;
  const { sky, lens, environment } = traced;
  // Four values of a table to a texel, and the picture in half floats, blended between pixels and round its seam.
  const table = (name: string, values: Float32Array, key: readonly unknown[]) => { const padded = new Float32Array(Math.ceil(values.length / 4) * 4); padded.set(values); return data(name, padded, padded.length / 4, key); };
  const scale = environment ? pictureScale(environment.picture, 1) : 1;
  const picture = environment ? keep("picture", [environment.picture], () => {
    const { width: across, height: down, data: light } = environment.picture, halves = new Uint16Array(across * down * 4).fill(DataUtils.toHalfFloat(1));
    for (let index = 0; index < light.length; index += 1) halves[Math.floor(index / 3) * 4 + (index % 3)] = DataUtils.toHalfFloat(light[index]! / scale);
    const texture = new DataTexture(halves, across, down, RGBAFormat, HalfFloatType);
    texture.minFilter = texture.magFilter = LinearFilter;
    texture.wrapS = RepeatWrapping;
    texture.wrapT = ClampToEdgeWrapping;
    texture.needsUpdate = true;
    return texture;
  }) : null;
  // What rough reflection keeps after one bounce, in half floats blended between cells.
  const scatter = keep("scatter", [], () => {
    const texture = new DataTexture(Uint16Array.from(scatterTable(), (value) => DataUtils.toHalfFloat(value)), SCATTER_SIZE, SCATTER_SIZE, RedFormat, HalfFloatType);
    texture.minFilter = texture.magFilter = LinearFilter;
    texture.needsUpdate = true;
    return texture;
  });
  const count = bvh.order.length;
  const traceValues: Record<string, unknown> = {
    uSize: [width, height], uStopped: stoppedMap(), uPrevious: read.textures[0], uPreviousAlbedo: read.textures[1], uPreviousGuide: read.textures[2],
    uTriangles: data("triangles", laid.triangles, count * 3), uNormals: data("normals", laid.normals, count * 3), uUvs: data("uvs", laid.uvs, laid.uvs.length / 4),
    uMaps: keep("maps", traced.maps.flatMap((map) => [map, map.version]), () => mapArray(traced.maps)), uMapped: traced.maps.length > 0,
    uNodes: data("nodes", bvh.nodes, (bvh.nodes.length / NODE_FLOATS) * 2), uSurfaces: data("surfaces", traced.surfaces, traced.surfaces.length / 4),
    uLights: data("lights", lightTable(traced), Math.max(1, traced.lights.length / 4 + traced.profiles.length), [traced.lights, traced.profiles]),
    uLightCount: traced.lights.length / (LIGHT_TEXELS * 4), uProfileStart: traced.lights.length / 4, uPickGlow: traced.picks.glow, uPickEnv: traced.picks.env,
    uEmitters: data("emitters", laid.emitters, Math.max(1, laid.emitters.length / 4)), uEmitterCount: laid.emitters.length / 4,
    uSample: 0, uBounces: settings.bounces, uCameraWorld: traced.cameraWorld, uProjectionInverse: traced.projectionInverse,
    uPerspective: input.view.kind === "perspective", uLensRadius: lens?.radius ?? 0, uFocus: lens?.focus ?? 1,
    uPixelSize: traced.pixel.size, uPixelSpread: traced.pixel.spread,
    uEpsilon: traced.epsilon, uSky: sky ? 1 : 0, uZenith: sky?.zenith ?? [0, 0, 0], uHorizon: sky?.horizon ?? [0, 0, 0],
    uGround: sky?.ground ?? [0, 0, 0], uSkyLight: sky?.light ?? 0, uBackground: traced.background, uAmbient: traced.ambient,
    uTransparent: settings.transparent, uFog: traced.fog ? (traced.fog.exponential ? 2 : 1) : 0,
    uFogColor: traced.fog?.color ?? [0, 0, 0], uFogNear: traced.fog?.near ?? 0, uFogFar: traced.fog?.far ?? 1,
    uExposure: exposureScale(settings), uEnv: picture !== null, uEnvironment: picture,
    uEnvTables: environment ? table("environment tables", envTables(environment.tables), [environment.tables]) : null,
    uEnvColumnsAt: environment ? Math.ceil(environment.tables.rows.length / 4) * 4 : 0,
    uEnvGrid: [environment?.tables.width ?? 1, environment?.tables.height ?? 1], uEnvTurn: environment?.turn ?? 0, uEnvStrength: (environment?.strength ?? 0) * scale,
    uScatter: scatter,
  };
  // The passes keep their materials and uniform objects; each trace sets the values.
  const set = (material: RawShaderMaterial, values: Record<string, unknown>) => { for (const [key, value] of Object.entries(values)) material.uniforms[key]!.value = value; };
  const { material: tracing, quad: traceQuad } = keep("trace", [], () => shaderPass(TRACE_SHADER, Object.keys(traceValues)));
  set(tracing, traceValues);
  const pass = (name: string, fragmentShader: string, uniforms: Record<string, unknown>) => {
    const values = { uSize: [width, height], ...uniforms };
    const made = keep(name, [], () => shaderPass(fragmentShader, Object.keys(values)));
    set(made.material, values);
    return made;
  };
  const prepare = pass("prepare", PREPARE_SHADER, { uSum: null, uAlbedoSum: null, uSamples: 1, uStopped: none });
  const filter = pass("filter", FILTER_SHADER, { uInput: null, uGuideSum: null, uSamples: 1, uStep: 1, uStopped: none });
  const converge = pass("converge", CONVERGE_SHADER, { uSum: null, uAlbedoSum: null, uStopped: none, uSamples: 1, uThreshold: settings.noiseThreshold });
  const reduce = pass("reduce", REDUCE_SHADER, { uSize: [countWidth, countHeight], uFrom: [width, height], uStopped: none });
  const display = pass("display", DISPLAY_SHADER, {
    uSum: null, uAlbedoSum: null, uFiltered: null, uSamples: 1, uDenoised: false, uStopped: none,
    uGlared: null, uGlare: 0, uLinear: false,
    uToneMapping: TONE_MAPPERS[settings.toneMapping], toneMappingExposure: 1,
  });
  const context = canvas.getContext("2d");
  if (!context) throw new RenderError("This browser could not hold the rendered image.");

  const tiles: [number, number, number, number][] = [];
  for (let y = 0; y < height; y += TILE) for (let x = 0; x < width; x += TILE) tiles.push([x, y, Math.min(TILE, width - x), Math.min(TILE, height - y)]);
  let samples = 0, shown = 0, next = 0, batch = 1, doneAt = 0, shownAt = -Infinity;
  // The batches issued, oldest first, each with when it was issued.
  const pending: { sync: WebGLSync; at: number }[] = [];
  const channel = new MessageChannel(), probe = new Float32Array(4);
  let slowed = false, checking = false, checkedAt = 0, last = write;
  const draw = (quad: FullScreenQuad, into: WebGLRenderTarget | null) => {
    renderer.setRenderTarget(into);
    quad.render(renderer);
  };
  const show = () => {
    if (samples === shown) return;
    const [sum, albedo, guide] = read.textures;
    let filtered: Texture | null = sum!;
    if (filters.length === 2) {
      set(prepare.material, { uSum: sum, uAlbedoSum: albedo, uSamples: samples, uStopped: stoppedMap() });
      draw(prepare.quad, filters[0]!);
      for (let step = 0; step < FILTER_PASSES; step += 1) {
        set(filter.material, { uInput: filters[step % 2]!.texture, uGuideSum: guide, uSamples: samples, uStep: 2 ** step, uStopped: stoppedMap() });
        draw(filter.quad, filters[(step + 1) % 2]!);
      }
      filtered = filters[FILTER_PASSES % 2]!.texture;
    }
    set(display.material, { uSum: sum, uAlbedoSum: albedo, uFiltered: filtered, uSamples: samples, uDenoised: filters.length === 2, uStopped: stoppedMap(), uLinear: false });
    if (glare && linear) {
      set(display.material, { uLinear: true });
      draw(display.quad, linear);
      set(display.material, { uLinear: false, uGlared: glare.spread(renderer, linear.texture), uGlare: (settings.glare / 100) * GLARE_SHARE });
    }
    draw(display.quad, null);
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.drawImage(surface, 0, 0, canvas.width, canvas.height);
    shown = samples;
    shownAt = performance.now();
    input.onProgress({ phase: "tracing", samples, target: settings.samples, seconds: seconds(), ...(adaptive ? { refining } : {}) });
  };
  let refining = 1, counting = false;
  const readback = new Float32Array(countWidth * countHeight * 4);
  // Every few passes the pixels whose noise is below the threshold stop, and those still refining are counted, the count read back without waiting.
  const check = () => {
    const [from, to] = masks as [WebGLRenderTarget, WebGLRenderTarget];
    set(converge.material, { uSum: read.textures[0], uAlbedoSum: read.textures[1], uStopped: from.texture, uSamples: samples });
    draw(converge.quad, to);
    masks = [to, from];
    if (counting || !counts) return;
    counting = true;
    set(reduce.material, { uStopped: to.texture });
    draw(reduce.quad, counts);
    void renderer.readRenderTargetPixelsAsync(counts, 0, 0, countWidth, countHeight, readback).then(() => {
      let still = 0;
      for (let at = 0; at < readback.length; at += 4) still += readback[at]!;
      refining = still / (width * height);
    }, () => undefined).finally(() => { counting = false; });
  };
  const over = () => samples >= settings.samples || stopped() || (settings.timeLimit > 0 && seconds() >= settings.timeLimit) || (adaptive && refining === 0);
  // Stopped, it ends with the batch under way, whole passes kept, once it has a pass to show.
  const halted = () => stopped() && samples > 0;
  const issue = () => {
    for (let k = 0; k < batch && !halted() && !(next === 0 && k > 0 && over()); k += 1) {
      const [x, y, w, h] = tiles[next]!;
      set(tracing, { uPrevious: read.textures[0], uPreviousAlbedo: read.textures[1], uPreviousGuide: read.textures[2], uSample: firstSample + samples, uStopped: stoppedMap() });
      write.scissor.set(x, y, w, h);
      write.scissorTest = true;
      draw(traceQuad, write);
      last = write;
      next += 1;
      if (next === tiles.length) {
        [read, write] = [write, read];
        samples += 1;
        next = 0;
        if (adaptive && samples >= least && (samples - least) % CHECK_EVERY === 0) check();
      }
    }
    pending.push({ sync: gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0)!, at: performance.now() });
    gl.flush();
  };
  try {
    await new Promise<void>((resolve, reject) => {
      // Timers rather than animation frames, which a covered or hidden window gets once a second at most.
      const step = () => {
        try {
          if (abandoned()) return resolve();
          const failure = tracer.failure();
          if (failure) throw failure;
          // Reading back a pixel the last batch drew waits until the graphics card has done it.
          if (slowed && pending.length > 0) renderer.readRenderTargetPixels(last, 0, 0, 1, 1, probe);
          while (pending.length > 0 && gl.getSyncParameter(pending[0]!.sync, gl.SYNC_STATUS) === gl.SIGNALED) {
            const { sync, at } = pending.shift()!;
            gl.deleteSync(sync);
            // A batch took from when it was issued, or from when the one before it was done, until now.
            const now = performance.now(), took = now - Math.max(at, doneAt);
            doneAt = now;
            const aim = slowed ? BATCH_MS * SLOWED_GROWTH : BATCH_MS, most = tiles.length * MAX_PASSES * (slowed ? SLOWED_GROWTH : 1);
            batch = took < aim / 2 ? Math.min(most, batch * 2) : took > aim * 2 ? Math.max(1, batch >> 1) : Math.min(most, batch);
          }
          if (early(samples, shown) || performance.now() - shownAt >= SHOW_EVERY_MS) show();
          if ((next === 0 && over()) || halted()) return resolve();
          while (pending.length < (slowed ? 1 : IN_FLIGHT) && !halted() && !(next === 0 && over())) issue();
          const planned = performance.now();
          if (!slowed) {
            setTimeout(() => {
              slowed = performance.now() - planned > LATE_MS;
              checkedAt = performance.now();
              step();
            }, 4);
            return;
          }
          channel.port2.postMessage(null);
          if (checking || planned - checkedAt < CHECK_EVERY_MS) return;
          checking = true;
          setTimeout(() => {
            checking = false;
            checkedAt = performance.now();
            slowed = checkedAt - planned > LATE_MS;
          }, 4);
        } catch (error) {
          reject(error instanceof Error ? error : new RenderError("The Path Tracer stopped."));
        }
      };
      channel.port1.onmessage = step;
      step();
    });
  } finally {
    channel.port1.close();
    for (const { sync } of pending.splice(0)) gl.deleteSync(sync);
  }
  if (!abandoned()) show();
  return finished(samples);

  function finished(samples = 0): RenderResult {
    input.onProgress({ phase: "done", samples, target: settings.samples, seconds: seconds(), ...(settings.noiseThreshold > 0 ? { refining: 0 } : {}) });
    return { canvas, width, height, milliseconds: performance.now() - started, supersample: 1, transparent: settings.transparent, samples };
  }
}

/**
 * The triangles in the hierarchy's order as the shader reads them: a corner, the surface; the first edge, and
 * the chance of sampling a point here as a light (the share of all glow over the area); the second edge. Then
 * their normals, their texture coordinates, and the glowing triangles with their running share of all glow.
 */
export function layout(traced: Pick<TraceScene, "positions" | "normals" | "uvs" | "surfaceOf" | "glow">, order: Uint32Array): {
  triangles: Float32Array; normals: Float32Array; uvs: Float32Array; emitters: Float32Array;
} {
  const count = order.length;
  const { positions: p, normals: n, uvs: t, glow } = traced;
  const triangles = new Float32Array(count * 12), normals = new Float32Array(count * 12), uvs = new Float32Array(t.length > 0 ? count * 8 : 4);
  const total = glow.reduce((sum, value) => sum + value, 0);
  const emitters: number[] = [];
  let running = 0;
  for (let at = 0; at < count; at += 1) {
    const triangle = order[at]!, from = triangle * 9, to = at * 12;
    const e1 = [p[from + 3]! - p[from]!, p[from + 4]! - p[from + 1]!, p[from + 5]! - p[from + 2]!];
    const e2 = [p[from + 6]! - p[from]!, p[from + 7]! - p[from + 1]!, p[from + 8]! - p[from + 2]!];
    const power = total > 0 ? glow[triangle]! : 0;
    const area = Math.hypot(e1[1]! * e2[2]! - e1[2]! * e2[1]!, e1[2]! * e2[0]! - e1[0]! * e2[2]!, e1[0]! * e2[1]! - e1[1]! * e2[0]!) / 2;
    triangles.set([p[from]!, p[from + 1]!, p[from + 2]!, traced.surfaceOf[triangle]!, ...e1, power > 0 && area > 0 ? power / total / area : 0, ...e2, 0], to);
    normals.set([n[from]!, n[from + 1]!, n[from + 2]!, 0, n[from + 3]!, n[from + 4]!, n[from + 5]!, 0, n[from + 6]!, n[from + 7]!, n[from + 8]!, 0], to);
    if (t.length > 0) uvs.set([t[triangle * 6]!, t[triangle * 6 + 1]!, t[triangle * 6 + 2]!, t[triangle * 6 + 3]!, t[triangle * 6 + 4]!, t[triangle * 6 + 5]!, 0, 0], at * 8);
    if (power > 0 && area > 0) {
      running += power;
      emitters.push(at, running / total, 0, 0);
    }
  }
  // The last share is all of it, whatever the sum's rounding.
  if (emitters.length > 0) emitters[emitters.length - 3] = 1;
  return { triangles, normals, uvs, emitters: new Float32Array(emitters) };
}

/** The lights' texels, then the light profiles' values, one a texel. */
export function lightTable(traced: Pick<TraceScene, "lights" | "profiles">): Float32Array {
  const table = new Float32Array(traced.lights.length + traced.profiles.length * 4);
  table.set(traced.lights);
  traced.profiles.forEach((value, index) => { table[traced.lights.length + index * 4] = value; });
  return table;
}

/** A picture's tables in one: its rows' running sums, then from the next whole texel its columns'. */
function envTables(tables: { readonly rows: Float32Array; readonly columns: Float32Array }): Float32Array {
  const at = Math.ceil(tables.rows.length / 4) * 4, joined = new Float32Array(at + tables.columns.length);
  joined.set(tables.rows);
  joined.set(tables.columns, at);
  return joined;
}

/** The maps as one texture array of RGBA layers, a layer each at RENDER_MAP_SIZE; one empty layer without maps. */
function mapArray(maps: readonly Texture[]): DataArrayTexture {
  const size = maps.length > 0 ? RENDER_MAP_SIZE : 1, layers = Math.max(1, maps.length);
  const pixels = new Uint8Array(size * size * 4 * layers);
  maps.forEach((texture, layer) => pixels.set(layerPixels(texture, size), layer * size * size * 4));
  const array = new DataArrayTexture(pixels, size, size, layers);
  array.format = RGBAFormat;
  array.type = UnsignedByteType;
  array.minFilter = array.magFilter = LinearFilter;
  array.wrapS = array.wrapT = RepeatWrapping;
  array.generateMipmaps = false;
  array.needsUpdate = true;
  return array;
}

/** A map's pixels, `size` a side, rows from the bottom up as textures hold them. */
function layerPixels(texture: Texture, size: number): Uint8Array {
  const image = texture.image as { data?: ArrayLike<number>; width?: number; height?: number } | null;
  if (image?.data && image.width === size && image.height === size) return Uint8Array.from(image.data);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) throw new RenderError("This browser could not read a map's picture.");
  context.drawImage(texture.image as CanvasImageSource, 0, 0, size, size);
  return new Uint8Array(context.getImageData(0, 0, size, size).data.buffer);
}
