/**
 * Animation, keyed as the classic modeller keyed it: keys at whole frames on an object's position, rotation
 * and scale, on its parameters and on its modifiers' parameters. Between two keys a value follows a smooth
 * curve, a straight line or holds, as the earlier key's interpolation says; the smooth curve runs flat at the
 * first and last keys, so motion eases in and out. Before the first key and after the last, values hold.
 * Numbers interpolate (whole numbers round, and every value stays within its parameter's range), colours
 * blend per channel, and switches and choices hold. The scene at a frame is the scene with every animated
 * value as it stands then; files store the keys.
 */
import { MODIFIERS } from "../geometry/modifiers/registry";
import { fitParam, type ParamSpec, type ParamValue, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES } from "../geometry/objects/primitives";
import { CAMERA_PARAMS, LIGHT_PARAMS } from "./lights";
import type { ObjectNode, StackEntry, Transform, Vec3 } from "./nodes";
import type { Scene } from "./scene";

export const INTERPOLATIONS = ["smooth", "linear", "step"] as const;
export type Interpolation = (typeof INTERPOLATIONS)[number];
export const INTERPOLATION_LABELS: Readonly<Record<Interpolation, string>> = { smooth: "Smooth", linear: "Linear", step: "Step" };

export interface Key<V> {
  readonly frame: number;
  readonly value: V;
  /** How the value goes on to the next key. */
  readonly interpolation: Interpolation;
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
    case "light": return LIGHT_PARAMS[node.kind];
    case "camera": return CAMERA_PARAMS;
    default: return [];
  }
}

export const modifierSpecs = (entry: StackEntry | undefined): readonly ParamSpec[] => (entry?.type === "modifier" ? MODIFIERS[entry.kind].params : []);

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

/** The slope at a key, per frame: from its neighbours for an inner key, flat at the first and last. */
function slope<V>(track: Track<V>, index: number): readonly number[] {
  const key = scalars(track[index]!.value)!;
  if (index === 0 || index === track.length - 1) return key.map(() => 0);
  const before = track[index - 1]!, after = track[index + 1]!;
  const a = scalars(before.value), b = scalars(after.value);
  if (!a || !b) return key.map(() => 0);
  return key.map((_, c) => (b[c]! - a[c]!) / (after.frame - before.frame));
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
  if (a.interpolation === "step" || !va || !vb) return a.value;
  const span = b.frame - a.frame;
  const s = (frame - a.frame) / span;
  if (a.interpolation === "linear") return fromScalars(a.value, va.map((x, c) => x + (vb[c]! - x) * s));
  // A cubic Hermite curve through both keys, with the slopes the keys around them give.
  const ma = slope(track, low), mb = slope(track, high);
  const s2 = s * s, s3 = s2 * s;
  const h00 = 2 * s3 - 3 * s2 + 1, h10 = s3 - 2 * s2 + s, h01 = -2 * s3 + 3 * s2, h11 = s3 - s2;
  return fromScalars(a.value, va.map((x, c) => h00 * x + h10 * span * ma[c]! + h01 * vb[c]! + h11 * span * mb[c]!));
}

/** A parameter's value at a frame, rounded and kept within its range. */
export const paramAt = (spec: ParamSpec, track: Track<ParamValue>, frame: number): ParamValue => fitParam(spec, trackValue(track, frame));

const sameVec = (a: Vec3, b: Vec3) => a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
const sameValues = (a: ParamValues, b: ParamValues) => Object.keys(a).length === Object.keys(b).length && Object.keys(a).every((key) => a[key] === b[key]);
export const sameValue = (a: unknown, b: unknown): boolean =>
  a === b || (Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((value, index) => value === b[index]));

/** Each stored node's latest result, so values that stay the same keep the same objects from frame to frame. */
const settled = new WeakMap<ObjectNode, ObjectNode>();

function tracked(params: ParamValues, tracks: ParamTracks | undefined, specs: readonly ParamSpec[], frame: number): ParamValues {
  if (!tracks) return params;
  let out = params;
  for (const [key, track] of Object.entries(tracks)) {
    const spec = specs.find((item) => item.key === key);
    if (!spec || track.length === 0) continue;
    const value = paramAt(spec, track, frame);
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
    const value = trackValue(track, frame);
    if (!sameVec(value, transform[channel])) transform = { ...transform, [channel]: value };
  }
  if (transform !== node.transform && previous && TRANSFORM_CHANNELS.every((channel) => sameVec(previous.transform[channel], transform[channel]))) transform = previous.transform;
  let params = "params" in node ? tracked(node.params, animation.params, paramSpecs(node), frame) : undefined;
  if (params && previous && "params" in previous && params !== (node as { params: ParamValues }).params && sameValues(previous.params, params)) params = previous.params;
  let modifiers = "modifiers" in node ? node.modifiers : undefined;
  if (modifiers && animation.modifiers) {
    const before = previous && "modifiers" in previous ? previous.modifiers : undefined;
    const next = modifiers.map((entry, index) => {
      const tracks = animation.modifiers![entry.id];
      if (!tracks || entry.type !== "modifier") return entry;
      const values = tracked(entry.params, tracks, MODIFIERS[entry.kind].params, frame);
      if (values === entry.params) return entry;
      const old = before?.[index];
      return old?.type === "modifier" && old.id === entry.id && sameValues(old.params, values) ? old : { ...entry, params: values };
    });
    if (next.some((entry, index) => entry !== modifiers![index])) modifiers = next;
  }
  const same = transform === node.transform && params === ("params" in node ? node.params : undefined) && modifiers === ("modifiers" in node ? node.modifiers : undefined);
  if (same) return node;
  if (previous && previous.transform === transform && ("params" in previous ? previous.params : undefined) === params
    && ("modifiers" in previous ? previous.modifiers : undefined) === modifiers) return previous;
  const result = { ...node, transform, ...(params ? { params } : {}), ...(modifiers ? { modifiers } : {}) } as N;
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
  const result = changed ? { ...scene, nodes } : scene;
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
  return Object.values(animation.modifiers ?? {}).some((tracks) => Object.values(tracks).some((track) => track.length > 0));
}

/** Every frame an object has a key at, in order. */
export function keyFrames(node: ObjectNode): number[] {
  const animation = node.animation;
  if (!animation) return [];
  const frames = new Set<number>();
  const add = (track: Track<unknown> | undefined) => { for (const key of track ?? []) frames.add(key.frame); };
  for (const channel of TRANSFORM_CHANNELS) add(animation[channel]);
  for (const track of Object.values(animation.params ?? {})) add(track);
  for (const tracks of Object.values(animation.modifiers ?? {})) for (const track of Object.values(tracks)) add(track);
  return [...frames].sort((a, b) => a - b);
}

// Track edits: each returns a new track and leaves the old one as it is.

/** The track with `value` keyed at `frame`: a key there keeps its interpolation, a new one takes the one before it's. */
export function setKey<V>(track: Track<V> | undefined, frame: number, value: V): Track<V> {
  const keys = track ?? [];
  const at = keys.findIndex((key) => key.frame >= frame);
  if (at >= 0 && keys[at]!.frame === frame) return keys.map((key, index) => (index === at ? { ...key, value } : key));
  const before = at < 0 ? keys[keys.length - 1] : keys[at - 1];
  const key: Key<V> = { frame, value, interpolation: before?.interpolation ?? "smooth" };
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

/** The track with its key at `frame` going on to the next one by `interpolation`. */
export const withInterpolation = <V>(track: Track<V>, frame: number, interpolation: Interpolation): Track<V> =>
  track.map((key) => (key.frame === frame && key.interpolation !== interpolation ? { ...key, interpolation } : key));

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
  if (animation.extra && Object.keys(animation.extra).length) out.extra = animation.extra;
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

// Scene files store a key as [frame, value], or [frame, value, interpolation] when it is not smooth.

export class AnimationError extends Error {}
export const MAX_KEYS = 100_000;

export interface AnimationChecks {
  /** Whether a transform channel's value is one a scene file accepts. */
  readonly vector: (channel: TransformChannel, value: Vec3) => boolean;
  readonly params: readonly ParamSpec[];
  /** The parameters of the node's modifier with this id. */
  readonly modifier: (id: string) => readonly ParamSpec[];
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
  const extra = Object.fromEntries(Object.entries(value).filter(([key]) => !(TRANSFORM_CHANNELS as readonly string[]).includes(key) && key !== "params" && key !== "modifiers"));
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

function trackFromJson<V>(value: unknown, what: string, valid: (value: unknown) => boolean): Track<V> {
  if (!Array.isArray(value) || value.length > MAX_KEYS) throw new AnimationError(`${what} are malformed.`);
  let last = -Infinity;
  return value.map((raw): Key<V> => {
    if (!Array.isArray(raw) || raw.length < 2 || raw.length > 3) throw new AnimationError(`${what} are malformed.`);
    const [frame, item, interpolation = "smooth"] = raw as [unknown, unknown, unknown];
    if (!Number.isSafeInteger(frame) || Math.abs(frame as number) > FRAME_LIMIT || (frame as number) <= last) throw new AnimationError(`${what} need whole frames in order.`);
    if (!valid(item)) throw new AnimationError(`${what} hold a value out of range.`);
    if (!(INTERPOLATIONS as readonly unknown[]).includes(interpolation)) throw new AnimationError(`${what} name an unknown interpolation.`);
    last = frame as number;
    return { frame: frame as number, value: (Array.isArray(item) ? [item[0], item[1], item[2]] : item) as V, interpolation: interpolation as Interpolation };
  });
}

export function animationToJson(animation: NodeAnimation): Record<string, unknown> {
  const track = (keys: Track<unknown>) => keys.map((key) => [key.frame, Array.isArray(key.value) ? [...key.value] : key.value, ...(key.interpolation === "smooth" ? [] : [key.interpolation])]);
  const tracks = (all: ParamTracks) => Object.fromEntries(Object.entries(all).map(([key, keys]) => [key, track(keys)]));
  return {
    ...animation.extra,
    ...Object.fromEntries(TRANSFORM_CHANNELS.flatMap((channel) => (animation[channel] ? [[channel, track(animation[channel]!)]] : []))),
    ...(animation.params ? { params: tracks(animation.params) } : {}),
    ...(animation.modifiers ? { modifiers: Object.fromEntries(Object.entries(animation.modifiers).map(([id, all]) => [id, tracks(all)])) } : {}),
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
