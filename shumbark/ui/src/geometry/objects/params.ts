/** Parameters of objects and modifiers: typed, bounded, with Max-like labels and defaults. */

/**
 * Lengths are in scene units, angles in degrees, numbers unitless; a choice stores one of its option values, a
 * colour "#rrggbb", and a string any text of at most `max` characters without control characters but line breaks.
 */
export type ParamType = "length" | "integer" | "boolean" | "angle" | "number" | "choice" | "color" | "string";
export type ParamValue = number | boolean | string;
export type ParamValues = Readonly<Record<string, ParamValue>>;

export interface ParamSpec {
  readonly key: string;
  readonly label: string;
  readonly type: ParamType;
  readonly default: ParamValue;
  readonly min?: number;
  readonly max?: number;
  /** For numbers: the change per pixel a spinner drag makes, where a share of the range would be too coarse. */
  readonly step?: number;
  /** For choices: each option's stored value and its label. */
  readonly options?: readonly (readonly [value: string, label: string])[];
}

export class ParamError extends Error {}

const LENGTH_LIMIT = 1e7;
const ANGLE_LIMIT = 36000;

export const length = (key: string, label: string, value: number, signed = false): ParamSpec =>
  ({ key, label, type: "length", default: value, min: signed ? -LENGTH_LIMIT : 0, max: LENGTH_LIMIT });
export const count = (key: string, label: string, value: number, min: number, max: number): ParamSpec =>
  ({ key, label, type: "integer", default: value, min, max });
export const flag = (key: string, label: string, value: boolean): ParamSpec =>
  ({ key, label, type: "boolean", default: value });
export const angle = (key: string, label: string, value: number): ParamSpec =>
  ({ key, label, type: "angle", default: value, min: -ANGLE_LIMIT, max: ANGLE_LIMIT });
export const amount = (key: string, label: string, value: number, min: number, max: number): ParamSpec =>
  ({ key, label, type: "number", default: value, min, max });
export const choice = (key: string, label: string, options: readonly (readonly [string, string])[], value: string): ParamSpec =>
  ({ key, label, type: "choice", default: value, options });
export const color = (key: string, label: string, value: string): ParamSpec => ({ key, label, type: "color", default: value });
const HEX = /^#[0-9a-f]{6}$/;

/** Clamp and round a value to what the spec admits; non-finite numbers become the default. */
export function fitParam(spec: ParamSpec, value: unknown): ParamValue {
  if (spec.type === "boolean") return typeof value === "boolean" ? value : Boolean(spec.default);
  if (spec.type === "choice") return spec.options?.some(([option]) => option === value) ? (value as string) : spec.default;
  if (spec.type === "color") return typeof value === "string" && HEX.test(value) ? value : spec.default;
  if (spec.type === "string") {
    return typeof value === "string" && [...value].length <= (spec.max ?? 1000) && !/[\u0000-\u0009\u000b-\u001f\u007f]/.test(value) ? value : spec.default;
  }
  if (typeof value !== "number" || !Number.isFinite(value)) return spec.default;
  const rounded = spec.type === "integer" ? Math.round(value) : value;
  return Math.min(spec.max ?? Infinity, Math.max(spec.min ?? -Infinity, rounded));
}

/** Text as a string parameter keeps it: tabs and other control characters (line breaks aside) as spaces, and no more
 * than its `max` characters; what is typed or pasted is cleaned this way before it is stored. */
export const cleanText = (spec: ParamSpec, value: string): string =>
  [...value.replace(/\r\n?/g, "\n").replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, " ")].slice(0, spec.max ?? 1000).join("");

/** Strictly read stored parameters: known keys must be valid, missing ones take defaults, unknown keys are returned apart. */
export function readParams(specs: readonly ParamSpec[], stored: Readonly<Record<string, unknown>>): { params: ParamValues; extra: Record<string, unknown> } {
  const params: Record<string, ParamValue> = {};
  for (const spec of specs) {
    const value = stored[spec.key];
    if (value === undefined) { params[spec.key] = spec.default; continue; }
    const fitted = fitParam(spec, value);
    if (fitted !== value) throw new ParamError(`The parameter ${spec.key} is out of range.`);
    params[spec.key] = fitted;
  }
  const known = new Set(specs.map((spec) => spec.key));
  const extra = Object.fromEntries(Object.entries(stored).filter(([key]) => !known.has(key)));
  return { params, extra };
}

export const defaults = (specs: readonly ParamSpec[]): ParamValues =>
  Object.fromEntries(specs.map((spec) => [spec.key, spec.default]));

export const num = (params: ParamValues, key: string): number => {
  const value = params[key];
  return typeof value === "number" ? value : 0;
};
export const bool = (params: ParamValues, key: string): boolean => params[key] === true;
/** A colour parameter as 0xRRGGBB. */
export const hex = (params: ParamValues, key: string): number => {
  const value = params[key];
  return typeof value === "string" && HEX.test(value) ? Number.parseInt(value.slice(1), 16) : 0;
};
export const text = (params: ParamValues, key: string): string => {
  const value = params[key];
  return typeof value === "string" ? value : "";
};
