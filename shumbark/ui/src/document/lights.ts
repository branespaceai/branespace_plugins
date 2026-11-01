/**
 * Lights, cameras and dummies: their kinds and parameters, with the classic names and defaults; space warps and
 * particle systems are placed by a click like them (their kinds live in geometry/particles). Lights and cameras
 * look along local -Z; a dummy is a box for other objects to hang from. Group heads are named here too.
 */
import { amount, angle, choice, color, count, flag, length, num, text, type ParamSpec, type ParamValues } from "../geometry/objects/params";
import { isParticleKind, PARTICLE_TYPES, particleParams, type ParticleKind } from "../geometry/particles/systems";
import { isWarpKind, WARP_TYPES, type WarpKind } from "../geometry/particles/warps";

export const LIGHT_KINDS = ["omni", "spot", "directional", "area", "sun"] as const;
export type LightKind = (typeof LIGHT_KINDS)[number];

export const LIGHT_LABELS: Readonly<Record<LightKind, string>> = { omni: "Omni", spot: "Free Spot", directional: "Free Direct", area: "Free Area", sun: "Daylight" };
/** Name prefixes for new lights: Omni001, FSpot001, FDirect001, FArea001, Daylight001. */
export const LIGHT_PREFIXES: Readonly<Record<LightKind, string>> = { omni: "Omni", spot: "FSpot", directional: "FDirect", area: "FArea", sun: "Daylight" };
/** How light kinds are stored in a scene file. */
export const LIGHT_FILE_KINDS: Readonly<Record<LightKind, string>> = {
  omni: "omni_light", spot: "spot_light", directional: "directional_light", area: "area_light", sun: "daylight",
};

/**
 * A light that is off gives no light; hidden lights still shine, as in the classic modeller. Kelvin tints the
 * colour by a colour temperature: 6500 K leaves it as it is, lower is warmer and higher bluer. Units say how its
 * strength is given: by the classic Multiplier, or as Intensity in real units, candela (the light of its
 * brightest direction) or lumens (all the light it gives), and lux for a direct light (the light on a surface
 * facing it), which the Multiplier then dims. A light in real units falls off with the square of the distance in
 * metres, as a real one does, whatever its Decay, and a camera exposure (EV) shows it as a camera would.
 */
const UNIT_CHOICES = [["multiplier", "Multiplier"], ["candela", "Candela"], ["lumens", "Lumens"]] as const;
const DIRECT_UNIT_CHOICES = [["multiplier", "Multiplier"], ["lux", "Lux"]] as const;
export const INTENSITY_LIMIT = 1e7;
const sharedOf = (units: readonly (readonly [string, string])[]): readonly ParamSpec[] => [
  flag("on", "On", true), color("color", "Color", "#ffffff"), amount("kelvin", "Kelvin", 6500, 1667, 25000), choice("units", "Units", units, "multiplier"),
  { ...amount("intensity", "Intensity", 1000, 0, INTENSITY_LIMIT), step: 10 }, amount("multiplier", "Multiplier", 1, 0, 100), flag("shadows", "Cast Shadows", false),
];
const shared = sharedOf(UNIT_CHOICES);

/** Omni and spot lights can fade beyond Decay Start, with the distance or with its square; before it they shine at full strength. */
export const DECAY_TYPES = [["none", "None"], ["inverse", "Inverse"], ["inverse_square", "Inverse Square"]] as const;
const decay: readonly ParamSpec[] = [choice("decay", "Decay", DECAY_TYPES, "none"), { ...length("decay_start", "Decay Start", 40), min: 1e-3 }];
/** Renders draw shadows from a map this many pixels a side, softened across Sample Range map pixels, as the classic shadow maps were. */
const shadow: readonly ParamSpec[] = [count("shadow_map_size", "Shadow Map Size", 2048, 128, 8192), amount("sample_range", "Sample Range", 4, 0, 50)];
/**
 * How large a light is to the Path Tracer, whose shadows soften with it: an omni or spot light shines from a ball of
 * Light Radius, a direct light from directions spread across this many degrees, as the sun's half a degree. 0 is sharp.
 */
const ball = length("light_radius", "Light Radius", 0);
const spread = amount("spread", "Spread (degrees)", 0, 0, 20);

/** A spot light's hotspot stays at least this many degrees inside its falloff. */
const SPOT_GAP = 0.5;
const cone: readonly ParamSpec[] = [amount("hotspot", "Hotspot (degrees)", 43, 0.5, 180 - 2 * SPOT_GAP), amount("falloff", "Falloff (degrees)", 45, 0.5 + SPOT_GAP, 180 - SPOT_GAP)];
/**
 * An area light shines from one side of its Width by Length panel, its local -Z side, as a lit panel does. It
 * gives as much light as an Inverse Square light lighting a white surface fully at Decay Start, so a larger
 * panel softens its shadows without giving more light, and its light falls off with distance as a panel's does.
 * Show in Renders draws the panel's glowing face where a render sees it. Decay Start begins as far as a click
 * places a light from the grid (ten squares), so a new area light lights what is below it fully.
 */
const panel: readonly ParamSpec[] = [
  { ...length("width", "Width", 40), min: 1e-3 }, { ...length("length", "Length", 40), min: 1e-3 }, { ...decay[1]!, default: 100 },
  flag("visible", "Show in Renders", true),
];

/**
 * Daylight: the sun and the clear sky round it in real units (the sun in lux, the sky in candela per square
 * metre), the sun placed by a latitude, a day and a solar time, or by azimuth and altitude (degrees clockwise from
 * north, and up from the horizon); north lies along +Y turned by North Direction. Its Sky lights the scene and
 * shows behind the objects in place of the environment's background or sky, unless the environment shows an HDRI.
 */
const sunGeneral: readonly ParamSpec[] = [flag("on", "On", true), amount("multiplier", "Multiplier", 1, 0, 100), flag("shadows", "Cast Shadows", true)];
const sunPlace: readonly ParamSpec[] = [
  choice("position", "Position", [["date_time", "Date and Time"], ["manual", "Manual"]], "date_time"), count("month", "Month", 6, 1, 12),
  count("day", "Day", 21, 1, 31), amount("hour", "Hour (solar time)", 12, 0, 24), amount("latitude", "Latitude", 45, -90, 90), angle("north", "North Direction", 0),
];
const sunManual: readonly ParamSpec[] = [amount("azimuth", "Azimuth", 180, 0, 360), amount("altitude", "Altitude", 45, -10, 90)];
const sunSky: readonly ParamSpec[] = [amount("turbidity", "Turbidity", 3, 1.7, 10), flag("sky", "Sky", true), amount("sky_multiplier", "Sky Multiplier", 1, 0, 100)];

/** Parameters under a rollout title, as the Command Panel shows them. */
export interface ParamGroup {
  readonly title: string;
  readonly specs: readonly ParamSpec[];
}
const general = { title: "General Parameters", specs: shared };
const generalDirect = { title: "General Parameters", specs: sharedOf(DIRECT_UNIT_CHOICES) };
const attenuation = { title: "Attenuation", specs: decay };
const shadowGroup = (size: ParamSpec) => ({ title: "Shadow Parameters", specs: [...shadow, size] });
export const LIGHT_GROUPS: Readonly<Record<LightKind, readonly ParamGroup[]>> = {
  omni: [general, attenuation, shadowGroup(ball)],
  spot: [general, { title: "Spotlight Parameters", specs: cone }, attenuation, shadowGroup(ball)],
  directional: [generalDirect, shadowGroup(spread)],
  area: [general, { title: "Area Light Parameters", specs: panel }, { title: "Shadow Parameters", specs: shadow }],
  sun: [
    { title: "General Parameters", specs: sunGeneral }, { title: "Sun Position", specs: sunPlace }, { title: "Manual Position", specs: sunManual },
    { title: "Sky", specs: sunSky }, { title: "Shadow Parameters", specs: shadow },
  ],
};
export const LIGHT_PARAMS: Readonly<Record<LightKind, readonly ParamSpec[]>> = {
  omni: LIGHT_GROUPS.omni.flatMap((group) => group.specs),
  spot: LIGHT_GROUPS.spot.flatMap((group) => group.specs),
  directional: LIGHT_GROUPS.directional.flatMap((group) => group.specs),
  area: LIGHT_GROUPS.area.flatMap((group) => group.specs),
  sun: LIGHT_GROUPS.sun.flatMap((group) => group.specs),
};

/** Whether a light's strength is in real units: candela, lumens or lux. */
export const inRealUnits = (params: ParamValues): boolean => ["candela", "lumens", "lux"].includes(text(params, "units"));

/**
 * Lumens a light gives for each candela of its brightest direction: the solid angle its light fills. An omni
 * light's is all round (4π), a spot light's its cone, fading across the falloff as its light does, an area
 * light's panel π (it shines from one side, less towards its edge), and a light profile's its own.
 */
export function lumensPerCandela(kind: LightKind, params: ParamValues, profileFlux?: number): number {
  if (profileFlux !== undefined && (kind === "omni" || kind === "spot")) return profileFlux;
  if (kind === "area") return Math.PI;
  if (kind !== "spot") return 4 * Math.PI;
  const half = (key: string) => Math.cos((num(params, key) * Math.PI) / 360);
  return 2 * Math.PI * (1 - (half("falloff") + Math.max(half("hotspot"), half("falloff"))) / 2);
}

/** An Intensity as stored: within its range, to six figures. */
export const fitIntensity = (value: number): number => Math.min(INTENSITY_LIMIT, Math.max(0, Number(value.toPrecision(6))));

/** After `changed` was set: a change between candela and lumens keeps the light as bright, its Intensity converted. */
export function keepLightUnits(kind: LightKind, before: ParamValues, params: ParamValues, changed: string, profileFlux?: number): ParamValues {
  if (changed !== "units") return params;
  const from = text(before, "units"), to = text(params, "units"), factor = lumensPerCandela(kind, params, profileFlux);
  if (from === "candela" && to === "lumens") return { ...params, intensity: fitIntensity(num(params, "intensity") * factor) };
  if (from === "lumens" && to === "candela") return { ...params, intensity: fitIntensity(num(params, "intensity") / factor) };
  return params;
}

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
/** A target camera sees out to its target, so it shows no Target Distance of its own. */
export const TARGET_CAMERA_PARAMS: readonly ParamSpec[] = CAMERA_PARAMS.filter((spec) => spec.key !== "target_distance");

export const BONE_KIND = "bone";
export const BONE_PREFIX = "Bone";
/** A bone's fin is Width across; Length is how far the last bone of a chain reaches, which has no bone after it. */
export const BONE_PARAMS: readonly ParamSpec[] = [{ ...length("length", "Length", 10), min: 1e-3 }, { ...length("width", "Width", 4), min: 1e-3 }];

export const DUMMY_KIND = "dummy";
/** A dummy's box is as wide as its Size every way, round its pivot. */
export const DUMMY_PARAMS: readonly ParamSpec[] = [{ ...length("size", "Size", 20), min: 1e-3 }];
export const GROUP_KIND = "group";
export const GROUP_PREFIX = "Group";
export const TARGET_KIND = "target";
/** A target is named after what looks at it, as Camera001.Target. */
export const targetName = (owner: string) => `${owner.slice(0, 113)}.Target`;

export const isLightKind = (value: string): value is LightKind => (LIGHT_KINDS as readonly string[]).includes(value);

/** Target lights and cameras: a drag runs from where one stands to the target it looks at, made with it. */
export const AIMED_KINDS = ["target_spot", "target_direct", "target_area", "target_camera"] as const;
export type AimedKind = (typeof AIMED_KINDS)[number];
export const isAimedKind = (value: string): value is AimedKind => (AIMED_KINDS as readonly string[]).includes(value);
/** What each makes besides its target, and its name prefix: Spot001, Direct001, Area001, Camera001. */
export const AIMED: Readonly<Record<AimedKind, { readonly base: LightKind | typeof CAMERA_KIND; readonly label: string; readonly prefix: string }>> = {
  target_spot: { base: "spot", label: "Target Spot", prefix: "Spot" },
  target_direct: { base: "directional", label: "Target Direct", prefix: "Direct" },
  target_area: { base: "area", label: "Target Area", prefix: "Area" },
  target_camera: { base: CAMERA_KIND, label: "Target Camera", prefix: CAMERA_PREFIX },
};

/** What a click places (a light of some kind, a free camera, a dummy, a space warp or a particle system), or a drag aims. */
export type PlaceKind = LightKind | typeof CAMERA_KIND | typeof DUMMY_KIND | AimedKind | WarpKind | ParticleKind;
export const isPlaceKind = (value: string): value is PlaceKind => value === CAMERA_KIND || value === DUMMY_KIND || isLightKind(value) || isAimedKind(value)
  || isWarpKind(value) || isParticleKind(value);
export const placeSpecs = (kind: PlaceKind): readonly ParamSpec[] => (kind === "target_camera" ? TARGET_CAMERA_PARAMS : isAimedKind(kind) ? placeSpecs(AIMED[kind].base)
  : kind === CAMERA_KIND ? CAMERA_PARAMS : kind === DUMMY_KIND ? DUMMY_PARAMS : isWarpKind(kind) ? WARP_TYPES[kind].params : isParticleKind(kind) ? particleParams(kind)
  : LIGHT_PARAMS[kind]);
/** The rollouts of what a click places. */
export const placeGroups = (kind: PlaceKind): readonly ParamGroup[] => {
  const base = isAimedKind(kind) ? AIMED[kind].base : kind;
  return isLightKind(base) ? LIGHT_GROUPS[base] : isParticleKind(base) ? PARTICLE_TYPES[base].groups : [{ title: "Parameters", specs: placeSpecs(kind) }];
};
export const placeLabel = (kind: PlaceKind): string => (isAimedKind(kind) ? AIMED[kind].label : kind === CAMERA_KIND ? "Free Camera" : kind === DUMMY_KIND ? "Dummy"
  : isWarpKind(kind) ? WARP_TYPES[kind].label : isParticleKind(kind) ? PARTICLE_TYPES[kind].label : LIGHT_LABELS[kind]);
export const placePrefix = (kind: PlaceKind): string => (isAimedKind(kind) ? AIMED[kind].prefix : kind === CAMERA_KIND ? CAMERA_PREFIX : kind === DUMMY_KIND ? "Dummy"
  : isWarpKind(kind) ? WARP_TYPES[kind].prefix : isParticleKind(kind) ? PARTICLE_TYPES[kind].prefix : LIGHT_PREFIXES[kind]);
