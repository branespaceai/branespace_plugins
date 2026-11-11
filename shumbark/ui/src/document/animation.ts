/**
 * Animation, keyed as the classic modeller keyed it: keys at whole frames on an object's position, rotation
 * and scale, on its parameters and on its modifiers' parameters. Each key has an In and an Out tangent, as
 * the classic Bezier keys had: Smooth runs on through the key (flat at the first and last keys, so motion
 * eases in and out), Linear heads straight for the neighbouring key, Fast speeds up at the key, Slow slows
 * to a stop there, Step holds the value until the next key, and Custom keeps a slope of its own. Between
 * two keys the value follows the cubic curve those tangents give; before the first key and after the last,
 * it holds. Numbers interpolate (whole numbers round, and every value stays within its parameter's range),
 * colours blend per channel, and switches and choices hold. The scene at a frame is the scene with every
 * animated value as it stands then; files store the keys. The parameters of the Motion panel's controllers
 * (a path's % Along Path, a Look At's Roll) key the same way.
 */
import { morphSpecs } from "../geometry/modifiers/morph";
import { MODIFIERS } from "../geometry/modifiers/registry";
import { amount, angle, choice, fitParam, flag, type ParamSpec, type ParamValue, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES } from "../geometry/objects/primitives";
import { BOOLEAN_PARAMS } from "../geometry/mesh/csg";
import { LOFT_PARAMS } from "../geometry/shapes/loft";
import { SHAPE_PARAMS, SHAPES } from "../geometry/shapes/parametric";
import { BONE_PARAMS, CAMERA_PARAMS, DUMMY_PARAMS, LIGHT_PARAMS } from "./lights";
import { particleParams } from "../geometry/particles/systems";
import { WARP_TYPES } from "../geometry/particles/warps";
import type { ObjectNode, StackEntry, Transform, Vec3 } from "./nodes";
import type { Scene } from "./scene";

export const TANGENTS = ["smooth", "linear", "step", "fast", "slow", "custom"] as const;
export type Tangent = (typeof TANGENTS)[number];
export const TANGENT_LABELS: Readonly<Record<Tangent, string>> = { smooth: "Smooth", linear: "Linear", step: "Step", fast: "Fast", slow: "Slow", custom: "Custom" };

export interface Key<V> {
  readonly frame: number;
  readonly value: V;
  /** How the curve comes into the key, and how it goes on to the next one. */
  readonly inTangent: Tangent;
  readonly outTangent: Tangent;
  /** A Custom tangent's slope: for each number the value holds, the change per frame. */
  readonly inSlope?: readonly number[];
  readonly outSlope?: readonly number[];
}
/** Keys in frame order, one per frame. */
export type Track<V> = readonly Key<V>[];
export type ParamTracks = Readonly<Record<string, Track<ParamValue>>>;

export const TRANSFORM_CHANNELS = ["position", "rotation", "scale"] as const;
export type TransformChannel = (typeof TRANSFORM_CHANNELS)[number];

export interface NodeAnimation {
  readonly position?: Track<Vec3>;
  readonly rotation?: Track<Vec3>;
  readonly scale?: Track<Vec3>;
  /** By parameter key. */
  readonly params?: ParamTracks;
  /** By modifier id, then parameter key. */
  readonly modifiers?: Readonly<Record<string, ParamTracks>>;
  /** The controllers' parameters, by slot, then parameter key. */
  readonly motion?: Readonly<Partial<Record<MotionSlot, ParamTracks>>>;
  /** What tracks do before their first key and after their last, by track (see rangeKey in tracks.ts); Constant when left out. */
  readonly ranges?: Readonly<Record<string, readonly [RangeType, RangeType]>>;
  /** Tracks from a newer release, written back unchanged. */
  readonly extra?: Readonly<Record<string, unknown>>;
}

/** The scene's time: frames per second, and the active time segment the time slider spans, in frames. */
export interface TimeSettings {
  readonly fps: number;
  readonly start: number;
  readonly end: number;
  readonly extra: Readonly<Record<string, unknown>>;
}
export const DEFAULT_TIME: TimeSettings = { fps: 30, start: 0, end: 100, extra: {} };
export const FRAME_LIMIT = 1_000_000;
export const FPS_RANGE = { min: 1, max: 240 } as const;
/** Frame rates as the classic Time Configuration offered them. */
export const FRAME_RATES = [["NTSC", 30], ["PAL", 25], ["Film", 24]] as const;

/** The parameters an object's tracks may key. */
export function paramSpecs(node: ObjectNode): readonly ParamSpec[] {
  switch (node.type) {
    case "primitive": return PRIMITIVES[node.kind].params;
    case "shape": return SHAPES[node.kind].params;
    case "spline": return SHAPE_PARAMS;
    case "loft": return LOFT_PARAMS;
    case "boolean": return BOOLEAN_PARAMS;
    case "particles": return particleParams(node.kind);
    case "warp": return WARP_TYPES[node.kind].params;
    case "light": return LIGHT_PARAMS[node.kind];
    case "camera": return CAMERA_PARAMS;
    case "dummy": return DUMMY_PARAMS;
    case "bone": return BONE_PARAMS;
    default: return [];
  }
}

/** A modifier's parameters, a Morph's channels named after their targets. */
export const modifierSpecs = (entry: StackEntry | undefined): readonly ParamSpec[] =>
  (entry?.type !== "modifier" ? [] : entry.kind === "morph" ? morphSpecs(entry.channels) : MODIFIERS[entry.kind].params);

/**
 * Controllers the Motion panel assigns besides keys. The Path controller stands an object % Along Path of a
 * shape's first spline; Follow turns its chosen axis along the path and Bank leans it into the path's turns.
 * Look At turns its chosen axis towards a target, as target cameras and spots are aimed, and Roll turns it
 * about that line. Each reads the object it places by as that stands at the frame.
 */
export const MOTION_SLOTS = ["position", "rotation"] as const;
export type MotionSlot = (typeof MOTION_SLOTS)[number];
/** The controller each slot takes, as scene files name it. */
export const MOTION_KINDS: Readonly<Record<MotionSlot, string>> = { position: "path", rotation: "look_at" };
export const MOTION_LABELS: Readonly<Record<MotionSlot, string>> = { position: "Path", rotation: "Look At" };
const AXES = [["x", "X"], ["y", "Y"], ["z", "Z"]] as const;
export const MOTION_PARAMS: Readonly<Record<MotionSlot, readonly ParamSpec[]>> = {
  position: [
    { ...amount("percent", "% Along Path", 0, -1000, 1000), step: 0.5 }, flag("follow", "Follow", false), flag("bank", "Bank", false),
    { ...amount("bank_amount", "Bank Amount", 0.5, -100, 100), step: 0.01 }, { ...amount("smoothness", "Smoothness", 0.5, 0, 10), step: 0.01 },
    flag("constant_velocity", "Constant Velocity", false), choice("axis", "Axis", AXES, "x"), flag("flip", "Flip", false),
  ],
  rotation: [angle("roll", "Roll", 0), choice("axis", "Axis", AXES, "x"), flag("flip", "Flip", false)],
};

/** A controller: the object it places by (the path, the target), by id, and its parameters. */
export interface Controller {
  readonly node: string;
  readonly params: ParamValues;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}
export type Motion = Readonly<Partial<Record<MotionSlot, Controller>>>;

// Values as numbers to interpolate: a number, a vector, or a colour's channels; switches and choices hold.
const HEX = /^#[0-9a-f]{6}$/i;
function scalars(value: unknown): readonly number[] | undefined {
  if (typeof value === "number") return [value];
  if (Array.isArray(value)) return value as number[];
  if (typeof value === "string" && HEX.test(value)) {
    const n = Number.parseInt(value.slice(1), 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  return undefined;
}

function fromScalars<V>(template: V, out: readonly number[]): V {
  if (typeof template === "number") return out[0] as V;
  if (Array.isArray(template)) return [out[0], out[1], out[2]] as V;
  const channel = (index: number) => Math.min(255, Math.max(0, Math.round(out[index]!))).toString(16).padStart(2, "0");
  return `#${channel(0)}${channel(1)}${channel(2)}` as V;
}

/** How many numbers a value interpolates as: 1, 3 for vectors and colours, or 0 for values that hold. */
export const valueSize = (value: unknown): number => scalars(value)?.length ?? 0;
/** A value's numbers, which the curve editor draws; undefined for switches and choices. */
export const valueNumbers = (value: unknown): readonly number[] | undefined => scalars(value);
/** A value with one of its numbers changed: a coordinate, a channel, or the number itself. */
export function withNumber<V>(value: V, component: number, number: number): V {
  const numbers = scalars(value);
  if (!numbers) return value;
  return fromScalars(value, numbers.map((item, index) => (index === component ? number : item)));
}

/**
 * The slopes into and out of a key, per frame, for each number of its value: Smooth from the keys either
 * side (flat at the first and last key), Linear towards the neighbouring key, Fast twice that, Slow and Step
 * flat, and Custom its own.
 */
export function keySlopes<V>(track: Track<V>, index: number): { readonly in: readonly number[]; readonly out: readonly number[] } {
  const key = track[index]!;
  const own = scalars(key.value);
  if (!own) return { in: [], out: [] };
  const flat = own.map(() => 0);
  const before = track[index - 1], after = track[index + 1];
  const left = before && scalars(before.value), right = after && scalars(after.value);
  const towardsBefore = before && left ? own.map((x, c) => (x - left[c]!) / (key.frame - before.frame)) : flat;
  const towardsAfter = after && right ? own.map((x, c) => (right[c]! - x) / (after.frame - key.frame)) : flat;
  const smooth = before && after && left && right ? own.map((_, c) => (right[c]! - left[c]!) / (after.frame - before.frame)) : flat;
  const side = (tangent: Tangent, linear: readonly number[], custom: readonly number[] | undefined): readonly number[] => {
    switch (tangent) {
      case "linear": return linear;
      case "fast": return linear.map((x) => 2 * x);
      case "slow": case "step": return flat;
      case "custom": return custom && custom.length === own.length ? custom : smooth;
      default: return smooth;
    }
  };
  return { in: side(key.inTangent, towardsBefore, key.inSlope), out: side(key.outTangent, towardsAfter, key.outSlope) };
}

/** The track's value at a frame. */
export function trackValue<V>(track: Track<V>, frame: number): V {
  const first = track[0]!, last = track[track.length - 1]!;
  if (frame <= first.frame) return first.value;
  if (frame >= last.frame) return last.value;
  let low = 0, high = track.length - 1;
  while (high - low > 1) {
    const middle = (low + high) >> 1;
    if (track[middle]!.frame <= frame) low = middle; else high = middle;
  }
  const a = track[low]!, b = track[high]!;
  const va = scalars(a.value), vb = scalars(b.value);
  if (a.outTangent === "step" || b.inTangent === "step" || !va || !vb) return a.value;
  const span = b.frame - a.frame;
  const s = (frame - a.frame) / span;
  // A cubic Hermite curve through both keys, leaving one and reaching the other at their tangents' slopes.
  const ma = keySlopes(track, low).out, mb = keySlopes(track, high).in;
  const s2 = s * s, s3 = s2 * s;
  const h00 = 2 * s3 - 3 * s2 + 1, h10 = s3 - 2 * s2 + s, h01 = -2 * s3 + 3 * s2, h11 = s3 - s2;
  return fromScalars(a.value, va.map((x, c) => h00 * x + h10 * span * ma[c]! + h01 * vb[c]! + h11 * span * mb[c]!));
}

/**
 * Out-of-range types, as the classic Track View named them: what a track does before its first key and after its
 * last. Constant holds the end value; Cycle repeats the keys; Loop repeats them with a blend back from the last
 * value to the first, a key's spacing long; Ping Pong plays them back and forth; Linear carries on at the end's
 * slope; Relative Repeat repeats them, each repeat starting where the one before ended. Switches and choices,
 * which do not blend, cycle instead of looping or going on.
 */
export const RANGE_TYPES = ["constant", "cycle", "loop", "ping_pong", "linear", "relative_repeat"] as const;
export type RangeType = (typeof RANGE_TYPES)[number];
export const RANGE_LABELS: Readonly<Record<RangeType, string>> = {
  constant: "Constant", cycle: "Cycle", loop: "Loop", ping_pong: "Ping Pong", linear: "Linear", relative_repeat: "Relative Repeat",
};
const wrap = (value: number, period: number) => value - Math.floor(value / period) * period;

/** The track's value at a frame, its out-of-range types (before, after) applied outside its keys. */
export function rangedValue<V>(track: Track<V>, frame: number, range: readonly [RangeType, RangeType] | undefined): V {
  const first = track[0]!, last = track[track.length - 1]!;
  const span = last.frame - first.frame;
  if (!range || track.length < 2 || span <= 0 || (frame >= first.frame && frame <= last.frame)) return trackValue(track, frame);
  const type = range[frame < first.frame ? 0 : 1];
  const a = scalars(first.value), b = scalars(last.value);
  const numeric = a && b ? (type as RangeType) : type === "constant" ? "constant" : "cycle";
  switch (numeric) {
    case "cycle": return trackValue(track, first.frame + wrap(frame - first.frame, span));
    case "ping_pong": {
      const t = wrap(frame - first.frame, 2 * span);
      return trackValue(track, first.frame + (t <= span ? t : 2 * span - t));
    }
    case "loop": {
      const gap = span / (track.length - 1), t = wrap(frame - first.frame, span + gap);
      if (t <= span) return trackValue(track, first.frame + t);
      const s = (t - span) / gap;
      return fromScalars(last.value, b!.map((x, c) => x + (a![c]! - x) * s));
    }
    case "linear": {
      // On at the slope the curve meets the end with: into the last key, out of the first.
      const [end, slope, from] = frame > last.frame ? [last, keySlopes(track, track.length - 1).in, last.frame] : [first, keySlopes(track, 0).out, first.frame];
      const own = scalars(end.value)!;
      return fromScalars(end.value, own.map((x, c) => x + (slope[c] ?? 0) * (frame - from)));
    }
    case "relative_repeat": {
      const repeats = Math.floor((frame - first.frame) / span);
      const within = scalars(trackValue(track, first.frame + wrap(frame - first.frame, span)))!;
      return fromScalars(first.value, within.map((x, c) => x + repeats * (b![c]! - a![c]!)));
    }
    default: return trackValue(track, frame);
  }
}

/** A parameter's value at a frame, rounded and kept within its range. */
export const paramAt = (spec: ParamSpec, track: Track<ParamValue>, frame: number, range?: readonly [RangeType, RangeType]): ParamValue =>
  fitParam(spec, rangedValue(track, frame, range));

const sameVec = (a: Vec3, b: Vec3) => a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
const sameValues = (a: ParamValues, b: ParamValues) => Object.keys(a).length === Object.keys(b).length && Object.keys(a).every((key) => a[key] === b[key]);
export const sameValue = (a: unknown, b: unknown): boolean =>
  a === b || (Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((value, index) => value === b[index]));

/** Each stored node's latest result, so values that stay the same keep the same objects from frame to frame. */
const settled = new WeakMap<ObjectNode, ObjectNode>();

function tracked(params: ParamValues, tracks: ParamTracks | undefined, specs: readonly ParamSpec[], frame: number, ranges?: NodeAnimation["ranges"], prefix = ""): ParamValues {
  if (!tracks) return params;
  let out = params;
  for (const [key, track] of Object.entries(tracks)) {
    const spec = specs.find((item) => item.key === key);
    if (!spec || track.length === 0) continue;
    const value = paramAt(spec, track, frame, ranges?.[`${prefix}${key}`]);
    if (value !== out[key]) out = { ...out, [key]: value };
  }
  return out;
}

/** An object as it stands at a frame; an object without keys is itself. */
export function nodeAt<N extends ObjectNode>(node: N, frame: number): N {
  const animation = node.animation;
  if (!animation) return node;
  const previous = settled.get(node) as N | undefined;
  let transform: Transform = node.transform;
  for (const channel of TRANSFORM_CHANNELS) {
    const track = animation[channel];
    if (!track?.length) continue;
    const value = rangedValue(track, frame, animation.ranges?.[channel]);
    if (!sameVec(value, transform[channel])) transform = { ...transform, [channel]: value };
  }
  if (transform !== node.transform && previous && TRANSFORM_CHANNELS.every((channel) => sameVec(previous.transform[channel], transform[channel]))) transform = previous.transform;
  let params = "params" in node ? tracked(node.params, animation.params, paramSpecs(node), frame, animation.ranges, "param/") : undefined;
  if (params && previous && "params" in previous && params !== (node as { params: ParamValues }).params && sameValues(previous.params, params)) params = previous.params;
  let modifiers = "modifiers" in node ? node.modifiers : undefined;
  if (modifiers && animation.modifiers) {
    const before = previous && "modifiers" in previous ? previous.modifiers : undefined;
    const next = modifiers.map((entry, index) => {
      const tracks = animation.modifiers![entry.id];
      if (!tracks || entry.type !== "modifier") return entry;
      const values = tracked(entry.params, tracks, MODIFIERS[entry.kind].params, frame, animation.ranges, `modifier/${entry.id}/`);
      if (values === entry.params) return entry;
      const old = before?.[index];
      return old?.type === "modifier" && old.id === entry.id && sameValues(old.params, values) ? old : { ...entry, params: values };
    });
    if (next.some((entry, index) => entry !== modifiers![index])) modifiers = next;
  }
  let motion = node.motion;
  if (motion && animation.motion) {
    const before = previous?.motion;
    for (const slot of MOTION_SLOTS) {
      const controller: Controller | undefined = motion[slot], tracks = animation.motion[slot];
      if (!controller || !tracks) continue;
      const values = tracked(controller.params, tracks, MOTION_PARAMS[slot], frame, animation.ranges, `motion/${slot}/`);
      if (values === controller.params) continue;
      const old = before?.[slot];
      motion = { ...motion, [slot]: old && old.node === controller.node && sameValues(old.params, values) ? old : { ...controller, params: values } };
    }
    if (before && motion !== node.motion && MOTION_SLOTS.every((slot) => motion![slot] === before[slot])) motion = before;
  }
  const same = transform === node.transform && params === ("params" in node ? node.params : undefined) && modifiers === ("modifiers" in node ? node.modifiers : undefined)
    && motion === node.motion;
  if (same) return node;
  if (previous && previous.transform === transform && ("params" in previous ? previous.params : undefined) === params
    && ("modifiers" in previous ? previous.modifiers : undefined) === modifiers && previous.motion === motion) return previous;
  const result = { ...node, transform, ...(params ? { params } : {}), ...(modifiers ? { modifiers } : {}), ...(motion ? { motion } : {}) } as N;
  settled.set(node, result);
  return result;
}

const evaluated = new WeakMap<Scene, { frame: number; scene: Scene }>();

/** The scene as it stands at a frame; a scene without keys is itself. */
export function sceneAt(scene: Scene, frame: number): Scene {
  const cached = evaluated.get(scene);
  if (cached?.frame === frame) return cached.scene;
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (node.type === "foreign" || !node.animation) return node;
    const next = nodeAt(node, frame);
    if (next !== node) changed = true;
    return next;
  });
  let result = changed ? { ...scene, nodes } : scene;
  // Particle systems need the frame itself, so a scene that has them carries it.
  if (scene.nodes.some((node) => node.type === "particles")) result = { ...result, now: frame };
  evaluated.set(scene, { frame, scene: result });
  return result;
}

/** Whether a track has a key at `frame`. */
export const hasKeyAt = (track: Track<unknown> | undefined, frame: number): boolean => track?.some((key) => key.frame === frame) ?? false;

/** Whether an object has any keys. */
export function isAnimated(node: ObjectNode): boolean {
  const animation = node.animation;
  if (!animation) return false;
  if (TRANSFORM_CHANNELS.some((channel) => (animation[channel]?.length ?? 0) > 0)) return true;
  if (Object.values(animation.params ?? {}).some((track) => track.length > 0)) return true;
  return [...Object.values(animation.modifiers ?? {}), ...Object.values(animation.motion ?? {})].some((tracks) => Object.values(tracks!).some((track) => track.length > 0));
}

/** Every frame an object has a key at, in order. */
export function keyFrames(node: ObjectNode): number[] {
  const animation = node.animation;
  if (!animation) return [];
  const frames = new Set<number>();
  const add = (track: Track<unknown> | undefined) => { for (const key of track ?? []) frames.add(key.frame); };
  for (const channel of TRANSFORM_CHANNELS) add(animation[channel]);
  for (const track of Object.values(animation.params ?? {})) add(track);
  for (const tracks of [...Object.values(animation.modifiers ?? {}), ...Object.values(animation.motion ?? {})]) for (const track of Object.values(tracks!)) add(track);
  return [...frames].sort((a, b) => a - b);
}

// Track edits: each returns a new track and leaves the old one as it is.

/** The track with `value` keyed at `frame`: a key there keeps its tangents, a new one is Smooth. */
export function setKey<V>(track: Track<V> | undefined, frame: number, value: V): Track<V> {
  const keys = track ?? [];
  const at = keys.findIndex((key) => key.frame >= frame);
  if (at >= 0 && keys[at]!.frame === frame) return keys.map((key, index) => (index === at ? { ...key, value } : key));
  const key: Key<V> = { frame, value, inTangent: "smooth", outTangent: "smooth" };
  return at < 0 ? [...keys, key] : [...keys.slice(0, at), key, ...keys.slice(at)];
}

/** The track with every key's value changed by `change`, as an edit made with Auto Key off moves a whole animation. */
export const mapTrack = <V>(track: Track<V>, change: (value: V) => V): Track<V> => track.map((key) => ({ ...key, value: change(key.value) }));

/** The track without its keys at `frames`. */
export const withoutKeys = <V>(track: Track<V>, frames: ReadonlySet<number>): Track<V> => track.filter((key) => !frames.has(key.frame));

/** The track with its key at `from` moved to `to`, replacing any key there. */
export function moveKey<V>(track: Track<V>, from: number, to: number): Track<V> {
  const moving = track.find((key) => key.frame === from);
  if (!moving || from === to) return track;
  return [...track.filter((key) => key.frame !== from && key.frame !== to), { ...moving, frame: to }].sort((a, b) => a.frame - b.frame);
}

/**
 * The track with the tangents of its keys at `frames` set on one side or both. A tangent made Custom starts
 * from the slope it had, so the curve keeps its shape until a handle moves.
 */
export function withTangents<V>(track: Track<V>, frames: ReadonlySet<number>, tangent: Tangent, side: "in" | "out" | "both" = "both"): Track<V> {
  let changed = false;
  const keys = track.map((key, index) => {
    if (!frames.has(key.frame)) return key;
    const slopes = tangent === "custom" ? keySlopes(track, index) : undefined;
    let next: Key<V> = key;
    if (side !== "out" && key.inTangent !== tangent) next = { ...next, inTangent: tangent, ...(slopes ? { inSlope: slopes.in } : {}) };
    if (side !== "in" && key.outTangent !== tangent) next = { ...next, outTangent: tangent, ...(slopes ? { outSlope: slopes.out } : {}) };
    if (next !== key) changed = true;
    return next;
  });
  return changed ? keys : track;
}

/** The track with Custom slopes into and out of its key at `frame`; a side left out keeps the slope it has. */
export function withSlopes<V>(track: Track<V>, frame: number, slopes: { readonly in?: readonly number[]; readonly out?: readonly number[] }): Track<V> {
  const index = track.findIndex((key) => key.frame === frame);
  if (index < 0) return track;
  const current = keySlopes(track, index);
  const key = track[index]!;
  const next: Key<V> = {
    ...key, inTangent: "custom", outTangent: "custom", inSlope: slopes.in ?? current.in, outSlope: slopes.out ?? current.out,
  };
  return track.map((item, at) => (at === index ? next : item));
}

/** Applies `edit` to every track of an animation, dropping tracks it empties; no tracks left means no animation. */
export function mapAnimation(animation: NodeAnimation, edit: <V>(track: Track<V>) => Track<V>): NodeAnimation | undefined {
  const out: Record<string, unknown> = {};
  for (const channel of TRANSFORM_CHANNELS) {
    const track = animation[channel];
    if (!track) continue;
    const next = edit(track);
    if (next.length) out[channel] = next;
  }
  const params = mapTracks(animation.params, edit);
  if (params) out.params = params;
  const modifiers: Record<string, ParamTracks> = {};
  for (const [id, tracks] of Object.entries(animation.modifiers ?? {})) {
    const next = mapTracks(tracks, edit);
    if (next) modifiers[id] = next;
  }
  if (Object.keys(modifiers).length) out.modifiers = modifiers;
  const motion: Partial<Record<MotionSlot, ParamTracks>> = {};
  for (const slot of MOTION_SLOTS) {
    const next = mapTracks(animation.motion?.[slot], edit);
    if (next) motion[slot] = next;
  }
  if (Object.keys(motion).length) out.motion = motion;
  if (animation.extra && Object.keys(animation.extra).length) out.extra = animation.extra;
  if (Object.keys(out).length && animation.ranges) out.ranges = animation.ranges;
  return Object.keys(out).length ? (out as NodeAnimation) : undefined;
}

function mapTracks(tracks: ParamTracks | undefined, edit: <V>(track: Track<V>) => Track<V>): ParamTracks | undefined {
  if (!tracks) return undefined;
  const out: Record<string, Track<ParamValue>> = {};
  for (const [key, track] of Object.entries(tracks)) {
    const next = edit(track);
    if (next.length) out[key] = next;
  }
  return Object.keys(out).length ? out : undefined;
}

// Scene files store a key as [frame, value], or [frame, value, tangents] when it is not Smooth both ways:
// {"in": ..., "out": ..., "in_slope": [...], "out_slope": [...]}, the slopes for Custom tangents only.
// Release 0.0.11 wrote one word instead, how the value went on to the next key; it still reads that way.

export class AnimationError extends Error {}
export const MAX_KEYS = 100_000;

export interface AnimationChecks {
  /** Whether a transform channel's value is one a scene file accepts. */
  readonly vector: (channel: TransformChannel, value: Vec3) => boolean;
  readonly params: readonly ParamSpec[];
  /** The parameters of the node's modifier with this id. */
  readonly modifier: (id: string) => readonly ParamSpec[];
  /** The slots the node has controllers in: only those may hold keys. */
  readonly motion: ReadonlySet<MotionSlot>;
}

const isRecord = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
const isVec = (value: unknown): value is Vec3 => Array.isArray(value) && value.length === 3 && value.every((item) => typeof item === "number" && Number.isFinite(item));
const isScalar = (value: unknown) => typeof value === "boolean" || typeof value === "string" || (typeof value === "number" && Number.isFinite(value));

/** Reads an object's keys; parameters this release knows must hold values in range, others are kept as they are. */
export function animationFromJson(value: unknown, what: string, checks: AnimationChecks): NodeAnimation | undefined {
  if (value === undefined) return undefined;
  if (!isRecord(value)) throw new AnimationError(`The animation of ${what} is malformed.`);
  const out: Record<string, unknown> = {};
  for (const channel of TRANSFORM_CHANNELS) {
    if (value[channel] !== undefined) out[channel] = trackFromJson(value[channel], `The ${channel} keys of ${what}`, (item) => isVec(item) && checks.vector(channel, item));
  }
  if (value.params !== undefined) out.params = paramTracksFromJson(value.params, what, checks.params);
  if (value.modifiers !== undefined) {
    if (!isRecord(value.modifiers)) throw new AnimationError(`The modifier keys of ${what} are malformed.`);
    out.modifiers = Object.fromEntries(Object.entries(value.modifiers).map(([id, tracks]) => [id, paramTracksFromJson(tracks, `${what} (${id})`, checks.modifier(id))]));
  }
  if (value.motion !== undefined) {
    if (!isRecord(value.motion)) throw new AnimationError(`The controller keys of ${what} are malformed.`);
    out.motion = Object.fromEntries(Object.entries(value.motion).map(([slot, tracks]) => {
      if (!checks.motion.has(slot as MotionSlot)) throw new AnimationError(`${what} has keys for a controller it does not have.`);
      return [slot, paramTracksFromJson(tracks, `${what} (${MOTION_LABELS[slot as MotionSlot]})`, MOTION_PARAMS[slot as MotionSlot])];
    }));
  }
  if (value.ranges !== undefined) {
    const ranges = isRecord(value.ranges) ? Object.entries(value.ranges) : undefined;
    if (!ranges || ranges.length > 10_000 || !ranges.every(([key, pair]) => key.length <= 200 && Array.isArray(pair) && pair.length === 2 && pair.every((type) => (RANGE_TYPES as readonly unknown[]).includes(type)))) {
      throw new AnimationError(`The out-of-range types of ${what} are malformed.`);
    }
    out.ranges = Object.fromEntries(ranges);
  }
  const extra = Object.fromEntries(Object.entries(value).filter(([key]) => !(TRANSFORM_CHANNELS as readonly string[]).includes(key) && !["params", "modifiers", "motion", "ranges"].includes(key)));
  if (Object.keys(extra).length) out.extra = extra;
  return out as NodeAnimation;
}

function paramTracksFromJson(value: unknown, what: string, specs: readonly ParamSpec[]): ParamTracks {
  if (!isRecord(value)) throw new AnimationError(`The parameter keys of ${what} are malformed.`);
  return Object.fromEntries(Object.entries(value).map(([key, track]) => {
    const spec = specs.find((item) => item.key === key);
    return [key, trackFromJson(track, `The ${key} keys of ${what}`, spec ? (item) => isScalar(item) && fitParam(spec, item) === item : isScalar)];
  }));
}

const LEGACY = ["smooth", "linear", "step"] as const;
const SLOPE_LIMIT = 1e9;

function trackFromJson<V>(value: unknown, what: string, valid: (value: unknown) => boolean): Track<V> {
  if (!Array.isArray(value) || value.length > MAX_KEYS) throw new AnimationError(`${what} are malformed.`);
  let last = -Infinity;
  const legacy: (string | undefined)[] = [];
  const keys = value.map((raw, index): Key<V> => {
    if (!Array.isArray(raw) || raw.length < 2 || raw.length > 3) throw new AnimationError(`${what} are malformed.`);
    const [frame, item, tangents] = raw as [unknown, unknown, unknown];
    if (!Number.isSafeInteger(frame) || Math.abs(frame as number) > FRAME_LIMIT || (frame as number) <= last) throw new AnimationError(`${what} need whole frames in order.`);
    if (!valid(item)) throw new AnimationError(`${what} hold a value out of range.`);
    last = frame as number;
    const key: Key<V> = { frame: frame as number, value: (Array.isArray(item) ? [item[0], item[1], item[2]] : item) as V, inTangent: "smooth", outTangent: "smooth" };
    if (tangents === undefined) return key;
    if (typeof tangents === "string") {
      if (!(LEGACY as readonly string[]).includes(tangents)) throw new AnimationError(`${what} name an unknown tangent.`);
      legacy[index] = tangents;
      return { ...key, outTangent: tangents as Tangent };
    }
    if (!isRecord(tangents)) throw new AnimationError(`${what} name their tangents in a malformed way.`);
    const tangent = (side: unknown): Tangent => {
      if (side === undefined) return "smooth";
      if (!(TANGENTS as readonly unknown[]).includes(side)) throw new AnimationError(`${what} name an unknown tangent.`);
      return side as Tangent;
    };
    const slope = (raw: unknown): readonly number[] | undefined => {
      if (raw === undefined) return undefined;
      if (!Array.isArray(raw) || raw.length !== valueSize(item) || !raw.every((number) => typeof number === "number" && Number.isFinite(number) && Math.abs(number) <= SLOPE_LIMIT)) {
        throw new AnimationError(`${what} hold a malformed slope.`);
      }
      return raw as number[];
    };
    const inSlope = slope(tangents.in_slope), outSlope = slope(tangents.out_slope);
    return { ...key, inTangent: tangent(tangents.in), outTangent: tangent(tangents.out), ...(inSlope ? { inSlope } : {}), ...(outSlope ? { outSlope } : {}) };
  });
  // A 0.0.11 key's word was how the value went on to the next key, which that key's In tangent now says too.
  return keys.map((key, index) => {
    const before = legacy[index - 1];
    return before && before !== "smooth" && key.inTangent === "smooth" ? { ...key, inTangent: before as Tangent } : key;
  });
}

function tangentsToJson(key: Key<unknown>): Record<string, unknown>[] {
  const out: Record<string, unknown> = {};
  if (key.inTangent !== "smooth") out.in = key.inTangent;
  if (key.outTangent !== "smooth") out.out = key.outTangent;
  if (key.inTangent === "custom" && key.inSlope) out.in_slope = [...key.inSlope];
  if (key.outTangent === "custom" && key.outSlope) out.out_slope = [...key.outSlope];
  return Object.keys(out).length ? [out] : [];
}

export function animationToJson(animation: NodeAnimation): Record<string, unknown> {
  const track = (keys: Track<unknown>) => keys.map((key) => [key.frame, Array.isArray(key.value) ? [...key.value] : key.value, ...tangentsToJson(key)]);
  const tracks = (all: ParamTracks) => Object.fromEntries(Object.entries(all).map(([key, keys]) => [key, track(keys)]));
  return {
    ...animation.extra,
    ...Object.fromEntries(TRANSFORM_CHANNELS.flatMap((channel) => (animation[channel] ? [[channel, track(animation[channel]!)]] : []))),
    ...(animation.params ? { params: tracks(animation.params) } : {}),
    ...(animation.modifiers ? { modifiers: Object.fromEntries(Object.entries(animation.modifiers).map(([id, all]) => [id, tracks(all)])) } : {}),
    ...(animation.motion ? { motion: Object.fromEntries(Object.entries(animation.motion).map(([slot, all]) => [slot, tracks(all!)])) } : {}),
    ...(animation.ranges ? { ranges: Object.fromEntries(Object.entries(animation.ranges).map(([key, pair]) => [key, [...pair]])) } : {}),
  };
}

export function timeFromJson(value: unknown): TimeSettings {
  if (value === undefined) return DEFAULT_TIME;
  if (!isRecord(value)) throw new AnimationError("The time settings are malformed.");
  const fps = value.fps ?? DEFAULT_TIME.fps, start = value.start ?? DEFAULT_TIME.start, end = value.end ?? DEFAULT_TIME.end;
  if (typeof fps !== "number" || !Number.isFinite(fps) || fps < FPS_RANGE.min || fps > FPS_RANGE.max) throw new AnimationError(`The frame rate must be from ${FPS_RANGE.min} to ${FPS_RANGE.max} frames per second.`);
  if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || Math.abs(start as number) > FRAME_LIMIT || Math.abs(end as number) > FRAME_LIMIT || (end as number) <= (start as number)) {
    throw new AnimationError("The animation must end on a whole frame after the one it starts on.");
  }
  return { fps, start: start as number, end: end as number, extra: Object.fromEntries(Object.entries(value).filter(([key]) => !["fps", "start", "end"].includes(key))) };
}

export const timeToJson = (time: TimeSettings): Record<string, unknown> => ({ ...time.extra, fps: time.fps, start: time.start, end: time.end });
export const sameTime = (a: TimeSettings, b: TimeSettings) =>
  a.fps === b.fps && a.start === b.start && a.end === b.end && Object.keys(a.extra).length === 0 && Object.keys(b.extra).length === 0;
