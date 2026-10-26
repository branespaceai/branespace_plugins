/** The scene document stored in a .shumbark file's SCNE chunk (UTF-8 JSON, Z-up like 3ds Max). */
import type { PolyMesh } from "../geometry/mesh/polymesh";
import { MAX_MATERIALS, MaterialError, materialFromJson, materialToJson, type Material } from "./materials";
import { isGeometry, MAX_NODES, NodeError, nodeFromJson, nodeToJson, type SceneNode } from "./nodes";

export const SCENE_FORMAT = "shumbark.scene";
/** Bumped only for incompatible changes; new optional fields keep the version and survive as `extra`. */
export const SCENE_VERSION = 1;
export const UNITS = ["generic", "millimeters", "centimeters", "meters", "inches", "feet"] as const;
export type Units = (typeof UNITS)[number];
export const UNIT_LABELS: Record<Units, string> = {
  generic: "Generic units", millimeters: "Millimeters", centimeters: "Centimeters",
  meters: "Meters", inches: "Inches", feet: "Feet",
};
const UNIT_SUFFIX: Record<Units, string> = { generic: "", millimeters: " mm", centimeters: " cm", meters: " m", inches: " in", feet: " ft" };
export const MAX_NAME_LENGTH = 120;
export const GRID_SPACING_RANGE = { min: 0.001, max: 100000 } as const;
export const MAJOR_EVERY_RANGE = { min: 1, max: 100 } as const;
const KNOWN_KEYS = new Set(["format", "version", "name", "units", "grid", "nodes", "materials", "environment", "render"]);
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
}
export const DEFAULT_SKY: Sky = { zenith: 0x3a6db4, horizon: 0xc6d4e2, ground: 0x6e665c };
const SKY_KEYS = ["zenith", "horizon", "ground"] as const;

/** What renders see around the objects, and reflections mirror: the background colour or a sky, and the ambient light. */
export interface Environment {
  readonly background: number;
  readonly ambient: number;
  /** When set, renders show this sky behind the objects instead of the background colour. */
  readonly sky?: Sky;
  /** Fields from a newer release, written back unchanged. */
  readonly extra: Readonly<Record<string, unknown>>;
}
export const DEFAULT_ENVIRONMENT: Environment = { background: 0x000000, ambient: 0x000000, extra: {} };

/** How Render draws the active viewport: the output size in pixels, shadows and antialiasing. */
export interface RenderSettings {
  readonly width: number;
  readonly height: number;
  readonly shadows: boolean;
  readonly antialias: boolean;
  readonly extra: Readonly<Record<string, unknown>>;
}
export const DEFAULT_RENDER: RenderSettings = { width: 640, height: 480, shadows: true, antialias: true, extra: {} };
export const RENDER_SIZE_RANGE = { min: 16, max: 4096 } as const;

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
  /** Top-level fields from a newer release, written back unchanged. */
  readonly extra: Readonly<Record<string, unknown>>;
}

export class SceneError extends Error {}

export function newScene(): Scene {
  return {
    name: "Untitled", units: "generic", grid: { spacing: 10, majorEvery: 10 }, nodes: [], materials: [],
    environment: DEFAULT_ENVIRONMENT, render: DEFAULT_RENDER, extra: {},
  };
}

/** The scene as JSON; `meshKey` names each editable mesh's MESH record (see sceneFile.ts). */
export function sceneToJson(scene: Scene, meshKey?: (mesh: PolyMesh) => string): Record<string, unknown> {
  validateSettings(scene);
  return {
    ...scene.extra,
    format: SCENE_FORMAT,
    version: SCENE_VERSION,
    name: scene.name,
    units: scene.units,
    grid: { spacing: scene.grid.spacing, major_every: scene.grid.majorEvery },
    nodes: scene.nodes.map((node) => nodeToJson(node, meshKey)),
    // Scenes that use no materials and keep the default environment and render settings stay as they were before those existed.
    ...(scene.materials.length ? { materials: scene.materials.map(materialToJson) } : {}),
    ...(sameEnvironment(scene.environment, DEFAULT_ENVIRONMENT) ? {} : { environment: environmentToJson(scene.environment) }),
    ...(sameRender(scene.render, DEFAULT_RENDER) ? {} : { render: renderToJson(scene.render) }),
  };
}

export const sameSky = (a: Sky | undefined, b: Sky | undefined) => a === b || (a !== undefined && b !== undefined && SKY_KEYS.every((key) => a[key] === b[key]));
export const sameEnvironment = (a: Environment, b: Environment) =>
  a.background === b.background && a.ambient === b.ambient && sameSky(a.sky, b.sky) && Object.keys(a.extra).length === 0 && Object.keys(b.extra).length === 0;
export const sameRender = (a: RenderSettings, b: RenderSettings) =>
  a.width === b.width && a.height === b.height && a.shadows === b.shadows && a.antialias === b.antialias
  && Object.keys(a.extra).length === 0 && Object.keys(b.extra).length === 0;

function environmentToJson(environment: Environment): Record<string, unknown> {
  const { sky } = environment;
  return {
    ...environment.extra, background: toHex(environment.background), ambient: toHex(environment.ambient),
    ...(sky ? { sky: { zenith: toHex(sky.zenith), horizon: toHex(sky.horizon), ground: toHex(sky.ground) } } : {}),
  };
}

function renderToJson(render: RenderSettings): Record<string, unknown> {
  return { ...render.extra, width: render.width, height: render.height, shadows: render.shadows, antialias: render.antialias };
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
    nodes = item.nodes.map((node) => nodeFromJson(node, meshes));
  } catch (error) {
    throw new SceneError(error instanceof NodeError ? error.message : "A scene node is malformed.");
  }
  if (new Set(nodes.map((node) => node.id)).size !== nodes.length) throw new SceneError("Two scene nodes share an id.");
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
    environment: environmentFromJson(item.environment),
    render: renderFromJson(item.render),
    extra,
  };
  validateSettings(scene);
  return scene;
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

function environmentFromJson(value: unknown): Environment {
  if (value === undefined) return DEFAULT_ENVIRONMENT;
  const item = record(value, "The environment");
  const colour = (from: Record<string, unknown>, key: string, fallback: number, what: string) => {
    const raw = from[key];
    if (raw === undefined) return fallback;
    if (typeof raw !== "string" || !HEX.test(raw)) throw new SceneError(`The ${what} colour is invalid.`);
    return Number.parseInt(raw.slice(1), 16);
  };
  const environment = {
    background: colour(item, "background", DEFAULT_ENVIRONMENT.background, "environment's background"),
    ambient: colour(item, "ambient", DEFAULT_ENVIRONMENT.ambient, "environment's ambient"),
    extra: extraOf(item, ["background", "ambient", "sky"]),
  };
  if (item.sky === undefined) return environment;
  const sky = record(item.sky, "The sky");
  return { ...environment, sky: Object.fromEntries(SKY_KEYS.map((key) => [key, colour(sky, key, DEFAULT_SKY[key], `sky's ${key}`)])) as unknown as Sky };
}

function renderFromJson(value: unknown): RenderSettings {
  if (value === undefined) return DEFAULT_RENDER;
  const item = record(value, "The render settings");
  const size = (key: "width" | "height") => {
    const raw = item[key] ?? DEFAULT_RENDER[key];
    if (!Number.isSafeInteger(raw) || (raw as number) < RENDER_SIZE_RANGE.min || (raw as number) > RENDER_SIZE_RANGE.max) {
      throw new SceneError(`The render ${key} must be a whole number of pixels from ${RENDER_SIZE_RANGE.min} to ${RENDER_SIZE_RANGE.max}.`);
    }
    return raw as number;
  };
  const flag = (key: "shadows" | "antialias") => {
    const raw = item[key] ?? DEFAULT_RENDER[key];
    if (typeof raw !== "boolean") throw new SceneError(`The render setting ${key} must be true or false.`);
    return raw;
  };
  return { width: size("width"), height: size("height"), shadows: flag("shadows"), antialias: flag("antialias"), extra: extraOf(item, ["width", "height", "shadows", "antialias"]) };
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
