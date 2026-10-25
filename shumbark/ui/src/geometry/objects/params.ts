/** Creation parameters of parametric objects: typed, bounded, with Max-like labels and defaults. */

export type ParamType = "length" | "integer" | "boolean";
export type ParamValue = number | boolean;
export type ParamValues = Readonly<Record<string, ParamValue>>;

export interface ParamSpec {
  readonly key: string;
  readonly label: string;
  readonly type: ParamType;
  readonly default: ParamValue;
  readonly min?: number;
  readonly max?: number;
}

export class ParamError extends Error {}

const LENGTH_LIMIT = 1e7;

export const length = (key: string, label: string, value: number, signed = false): ParamSpec =>
  ({ key, label, type: "length", default: value, min: signed ? -LENGTH_LIMIT : 0, max: LENGTH_LIMIT });
export const count = (key: string, label: string, value: number, min: number, max: number): ParamSpec =>
  ({ key, label, type: "integer", default: value, min, max });
export const flag = (key: string, label: string, value: boolean): ParamSpec =>
  ({ key, label, type: "boolean", default: value });

/** Clamp and round a value to what the spec admits; non-finite numbers become the default. */
export function fitParam(spec: ParamSpec, value: unknown): ParamValue {
  if (spec.type === "boolean") return typeof value === "boolean" ? value : Boolean(spec.default);
  if (typeof value !== "number" || !Number.isFinite(value)) return spec.default;
  const rounded = spec.type === "integer" ? Math.round(value) : value;
  return Math.min(spec.max ?? Infinity, Math.max(spec.min ?? -Infinity, rounded));
}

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
