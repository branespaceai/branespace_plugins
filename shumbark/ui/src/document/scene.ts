/** The scene document stored in a .shumbark file's SCNE chunk (UTF-8 JSON, Z-up like 3ds Max). */
import type { PolyMesh } from "../geometry/mesh/polymesh";
import type { HdrImage } from "../textures/hdr";
import { imageName } from "../textures/images";
import { AnimationError, DEFAULT_TIME, FRAME_LIMIT, sameTime, timeFromJson, timeToJson, type TimeSettings } from "./animation";
import { MAX_MATERIALS, MaterialError, materialFromJson, materialToJson, type Material } from "./materials";
import { linkProblem, motionProblem } from "../hierarchy/links";
import { isGeometry, MAX_NODES, validName, type SceneNode } from "./nodes";
import { NodeError, nodeFromJson, nodeToJson } from "./nodeJson";

export const SCENE_FORMAT = "shumbark.scene";
/**
 * The newest scene version this release reads. Bumped only for incompatible changes; new optional fields keep
 * the version and survive as `extra`. Version 2 adds links and pivot offsets, which older releases would ignore
 * and so show objects in the wrong place: a scene is written as version 2 only when it has either. Version 3
 * adds controllers and the targets of target lights and cameras, for the same reason, and only when it has them.
 */
export const SCENE_VERSION = 3;
export const UNITS = ["generic", "millimeters", "centimeters", "meters", "inches", "feet"] as const;
export type Units = (typeof UNITS)[number];
/** Metres a scene unit is, for light in real units and camera lenses; generic units count as inches, as the classic modeller's do. */
export const METRES_PER_UNIT: Readonly<Record<Units, number>> = { generic: 0.0254, millimeters: 0.001, centimeters: 0.01, meters: 1, inches: 0.0254, feet: 0.3048 };
export const UNIT_LABELS: Record<Units, string> = {
  generic: "Generic units", millimeters: "Millimeters", centimeters: "Centimeters",
  meters: "Meters", inches: "Inches", feet: "Feet",
};
const UNIT_SUFFIX: Record<Units, string> = { generic: "", millimeters: " mm", centimeters: " cm", meters: " m", inches: " in", feet: " ft" };
export const MAX_NAME_LENGTH = 120;
export const GRID_SPACING_RANGE = { min: 0.001, max: 100000 } as const;
export const MAJOR_EVERY_RANGE = { min: 1, max: 100 } as const;
const KNOWN_KEYS = new Set(["format", "version", "name", "units", "grid", "nodes", "materials", "environment", "render", "time", "selection_sets"]);
const HEX = /^#[0-9a-f]{6}$/i;
const toHex = (value: number) => `#${value.toString(16).padStart(6, "0")}`;

export interface GridSettings {
  /** Distance between minor grid lines, in scene units. */
  readonly spacing: number;
  /** Every n-th line is a major line. */
  readonly majorEvery: number;
}

/** A gradient from the ground through the horizon to the zenith, round the world's Z axis. */
export interface Sky {
  readonly zenith: number;
  readonly horizon: number;
  readonly ground: number;
  /** How strongly the sky lights the scene, in percent; at 0 it only shows and is mirrored. */
  readonly light: number;
}
export const DEFAULT_SKY: Sky = { zenith: 0x3a6db4, horizon: 0xc6d4e2, ground: 0x6e665c, light: 100 };
const SKY_KEYS = ["zenith", "horizon", "ground"] as const;
export const SKY_LIGHT_RANGE = { min: 0, max: 1000 } as const;

/** Fog thickens with distance from the eye: linearly from Near to Far, or exponentially towards Far. */
export const FOG_TYPES = ["linear", "exponential"] as const;
export type FogType = (typeof FOG_TYPES)[number];
export interface Fog {
  readonly type: FogType;
  readonly color: number;
  readonly near: number;
  readonly far: number;
}
export const DEFAULT_FOG: Fog = { type: "linear", color: 0xb8bcc2, near: 100, far: 1000 };
export const FOG_RANGE = { min: 0, max: 1e7 } as const;

/**
 * A picture of a place (an HDRI) behind the objects, which lights the scene and is reflected: turned about +Z by
 * `rotation` degrees, its light times `strength`.
 */
export interface Hdri { readonly image: HdrImage; readonly rotation: number; readonly strength: number }
export const HDRI_ROTATION_RANGE = { min: -360, max: 360 } as const;
export const HDRI_STRENGTH_RANGE = { min: 0, max: 1e6 } as const;

/** What renders see around the objects, and reflections mirror: the background colour or a sky, fog and the ambient light. */
export interface Environment {
  readonly background: number;
  readonly ambient: number;
  /** When set, renders show this sky behind the objects instead of the background colour. */
  readonly sky?: Sky;
  /** When set, Perspective and camera renders show fog, and its colour behind the objects. */
  readonly fog?: Fog;
  /** When set, renders show it behind the objects and light by it, in place of the background, the sky and a Daylight's sky. */
  readonly hdri?: Hdri;
  /** Fields from a newer release, written back unchanged. */
  readonly extra: Readonly<Record<string, unknown>>;
}
export const DEFAULT_ENVIRONMENT: Environment = { background: 0x000000, ambient: 0x000000, extra: {} };

/**
 * How a render maps light onto the screen's range. None shows colours as set and clips light above white;
 * Neutral, AgX and Filmic roll bright light off, each with its own look.
 */
export const TONE_MAPPINGS = ["none", "neutral", "agx", "filmic"] as const;
export type ToneMapping = (typeof TONE_MAPPINGS)[number];
export const TONE_MAPPING_LABELS: Readonly<Record<ToneMapping, string>> = { none: "None", neutral: "Neutral", agx: "AgX", filmic: "Filmic" };

/** Which frames Render draws: the current one, the active time segment, or a range; every Nth of them. */
export const TIME_OUTPUTS = ["single", "segment", "range"] as const;
export type TimeOutput = (typeof TIME_OUTPUTS)[number];

/** Which renderer Render uses: the quick scanline renderer, or the Path Tracer, which refines the image as it goes. */
export const RENDERERS = ["scanline", "path_tracer"] as const;
export type Renderer = (typeof RENDERERS)[number];
export const RENDERER_LABELS: Readonly<Record<Renderer, string>> = { scanline: "Scanline", path_tracer: "Path Tracer" };

/** How Render draws the active viewport. */
export interface RenderSettings {
  readonly width: number;
  readonly height: number;
  readonly shadows: boolean;
  readonly antialias: boolean;
  /** Leaves the background out, transparent, for compositing. */
  readonly transparent: boolean;
  readonly toneMapping: ToneMapping;
  /** In stops: each one doubles or halves the light. */
  readonly exposure: number;
  /** Whether the exposure also follows a camera's EV at ISO 100, as daylight in real units needs: EV 15 for a sunny day. */
  readonly physicalCamera: boolean;
  readonly ev: number;
  /** Ambient occlusion darkens creases and contacts within a radius in scene units, or one the render works out. */
  readonly occlusion: boolean;
  readonly occlusionRadius?: number;
  /** In percent. */
  readonly occlusionStrength: number;
  /** How many times its own Shadow Map Size each light's shadow map is in scanline renders (SHADOW_QUALITIES). */
  readonly shadowQuality: number;
  readonly renderer: Renderer;
  /** The Path Tracer's samples a pixel, the seconds it may take (0 for no limit) and how many times light may bounce. */
  readonly samples: number;
  readonly timeLimit: number;
  readonly bounces: number;
  /**
   * The Path Tracer stops refining a pixel once the noise left in it is below this share of its brightness's
   * square root (see trace.ts), up to its samples; 0 refines every pixel to its samples.
   */
  readonly noiseThreshold: number;
  /** How strongly bright light glares round itself, as it spreads in a lens, in percent: 0 for none (see glare.ts). */
  readonly glare: number;
  /** Whether the Path Tracer smooths the noise left in its picture, and blurs what lies off its focus at this f-stop. */
  readonly denoise: boolean;
  readonly depthOfField: boolean;
  readonly fStop: number;
  readonly timeOutput: TimeOutput;
  /** The frames of a range, both included. */
  readonly rangeStart: number;
  readonly rangeEnd: number;
  readonly everyNth: number;
  readonly extra: Readonly<Record<string, unknown>>;
}
export const DEFAULT_RENDER: RenderSettings = {
  width: 640, height: 480, shadows: true, antialias: true, transparent: false, toneMapping: "none", exposure: 0, physicalCamera: false, ev: 15, occlusion: true, occlusionStrength: 100,
  shadowQuality: 1,
  renderer: "scanline", samples: 1024, timeLimit: 0, bounces: 8, noiseThreshold: 0.02, glare: 0, denoise: true, depthOfField: false, fStop: 2.8, timeOutput: "single", rangeStart: 0, rangeEnd: 100, everyNth: 1, extra: {},
};
export const RENDER_SIZE_RANGE = { min: 16, max: 4096 } as const;
export const EXPOSURE_RANGE = { min: -10, max: 10 } as const;
export const EV_RANGE = { min: -6, max: 24 } as const;
/** What a render multiplies light by before tone mapping: 2 to the exposure's stops, and with a physical camera 1 / (1.2 × 2 to the EV). */
export const exposureScale = (render: Pick<RenderSettings, "exposure" | "physicalCamera" | "ev">) => 2 ** render.exposure / (render.physicalCamera ? 1.2 * 2 ** render.ev : 1);
export const OCCLUSION_RADIUS_RANGE = { min: 1e-3, max: 1e7 } as const;
export const OCCLUSION_STRENGTH_RANGE = { min: 0, max: 100 } as const;
export const SHADOW_QUALITIES = [0.5, 1, 2, 4] as const;
export const EVERY_NTH_RANGE = { min: 1, max: 1000 } as const;
export const SAMPLES_RANGE = { min: 1, max: 65536 } as const;
export const TIME_LIMIT_RANGE = { min: 0, max: 86400 } as const;
export const BOUNCES_RANGE = { min: 1, max: 32 } as const;
export const F_STOP_RANGE = { min: 0.5, max: 64 } as const;
export const NOISE_THRESHOLD_RANGE = { min: 0, max: 1 } as const;
export const GLARE_RANGE = { min: 0, max: 100 } as const;
const RENDER_KEYS = [
  "width", "height", "shadows", "antialias", "transparent", "toneMapping", "exposure", "physicalCamera", "ev", "occlusion", "occlusionRadius", "occlusionStrength",
  "shadowQuality", "renderer", "samples", "timeLimit", "bounces", "noiseThreshold", "glare", "denoise", "depthOfField", "fStop", "timeOutput", "rangeStart", "rangeEnd", "everyNth",
] as const;

/** The render settings as scene files name them. */
export const RENDER_FILE_KEYS = [
  "width", "height", "shadows", "antialias", "transparent", "tone_mapping", "exposure", "physical_camera", "ev", "ambient_occlusion", "ao_radius", "ao_strength",
  "shadow_quality", "renderer", "samples", "time_limit", "bounces", "noise_threshold", "glare", "denoise", "depth_of_field", "f_stop", "time_output", "range_start", "range_end", "every_nth",
] as const;

/** The frames Render draws, in order. */
export function renderFrames(render: Pick<RenderSettings, "timeOutput" | "rangeStart" | "rangeEnd" | "everyNth">, time: Pick<TimeSettings, "start" | "end">, current: number): number[] {
  if (render.timeOutput === "single") return [current];
  const [from, to] = render.timeOutput === "segment" ? [time.start, time.end] : [render.rangeStart, render.rangeEnd];
  const frames: number[] = [];
  for (let frame = from; frame <= to; frame += render.everyNth) frames.push(frame);
  return frames;
}

export interface Scene {
  readonly name: string;
  readonly units: Units;
  readonly grid: GridSettings;
  /** Objects in creation order; kinds from a newer release are kept verbatim as foreign nodes. */
  readonly nodes: readonly SceneNode[];
  /** The material library; objects name materials by id. */
  readonly materials: readonly Material[];
  readonly environment: Environment;
  readonly render: RenderSettings;
  /** The frame rate and the active time segment. */
  readonly time: TimeSettings;
  /** Named selection sets, in the order they were made. */
  readonly selectionSets: readonly SelectionSet[];
  /** Top-level fields from a newer release, written back unchanged. */
  readonly extra: Readonly<Record<string, unknown>>;
  /** The frame a scene evaluated by sceneAt stands at, where particle systems need it; never saved. */
  readonly now?: number;
}

/** A named selection set: objects kept under a name, by id; what is gone from the scene is left out when it is chosen. */
export interface SelectionSet { readonly name: string; readonly nodes: readonly string[] }
export const MAX_SELECTION_SETS = 1000;

export class SceneError extends Error {}

export function newScene(): Scene {
  return {
    name: "Untitled", units: "generic", grid: { spacing: 10, majorEvery: 10 }, nodes: [], materials: [],
    environment: DEFAULT_ENVIRONMENT, render: DEFAULT_RENDER, time: DEFAULT_TIME, selectionSets: [], extra: {},
  };
}

/** The scene as JSON; `meshKey` names each editable mesh's MESH record (see sceneFile.ts). */
export function sceneToJson(scene: Scene, meshKey?: (mesh: PolyMesh) => string): Record<string, unknown> {
  validateSettings(scene);
  return {
    ...scene.extra,
    format: SCENE_FORMAT,
    version: sceneVersion(scene),
    name: scene.name,
    units: scene.units,
    grid: { spacing: scene.grid.spacing, major_every: scene.grid.majorEvery },
    nodes: scene.nodes.map((node) => nodeToJson(node, meshKey)),
    // Scenes that use no materials and keep the default environment and render settings stay as they were before those existed.
    ...(scene.materials.length ? { materials: scene.materials.map(materialToJson) } : {}),
    ...(sameEnvironment(scene.environment, DEFAULT_ENVIRONMENT) ? {} : { environment: environmentToJson(scene.environment) }),
    ...(sameRender(scene.render, DEFAULT_RENDER) ? {} : { render: renderToJson(scene.render) }),
    ...(sameTime(scene.time, DEFAULT_TIME) ? {} : { time: timeToJson(scene.time) }),
    ...(scene.selectionSets.length ? { selection_sets: scene.selectionSets.map((set) => ({ name: set.name, nodes: [...set.nodes] })) } : {}),
  };
}

/**
 * The version a scene is written as: 3 once anything has a controller or is a target, 2 once anything is linked
 * or has its pivot apart from its geometry, else 1.
 */
const sceneVersion = (scene: Scene): number =>
  (scene.nodes.some((node) => node.type !== "foreign" && (node.motion !== undefined || node.type === "target")) ? 3
    : scene.nodes.some((node) => node.type !== "foreign" && (node.parent !== undefined || (isGeometry(node) && node.offset !== undefined))) ? 2 : 1);

export const sameSky = (a: Sky | undefined, b: Sky | undefined) =>
  a === b || (a !== undefined && b !== undefined && SKY_KEYS.every((key) => a[key] === b[key]) && a.light === b.light);
export const sameFog = (a: Fog | undefined, b: Fog | undefined) =>
  a === b || (a !== undefined && b !== undefined && a.type === b.type && a.color === b.color && a.near === b.near && a.far === b.far);
const sameHdri = (a: Hdri | undefined, b: Hdri | undefined) =>
  a === b || (a !== undefined && b !== undefined && a.image.sha256 === b.image.sha256 && a.rotation === b.rotation && a.strength === b.strength);
export const sameEnvironment = (a: Environment, b: Environment) =>
  a.background === b.background && a.ambient === b.ambient && sameSky(a.sky, b.sky) && sameFog(a.fog, b.fog) && sameHdri(a.hdri, b.hdri)
  && Object.keys(a.extra).length === 0 && Object.keys(b.extra).length === 0;
/** Whether two sets of render settings render alike, whatever fields from newer releases they carry. */
export const sameRenderSettings = (a: Omit<RenderSettings, "extra">, b: Omit<RenderSettings, "extra">) => RENDER_KEYS.every((key) => a[key] === b[key]);
export const sameRender = (a: RenderSettings, b: RenderSettings) =>
  sameRenderSettings(a, b) && Object.keys(a.extra).length === 0 && Object.keys(b.extra).length === 0;

export function environmentToJson(environment: Environment): Record<string, unknown> {
  const { sky, fog, hdri } = environment;
  return {
    ...environment.extra, background: toHex(environment.background), ambient: toHex(environment.ambient),
    ...(sky ? { sky: { zenith: toHex(sky.zenith), horizon: toHex(sky.horizon), ground: toHex(sky.ground), light: sky.light } } : {}),
    ...(fog ? { fog: { type: fog.type, color: toHex(fog.color), near: fog.near, far: fog.far } } : {}),
    ...(hdri ? { hdri: { image: { name: hdri.image.name, sha256: hdri.image.sha256 }, rotation: hdri.rotation, strength: hdri.strength } } : {}),
  };
}

export function renderToJson(render: RenderSettings): Record<string, unknown> {
  return {
    ...render.extra, width: render.width, height: render.height, shadows: render.shadows, antialias: render.antialias, transparent: render.transparent,
    tone_mapping: render.toneMapping, exposure: render.exposure, physical_camera: render.physicalCamera, ev: render.ev, ambient_occlusion: render.occlusion,
    ...(render.occlusionRadius === undefined ? {} : { ao_radius: render.occlusionRadius }), ao_strength: render.occlusionStrength, shadow_quality: render.shadowQuality,
    renderer: render.renderer, samples: render.samples, time_limit: render.timeLimit, bounces: render.bounces, noise_threshold: render.noiseThreshold, glare: render.glare,
    denoise: render.denoise, depth_of_field: render.depthOfField, f_stop: render.fStop, time_output: render.timeOutput, range_start: render.rangeStart, range_end: render.rangeEnd, every_nth: render.everyNth,
  };
}

/** Read a scene; `meshes` holds the file's MESH records by key and `images` its pictures by digest. */
export function sceneFromJson(value: unknown, meshes: ReadonlyMap<string, PolyMesh> = new Map(), images: ReadonlyMap<string, Uint8Array> = new Map()): Scene {
  const item = record(value, "The scene document");
  if (item.format !== SCENE_FORMAT) throw new SceneError("The file does not contain a Shumbark scene.");
  if (!Number.isSafeInteger(item.version) || (item.version as number) < 1) throw new SceneError("The scene version is malformed.");
  if ((item.version as number) > SCENE_VERSION) throw new SceneError(`The scene was written by a newer release (scene version ${String(item.version)}).`);
  const grid = record(item.grid, "The grid settings");
  if (!Array.isArray(item.nodes) || item.nodes.length > MAX_NODES) throw new SceneError("The scene's node list is malformed.");
  let nodes: SceneNode[];
  try {
    nodes = item.nodes.map((node) => withProfileBytes(nodeFromJson(node, meshes), images));
  } catch (error) {
    throw new SceneError(error instanceof NodeError ? error.message : "A scene node is malformed.");
  }
  if (new Set(nodes.map((node) => node.id)).size !== nodes.length) throw new SceneError("Two scene nodes share an id.");
  const links = linkProblem(nodes) ?? motionProblem(nodes);
  if (links) throw new SceneError(links);
  const materials = materialsFromJson(item.materials, images);
  const known = new Set(materials.map((material) => material.id));
  for (const node of nodes) {
    if (isGeometry(node) && node.material !== undefined && !known.has(node.material)) throw new SceneError(`The material of ${node.name} is missing from the scene.`);
  }
  const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN_KEYS.has(key)));
  const scene: Scene = {
    name: item.name as string,
    units: item.units as Units,
    grid: { spacing: grid.spacing as number, majorEvery: grid.major_every as number },
    nodes,
    materials,
    environment: environmentFromJson(item.environment, images),
    render: renderFromJson(item.render),
    time: timeOf(item.time),
    selectionSets: selectionSetsFromJson(item.selection_sets),
    extra,
  };
  validateSettings(scene);
  return scene;
}

/** Named selection sets: [{"name": ..., "nodes": [id, ...]}, ...], each name used once. */
function selectionSetsFromJson(value: unknown): SelectionSet[] {
  if (value === undefined) return [];
  if (!Array.isArray(value) || value.length > MAX_SELECTION_SETS) throw new SceneError("The named selection sets are malformed.");
  const sets = value.map((raw): SelectionSet => {
    const item = raw !== null && typeof raw === "object" && !Array.isArray(raw) ? raw as Record<string, unknown> : undefined;
    if (!item || typeof item.name !== "string" || !validName(item.name) || !Array.isArray(item.nodes) || item.nodes.length > MAX_NODES
      || !item.nodes.every((id) => typeof id === "string" && id.length > 0 && id.length <= 40)) throw new SceneError("A named selection set is malformed.");
    return { name: item.name, nodes: item.nodes as string[] };
  });
  if (new Set(sets.map((set) => set.name)).size !== sets.length) throw new SceneError("Two named selection sets share a name.");
  return sets;
}

function materialsFromJson(value: unknown, images: ReadonlyMap<string, Uint8Array>): Material[] {
  if (value === undefined) return [];
  if (!Array.isArray(value) || value.length > MAX_MATERIALS) throw new SceneError("The scene's material library is malformed.");
  let materials: Material[];
  try {
    materials = value.map((item) => materialFromJson(item, images));
  } catch (error) {
    throw new SceneError(error instanceof MaterialError ? error.message : "A material is malformed.");
  }
  if (new Set(materials.map((material) => material.id)).size !== materials.length) throw new SceneError("Two materials share an id.");
  return materials;
}

function timeOf(value: unknown): TimeSettings {
  try {
    return timeFromJson(value);
  } catch (error) {
    throw new SceneError(error instanceof AnimationError ? error.message : "The time settings are malformed.");
  }
}

export function environmentFromJson(value: unknown, images: ReadonlyMap<string, Uint8Array>): Environment {
  if (value === undefined) return DEFAULT_ENVIRONMENT;
  const item = record(value, "The environment");
  const colour = (from: Record<string, unknown>, key: string, fallback: number, what: string) => {
    const raw = from[key];
    if (raw === undefined) return fallback;
    if (typeof raw !== "string" || !HEX.test(raw)) throw new SceneError(`The ${what} colour is invalid.`);
    return Number.parseInt(raw.slice(1), 16);
  };
  const environment: Environment = {
    background: colour(item, "background", DEFAULT_ENVIRONMENT.background, "environment's background"),
    ambient: colour(item, "ambient", DEFAULT_ENVIRONMENT.ambient, "environment's ambient"),
    extra: extraOf(item, ["background", "ambient", "sky", "fog", "hdri"]),
  };
  const sky = item.sky === undefined ? undefined : record(item.sky, "The sky");
  const fog = item.fog === undefined ? undefined : record(item.fog, "The fog");
  const hdri = item.hdri === undefined ? undefined : record(item.hdri, "The HDRI");
  return {
    ...environment,
    ...(sky ? { sky: {
      ...Object.fromEntries(SKY_KEYS.map((key) => [key, colour(sky, key, DEFAULT_SKY[key], `sky's ${key}`)])) as Record<(typeof SKY_KEYS)[number], number>,
      light: number(sky, "light", DEFAULT_SKY.light, SKY_LIGHT_RANGE, "The sky's light"),
    } } : {}),
    ...(fog ? { fog: fogFromJson(fog, (key, fallback) => colour(fog, key, fallback, "fog's")) } : {}),
    ...(hdri ? { hdri: hdriFromJson(hdri, images) } : {}),
  };
}

/** A light with the bytes the file carries for its profile, by their digest; without them it shines as if it had none. */
function withProfileBytes(node: SceneNode, images: ReadonlyMap<string, Uint8Array>): SceneNode {
  const bytes = node.type === "light" && node.profile ? images.get(node.profile.sha256) : undefined;
  return bytes && node.type === "light" ? { ...node, profile: { ...node.profile!, bytes } } : node;
}

/** An HDRI from a file; `images` holds the file's pictures by digest. */
function hdriFromJson(item: Record<string, unknown>, images: ReadonlyMap<string, Uint8Array>): Hdri {
  const image = record(item.image, "The HDRI's picture");
  if (typeof image.name !== "string" || imageName(image.name) !== image.name || typeof image.sha256 !== "string" || !/^[0-9a-f]{64}$/.test(image.sha256)) {
    throw new SceneError("The HDRI's picture is named in a malformed way.");
  }
  const bytes = images.get(image.sha256);
  return {
    image: { name: image.name, sha256: image.sha256, ...(bytes ? { bytes } : {}) },
    rotation: number(item, "rotation", 0, HDRI_ROTATION_RANGE, "The HDRI's rotation"), strength: number(item, "strength", 1, HDRI_STRENGTH_RANGE, "The HDRI's strength"),
  };
}

function fogFromJson(item: Record<string, unknown>, colour: (key: string, fallback: number) => number): Fog {
  const type = item.type ?? DEFAULT_FOG.type;
  if (!(FOG_TYPES as readonly unknown[]).includes(type)) throw new SceneError("The fog's type is not one this release knows.");
  const near = number(item, "near", DEFAULT_FOG.near, FOG_RANGE, "The fog's near distance");
  const far = number(item, "far", DEFAULT_FOG.far, FOG_RANGE, "The fog's far distance");
  if (far <= near) throw new SceneError("The fog must end farther away than it starts.");
  return { type: type as FogType, color: colour("color", DEFAULT_FOG.color), near, far };
}

/** A finite number within `range`, or `fallback` when the field is missing. */
function number(item: Record<string, unknown>, key: string, fallback: number, range: { readonly min: number; readonly max: number }, what: string): number {
  const raw = item[key] ?? fallback;
  if (typeof raw !== "number" || !Number.isFinite(raw) || raw < range.min || raw > range.max) throw new SceneError(`${what} must be from ${range.min} to ${range.max}.`);
  return raw;
}

export function renderFromJson(value: unknown): RenderSettings {
  if (value === undefined) return DEFAULT_RENDER;
  const item = record(value, "The render settings");
  const size = (key: "width" | "height") => {
    const raw = item[key] ?? DEFAULT_RENDER[key];
    if (!Number.isSafeInteger(raw) || (raw as number) < RENDER_SIZE_RANGE.min || (raw as number) > RENDER_SIZE_RANGE.max) {
      throw new SceneError(`The render ${key} must be a whole number of pixels from ${RENDER_SIZE_RANGE.min} to ${RENDER_SIZE_RANGE.max}.`);
    }
    return raw as number;
  };
  const flag = (key: string, fallback: boolean) => {
    const raw = item[key] ?? fallback;
    if (typeof raw !== "boolean") throw new SceneError(`The render setting ${key} must be true or false.`);
    return raw;
  };
  const toneMapping = item.tone_mapping ?? DEFAULT_RENDER.toneMapping;
  if (!(TONE_MAPPINGS as readonly unknown[]).includes(toneMapping)) throw new SceneError("The render's tone mapping is not one this release knows.");
  const radius = item.ao_radius === undefined ? undefined : number(item, "ao_radius", 1, OCCLUSION_RADIUS_RANGE, "The ambient occlusion radius");
  const shadowQuality = item.shadow_quality ?? DEFAULT_RENDER.shadowQuality;
  if (!(SHADOW_QUALITIES as readonly unknown[]).includes(shadowQuality)) throw new SceneError(`The render's shadow quality must be one of ${SHADOW_QUALITIES.join(", ")}.`);
  const renderer = item.renderer ?? DEFAULT_RENDER.renderer;
  if (!(RENDERERS as readonly unknown[]).includes(renderer)) throw new SceneError("The render's renderer is not one this release knows.");
  const whole = (key: string, fallback: number, range: { readonly min: number; readonly max: number }, what: string) => {
    const raw = item[key] ?? fallback;
    if (!Number.isSafeInteger(raw) || (raw as number) < range.min || (raw as number) > range.max) throw new SceneError(`${what} must be a whole number from ${range.min} to ${range.max}.`);
    return raw as number;
  };
  const timeOutput = item.time_output ?? DEFAULT_RENDER.timeOutput;
  if (!(TIME_OUTPUTS as readonly unknown[]).includes(timeOutput)) throw new SceneError("The render's time output is not one this release knows.");
  const frame = (key: string, fallback: number) => {
    const raw = item[key] ?? fallback;
    if (!Number.isSafeInteger(raw) || Math.abs(raw as number) > FRAME_LIMIT) throw new SceneError(`The render's ${key.replace("_", " ")} must be a whole frame.`);
    return raw as number;
  };
  const rangeStart = frame("range_start", DEFAULT_RENDER.rangeStart), rangeEnd = frame("range_end", DEFAULT_RENDER.rangeEnd);
  if (rangeEnd < rangeStart) throw new SceneError("The render's range must not end before it starts.");
  const everyNth = item.every_nth ?? DEFAULT_RENDER.everyNth;
  if (!Number.isSafeInteger(everyNth) || (everyNth as number) < EVERY_NTH_RANGE.min || (everyNth as number) > EVERY_NTH_RANGE.max) {
    throw new SceneError(`The render's every Nth frame must be a whole number from ${EVERY_NTH_RANGE.min} to ${EVERY_NTH_RANGE.max}.`);
  }
  return {
    width: size("width"), height: size("height"), shadows: flag("shadows", DEFAULT_RENDER.shadows), antialias: flag("antialias", DEFAULT_RENDER.antialias),
    transparent: flag("transparent", DEFAULT_RENDER.transparent), toneMapping: toneMapping as ToneMapping,
    exposure: number(item, "exposure", DEFAULT_RENDER.exposure, EXPOSURE_RANGE, "The render's exposure"),
    physicalCamera: flag("physical_camera", DEFAULT_RENDER.physicalCamera), ev: number(item, "ev", DEFAULT_RENDER.ev, EV_RANGE, "The camera's EV"),
    occlusion: flag("ambient_occlusion", DEFAULT_RENDER.occlusion), ...(radius === undefined ? {} : { occlusionRadius: radius }),
    occlusionStrength: number(item, "ao_strength", DEFAULT_RENDER.occlusionStrength, OCCLUSION_STRENGTH_RANGE, "The ambient occlusion strength"),
    shadowQuality: shadowQuality as number,
    renderer: renderer as Renderer, samples: whole("samples", DEFAULT_RENDER.samples, SAMPLES_RANGE, "The Path Tracer's samples"),
    timeLimit: number(item, "time_limit", DEFAULT_RENDER.timeLimit, TIME_LIMIT_RANGE, "The Path Tracer's time limit"),
    bounces: whole("bounces", DEFAULT_RENDER.bounces, BOUNCES_RANGE, "The Path Tracer's bounces"),
    // Files from before the noise threshold trace every pixel to its samples, as they did; and show no glare.
    noiseThreshold: number(item, "noise_threshold", 0, NOISE_THRESHOLD_RANGE, "The Path Tracer's noise threshold"), glare: number(item, "glare", 0, GLARE_RANGE, "The render's glare"),
    denoise: flag("denoise", DEFAULT_RENDER.denoise), depthOfField: flag("depth_of_field", DEFAULT_RENDER.depthOfField),
    fStop: number(item, "f_stop", DEFAULT_RENDER.fStop, F_STOP_RANGE, "The depth of field's f-stop"),
    timeOutput: timeOutput as TimeOutput, rangeStart, rangeEnd, everyNth: everyNth as number,
    extra: extraOf(item, RENDER_FILE_KEYS),
  };
}

function extraOf(item: Record<string, unknown>, known: readonly string[]): Record<string, unknown> {
  return Object.fromEntries(Object.entries(item).filter(([key]) => !known.includes(key)));
}

/** Throws a SceneError naming the first setting that is out of range. */
export function validateSettings(scene: Pick<Scene, "name" | "units" | "grid">): void {
  const name = scene.name;
  if (typeof name !== "string" || name.trim() === "" || name.length > MAX_NAME_LENGTH || /[\u0000-\u001f\u007f]/.test(name)) {
    throw new SceneError(`The scene name must be 1 to ${MAX_NAME_LENGTH} printable characters.`);
  }
  if (!(UNITS as readonly string[]).includes(scene.units)) throw new SceneError("The scene units are not supported.");
  const { spacing, majorEvery } = scene.grid;
  if (typeof spacing !== "number" || !Number.isFinite(spacing) || spacing < GRID_SPACING_RANGE.min || spacing > GRID_SPACING_RANGE.max) {
    throw new SceneError(`The grid spacing must be between ${GRID_SPACING_RANGE.min} and ${GRID_SPACING_RANGE.max}.`);
  }
  if (!Number.isSafeInteger(majorEvery) || majorEvery < MAJOR_EVERY_RANGE.min || majorEvery > MAJOR_EVERY_RANGE.max) {
    throw new SceneError(`Major grid lines must repeat every ${MAJOR_EVERY_RANGE.min} to ${MAJOR_EVERY_RANGE.max} lines.`);
  }
}

export function formatLength(value: number, units: Units): string {
  return `${Number(value.toPrecision(6))}${UNIT_SUFFIX[units]}`;
}

function record(value: unknown, what: string): Record<string, unknown> {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new SceneError(`${what} is malformed.`);
  return value as Record<string, unknown>;
}
