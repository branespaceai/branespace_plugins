/**
 * Materials: one physically based model edited with the classic Standard controls (Diffuse, Specular Level,
 * Glossiness, Self-Illumination, Opacity) plus Metalness. The scene keeps a library; objects name a material.
 */
import { amount, color, hex, num, readParams, ParamError, type ParamSpec, type ParamValues } from "../geometry/objects/params";

export interface Material {
  /** Unique in the scene: mat1, mat2, ... */
  readonly id: string;
  readonly name: string;
  readonly params: ParamValues;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

export const MATERIAL_PARAMS: readonly ParamSpec[] = [
  color("diffuse", "Diffuse", "#969696"),
  amount("specular_level", "Specular Level", 30, 0, 100),
  amount("glossiness", "Glossiness", 30, 0, 100),
  amount("self_illumination", "Self-Illumination", 0, 0, 100),
  amount("opacity", "Opacity", 100, 0, 100),
  amount("metalness", "Metalness", 0, 0, 100),
];
export const MAX_MATERIALS = 10000;

export class MaterialError extends Error {}

const ID = /^[A-Za-z0-9_-]{1,40}$/;
const KNOWN = new Set(["id", "name", "params"]);

export function materialFromJson(value: unknown): Material {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new MaterialError("A material is malformed.");
  const item = value as Record<string, unknown>;
  if (typeof item.id !== "string" || !ID.test(item.id)) throw new MaterialError("A material has no valid id.");
  const name = typeof item.name === "string" ? item.name : "";
  if (name.trim() === "" || name.length > 120 || /[\u0000-\u001f\u007f]/.test(name)) throw new MaterialError(`Material ${item.id} has an invalid name.`);
  const stored = item.params === undefined ? {} : item.params;
  if (stored === null || typeof stored !== "object" || Array.isArray(stored)) throw new MaterialError(`Material ${name} has malformed parameters.`);
  let read;
  try {
    read = readParams(MATERIAL_PARAMS, stored as Record<string, unknown>);
  } catch (error) {
    throw new MaterialError(`${name}: ${error instanceof ParamError ? error.message : "invalid parameters."}`);
  }
  return { id: item.id, name, params: read.params, extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))) };
}

export function materialToJson(material: Material): Record<string, unknown> {
  return { ...material.extra, id: material.id, name: material.name, params: { ...material.extraParams, ...material.params } };
}

export function nextMaterialId(materials: readonly Pick<Material, "id">[]): string {
  let highest = 0;
  for (const material of materials) {
    const match = /^mat(\d+)$/.exec(material.id);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `mat${highest + 1}`;
}

/** The next free "Material #n" name among `names`. */
export function nextMaterialName(names: readonly string[]): string {
  let highest = 0;
  for (const name of names) {
    const match = /^Material #(\d+)$/.exec(name);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `Material #${highest + 1}`;
}

/** The physically based values both renderers use. */
export interface Physical {
  readonly color: number;
  readonly roughness: number;
  readonly metalness: number;
  readonly specularIntensity: number;
  /** Self-illumination as a share of the diffuse colour, 0 to 1. */
  readonly emissive: number;
  readonly opacity: number;
}

export function physical(params: ParamValues): Physical {
  return {
    color: hex(params, "diffuse"),
    // Glossy surfaces have low roughness; fully rough surfaces never look metallic-sharp.
    roughness: Math.min(1, Math.max(0.03, 1 - num(params, "glossiness") / 100)),
    metalness: num(params, "metalness") / 100,
    specularIntensity: num(params, "specular_level") / 100,
    emissive: num(params, "self_illumination") / 100,
    opacity: num(params, "opacity") / 100,
  };
}
