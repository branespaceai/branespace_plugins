/**
 * The table of everything a change set can name: every kind and parameter, with its range and default. It is made
 * from the tables the Studio checks values with, at build time, so what the skill tells an agent cannot drift.
 */
import { VERSION } from "../app/version";
import { CAMERA_PARAMS, DUMMY_PARAMS, LIGHT_KINDS, LIGHT_PARAMS } from "../document/lights";
import { MATERIAL_PARAMS } from "../document/materials";
import { MATERIAL_PRESETS } from "../document/presets";
import {
  BOUNCES_RANGE, DEFAULT_FOG, DEFAULT_RENDER, DEFAULT_SKY, EV_RANGE, EVERY_NTH_RANGE, EXPOSURE_RANGE, F_STOP_RANGE, FOG_RANGE, FOG_TYPES, GLARE_RANGE, NOISE_THRESHOLD_RANGE, OCCLUSION_RADIUS_RANGE,
  OCCLUSION_STRENGTH_RANGE, RENDER_SIZE_RANGE, RENDERERS, SAMPLES_RANGE, SHADOW_QUALITIES, SKY_LIGHT_RANGE, TIME_LIMIT_RANGE, TIME_OUTPUTS, TONE_MAPPINGS,
} from "../document/scene";
import { MODIFIER_KINDS, MODIFIERS } from "../geometry/modifiers/registry";
import { defaults, type ParamSpec } from "../geometry/objects/params";
import { buildPrimitive, PRIMITIVE_KINDS, PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { SHAPE_KINDS, SHAPE_PARAMS, SHAPES } from "../geometry/shapes/parametric";
import { meshBounds } from "../geometry/mesh/polymesh";
import { COORDINATE_LIMIT, SCALE_RANGE } from "../document/nodes";
import { INTERACTIVE_MODIFIERS } from "./format";
import { ROTATION_LIMIT } from "./operations";

type Range = { readonly min: number; readonly max: number };

const number = (value: number) => String(Number(value.toPrecision(8)));
const range = (spec: Range) => `${number(spec.min)} to ${number(spec.max)}`;

function limits(spec: ParamSpec): string {
  if (spec.options) return spec.options.map(([value]) => value).join(", ");
  if (spec.type === "boolean") return "true, false";
  if (spec.type === "color") return "#rrggbb";
  if (spec.type === "string") return `text, up to ${spec.max ?? 1000} characters`;
  return spec.min === undefined || spec.max === undefined ? "" : range({ min: spec.min, max: spec.max });
}

const row = (cells: readonly string[]) => `| ${cells.join(" | ")} |`;
const HEAD = [row(["key", "type", "default", "values"]), row(["---", "---", "---", "---"])];
const specRows = (specs: readonly ParamSpec[]) => specs.map((spec) => row([spec.key, spec.type, String(typeof spec.default === "number" ? number(spec.default) : spec.default), limits(spec)]));
const table = (title: string, specs: readonly ParamSpec[]) => [`### ${title}`, "", ...HEAD, ...specRows(specs), ""];
const plainRows = (rows: readonly (readonly [string, string, unknown, string])[]) => [...HEAD, ...rows.map(([key, type, value, values]) => row([key, type, String(value), values]))];

/** Where a primitive's pivot lies, which is where `position` puts it: worked out from the object itself. */
function pivotNote(kind: PrimitiveKind): string {
  const { min, max } = meshBounds(buildPrimitive(kind, defaults(PRIMITIVES[kind].params)));
  return Math.abs(min[2]) < 1e-6 && max[2] > 0 ? "its base at the position" : Math.abs(min[2] + max[2]) < 1e-6 ? "centred on the position" : "its pivot inside it";
}

type SpecValue = { readonly key: string; readonly type: string; readonly default: unknown; readonly min?: number; readonly max?: number; readonly options?: readonly string[] };
const specValue = (spec: ParamSpec): SpecValue => ({
  key: spec.key, type: spec.type, default: spec.default,
  ...(spec.min === undefined ? {} : { min: spec.min }), ...(spec.max === undefined ? {} : { max: spec.max }),
  ...(spec.options ? { options: spec.options.map(([value]) => value) } : {}),
});

/**
 * What the scene tool (`agent_tools/`) checks a new scene against: the kinds a change set can create on an empty
 * scene, with every parameter's type, range and default, the material presets, the modifiers that fit a primitive,
 * and the limits operations.ts enforces. Written next to the tool at build time from the same tables as the skill.
 */
export function toolVocabulary() {
  const specs = (list: readonly ParamSpec[]) => list.map(specValue);
  return {
    release: VERSION,
    objects: Object.fromEntries(PRIMITIVE_KINDS.map((kind) => [kind, { label: PRIMITIVES[kind].label, base: pivotNote(kind) === "its base at the position", params: specs(PRIMITIVES[kind].params) }])),
    lights: Object.fromEntries(LIGHT_KINDS.map((kind) => [kind, { params: specs(LIGHT_PARAMS[kind]) }])),
    camera: { params: specs(CAMERA_PARAMS) },
    aimable: ["spot", "directional", "area", "camera"],
    modifiers: Object.fromEntries(MODIFIER_KINDS.filter((kind) => !INTERACTIVE_MODIFIERS.includes(kind) && !MODIFIERS[kind].shapesOnly)
      .map((kind) => [kind, { label: MODIFIERS[kind].label, params: specs(MODIFIERS[kind].params) }])),
    material: { params: specs(MATERIAL_PARAMS), presets: MATERIAL_PRESETS.map((preset) => preset.name) },
    environment: {
      sky: ["zenith", "horizon", "ground", "light"], sky_light: SKY_LIGHT_RANGE, fog: ["type", "color", "near", "far"], fog_types: [...FOG_TYPES], fog_range: FOG_RANGE,
      fog_defaults: { type: DEFAULT_FOG.type, color: `#${DEFAULT_FOG.color.toString(16).padStart(6, "0")}`, near: DEFAULT_FOG.near, far: DEFAULT_FOG.far },
    },
    limits: { coordinate: COORDINATE_LIMIT, rotation: ROTATION_LIMIT, scale: SCALE_RANGE, name: 120, symbol: 64 },
  };
}

/** The Markdown of the skill's parameters.md. */
export function parameterTable(): string {
  const r = DEFAULT_RENDER;
  const out = [
    "# Shumbark Studio 3D: what a change set can name", "",
    `Generated from Release ${VERSION}. Lengths are in scene units, angles in degrees.`,
    "Keys are written as here. A parameter left out of `create` takes the default.", "",
    "## Objects (`create` and `set`)", "",
    ...PRIMITIVE_KINDS.flatMap((kind) => table(`node: "${kind}" (${PRIMITIVES[kind].label}), ${pivotNote(kind)}`, PRIMITIVES[kind].params)),
    ...SHAPE_KINDS.flatMap((kind) => table(`node: "${kind}" (${SHAPES[kind].label})`, SHAPES[kind].params)),
    ...table("node: \"spline\"; give `points`, and `closed` and `smooth` if wanted", SHAPE_PARAMS),
    ...LIGHT_KINDS.flatMap((kind) => table(`node: "${kind}"${kind === "spot" || kind === "directional" || kind === "area" ? "; `aim` makes it look at a point" : ""}`, LIGHT_PARAMS[kind])),
    ...table("node: \"camera\"; `aim` makes it look at a point", CAMERA_PARAMS),
    ...table("node: \"dummy\"", DUMMY_PARAMS),
    "## Modifiers (`modifier.add` and `modifier.set`)", "",
    ...MODIFIER_KINDS.filter((kind) => !INTERACTIVE_MODIFIERS.includes(kind)).flatMap((kind) => table(`kind: "${kind}" (${MODIFIERS[kind].label})${MODIFIERS[kind].shapesOnly ? "; on shapes and splines only" : ""}`, MODIFIERS[kind].params)),
    "## Materials (`material.new` and `material.set`)", "",
    "Presets, with what each sets; the rest stay at the defaults below. Parameters given with a preset go over it.", "",
    ...MATERIAL_PRESETS.map((preset) => `- ${preset.name}: ${Object.entries(preset.params).map(([key, value]) => `${key} ${String(value)}`).join(", ")}${Object.keys(preset.maps ?? {}).length ? `; maps on ${Object.keys(preset.maps!).join(", ")}` : ""}`), "",
    ...HEAD, ...specRows(MATERIAL_PARAMS), "",
    "## Render Setup (`render`, under `settings`)", "",
    ...plainRows([
      ["width, height", "integer", `${r.width}, ${r.height}`, range(RENDER_SIZE_RANGE)], ["shadows", "boolean", r.shadows, "true, false"], ["antialias", "boolean", r.antialias, "true, false"],
      ["transparent", "boolean", r.transparent, "true, false"], ["tone_mapping", "choice", r.toneMapping, TONE_MAPPINGS.join(", ")], ["exposure", "number (stops)", r.exposure, range(EXPOSURE_RANGE)],
      ["physical_camera", "boolean", r.physicalCamera, "true, false"], ["ev", "number", r.ev, range(EV_RANGE)], ["ambient_occlusion", "boolean", r.occlusion, "true, false"],
      ["ao_radius", "length, or null to let the render choose", "", range(OCCLUSION_RADIUS_RANGE)], ["ao_strength", "number (per cent)", r.occlusionStrength, range(OCCLUSION_STRENGTH_RANGE)],
      ["shadow_quality", "number", r.shadowQuality, SHADOW_QUALITIES.join(", ")], ["renderer", "choice", r.renderer, RENDERERS.join(", ")], ["samples", "integer", r.samples, range(SAMPLES_RANGE)],
      ["time_limit", "number (seconds, 0 for none)", r.timeLimit, range(TIME_LIMIT_RANGE)], ["bounces", "integer", r.bounces, range(BOUNCES_RANGE)], ["noise_threshold", "number", r.noiseThreshold, range(NOISE_THRESHOLD_RANGE)],
      ["glare", "number (per cent)", r.glare, range(GLARE_RANGE)], ["denoise", "boolean", r.denoise, "true, false"], ["depth_of_field", "boolean", r.depthOfField, "true, false"], ["f_stop", "number", r.fStop, range(F_STOP_RANGE)],
      ["time_output", "choice", r.timeOutput, TIME_OUTPUTS.join(", ")], ["range_start, range_end", "integer (frames)", `${r.rangeStart}, ${r.rangeEnd}`, "the range must not end before it starts"], ["every_nth", "integer", r.everyNth, range(EVERY_NTH_RANGE)],
    ]), "",
    "## Environment (`environment`)", "",
    ...plainRows([
      ["background, ambient", "color", "#000000", "#rrggbb"],
      ["sky.zenith, sky.horizon, sky.ground", "color", [DEFAULT_SKY.zenith, DEFAULT_SKY.horizon, DEFAULT_SKY.ground].map((value) => `#${value.toString(16).padStart(6, "0")}`).join(", "), "#rrggbb"],
      ["sky.light", "number (per cent)", DEFAULT_SKY.light, range(SKY_LIGHT_RANGE)], ["fog.type", "choice", DEFAULT_FOG.type, FOG_TYPES.join(", ")], ["fog.color", "color", `#${DEFAULT_FOG.color.toString(16).padStart(6, "0")}`, "#rrggbb"],
      ["fog.near, fog.far", "length", `${DEFAULT_FOG.near}, ${DEFAULT_FOG.far}`, `${range(FOG_RANGE)}; far beyond near`],
    ]), "",
    "`sky` or `fog` set to null takes it away. What is left out stays as it is.", "",
  ];
  return out.join("\n");
}
