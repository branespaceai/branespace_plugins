/** Lights and cameras: their kinds and parameters, with the classic names and defaults. Both look along local -Z. */
import { amount, choice, color, count, flag, length, num, type ParamSpec, type ParamValues } from "../geometry/objects/params";

export const LIGHT_KINDS = ["omni", "spot", "directional"] as const;
export type LightKind = (typeof LIGHT_KINDS)[number];

export const LIGHT_LABELS: Readonly<Record<LightKind, string>> = { omni: "Omni", spot: "Free Spot", directional: "Free Direct" };
/** Name prefixes for new lights: Omni001, FSpot001, FDirect001. */
export const LIGHT_PREFIXES: Readonly<Record<LightKind, string>> = { omni: "Omni", spot: "FSpot", directional: "FDirect" };
/** How light kinds are stored in a scene file. */
export const LIGHT_FILE_KINDS: Readonly<Record<LightKind, string>> = { omni: "omni_light", spot: "spot_light", directional: "directional_light" };

/** A light that is off gives no light; hidden lights still shine, as in the classic modeller. */
const shared: readonly ParamSpec[] = [
  flag("on", "On", true), color("color", "Color", "#ffffff"), amount("multiplier", "Multiplier", 1, 0, 100), flag("shadows", "Cast Shadows", false),
];

/** Omni and spot lights can fade beyond Decay Start, with the distance or with its square; before it they shine at full strength. */
export const DECAY_TYPES = [["none", "None"], ["inverse", "Inverse"], ["inverse_square", "Inverse Square"]] as const;
const decay: readonly ParamSpec[] = [choice("decay", "Decay", DECAY_TYPES, "none"), { ...length("decay_start", "Decay Start", 40), min: 1e-3 }];
/** Renders draw shadows from a map this many pixels a side, softened across Sample Range map pixels, as the classic shadow maps were. */
const shadow: readonly ParamSpec[] = [count("shadow_map_size", "Shadow Map Size", 2048, 128, 8192), amount("sample_range", "Sample Range", 4, 0, 50)];

/** A spot light's hotspot stays at least this many degrees inside its falloff. */
const SPOT_GAP = 0.5;
const cone: readonly ParamSpec[] = [amount("hotspot", "Hotspot (degrees)", 43, 0.5, 180 - 2 * SPOT_GAP), amount("falloff", "Falloff (degrees)", 45, 0.5 + SPOT_GAP, 180 - SPOT_GAP)];

/** Parameters under a rollout title, as the Command Panel shows them. */
export interface ParamGroup {
  readonly title: string;
  readonly specs: readonly ParamSpec[];
}
const general = { title: "General Parameters", specs: shared };
const attenuation = { title: "Attenuation", specs: decay };
const shadowGroup = { title: "Shadow Parameters", specs: shadow };
export const LIGHT_GROUPS: Readonly<Record<LightKind, readonly ParamGroup[]>> = {
  omni: [general, attenuation, shadowGroup],
  spot: [general, { title: "Spotlight Parameters", specs: cone }, attenuation, shadowGroup],
  directional: [general, shadowGroup],
};
export const LIGHT_PARAMS: Readonly<Record<LightKind, readonly ParamSpec[]>> = {
  omni: LIGHT_GROUPS.omni.flatMap((group) => group.specs),
  spot: LIGHT_GROUPS.spot.flatMap((group) => group.specs),
  directional: LIGHT_GROUPS.directional.flatMap((group) => group.specs),
};

/** After `changed` was set, moves the other cone angle so the hotspot stays inside the falloff, as the classic spot light does. */
export function keepSpotCone(params: ParamValues, changed: string): ParamValues {
  const hotspot = num(params, "hotspot"), falloff = num(params, "falloff");
  if (hotspot <= falloff - SPOT_GAP) return params;
  return changed === "falloff" ? { ...params, hotspot: falloff - SPOT_GAP } : { ...params, falloff: hotspot + SPOT_GAP };
}

export const CAMERA_KIND = "camera";
export const CAMERA_PREFIX = "Camera";
/** The field of view is horizontal, as in the classic modeller, so it holds for any viewport or output shape. */
export const CAMERA_PARAMS: readonly ParamSpec[] = [
  amount("fov", "FOV (degrees)", 45, 1, 175), { ...length("target_distance", "Target Distance", 160), min: 1e-3 },
];

export const isLightKind = (value: string): value is LightKind => (LIGHT_KINDS as readonly string[]).includes(value);

/** What a click places: a light of some kind or a free camera. */
export type PlaceKind = LightKind | typeof CAMERA_KIND;
export const isPlaceKind = (value: string): value is PlaceKind => value === CAMERA_KIND || isLightKind(value);
export const placeSpecs = (kind: PlaceKind): readonly ParamSpec[] => (kind === CAMERA_KIND ? CAMERA_PARAMS : LIGHT_PARAMS[kind]);
/** The rollouts of what a click places. */
export const placeGroups = (kind: PlaceKind): readonly ParamGroup[] => (kind === CAMERA_KIND ? [{ title: "Parameters", specs: CAMERA_PARAMS }] : LIGHT_GROUPS[kind]);
export const placeLabel = (kind: PlaceKind): string => (kind === CAMERA_KIND ? "Free Camera" : LIGHT_LABELS[kind]);
export const placePrefix = (kind: PlaceKind): string => (kind === CAMERA_KIND ? CAMERA_PREFIX : LIGHT_PREFIXES[kind]);
