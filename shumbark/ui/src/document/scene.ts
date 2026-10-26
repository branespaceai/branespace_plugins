/** The scene document stored in a .shumbark file's SCNE chunk (UTF-8 JSON, Z-up like 3ds Max). */
import type { PolyMesh } from "../geometry/mesh/polymesh";
import { MAX_NODES, NodeError, nodeFromJson, nodeToJson, type SceneNode } from "./nodes";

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
const KNOWN_KEYS = new Set(["format", "version", "name", "units", "grid", "nodes"]);

export interface GridSettings {
  /** Distance between minor grid lines, in scene units. */
  readonly spacing: number;
  /** Every n-th line is a major line. */
  readonly majorEvery: number;
}

export interface Scene {
  readonly name: string;
  readonly units: Units;
  readonly grid: GridSettings;
  /** Objects in creation order; kinds from a newer release are kept verbatim as foreign nodes. */
  readonly nodes: readonly SceneNode[];
  /** Top-level fields from a newer release, written back unchanged. */
  readonly extra: Readonly<Record<string, unknown>>;
}

export class SceneError extends Error {}

export function newScene(): Scene {
  return { name: "Untitled", units: "generic", grid: { spacing: 10, majorEvery: 10 }, nodes: [], extra: {} };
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
  };
}

/** Read a scene; `meshes` holds the file's MESH records by key. */
export function sceneFromJson(value: unknown, meshes: ReadonlyMap<string, PolyMesh> = new Map()): Scene {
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
  const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN_KEYS.has(key)));
  const scene: Scene = {
    name: item.name as string,
    units: item.units as Units,
    grid: { spacing: grid.spacing as number, majorEvery: grid.major_every as number },
    nodes,
    extra,
  };
  validateSettings(scene);
  return scene;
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
