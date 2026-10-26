import { EFFECT_CATALOG, HEX_COLOR, MASK_SHAPES, MATTE_MODES, SHAPE_LIMITS, SHAPE_TYPES, TRANSITION_LABELS, type ClipMask, type EffectType, type ShapeSpec, type TitleSpec, type TransitionType } from "./effects";
import { ANIMATED_PROPERTIES, MAX_KEYFRAMES, PROPERTY_RANGES, type AnimatedProperty, type ClipAnimation, type Keyframe } from "./keyframes";
import { MEDIA_KINDS, TIMELINE_SCHEMA, validateTimeline, type ClipEffect, type TimelineClip, type TimelineDocument, type TimelineMedia, type TimelineTrack } from "./model";

/**
 * The stored form of a timeline: the `timeline` field of a cutroom.project.v1 record. The record schema
 * (scripts/build_manifest.py) is closed and has no unions, so every null of the editing model becomes an
 * absent key here and comes back as null. Limits mirror the schema; tests/test_contextual.py checks them.
 */
export const STORAGE_LIMITS = { media: 64, tracks: 8, clips: 256, effects: 16, id: 64, name: 255, fingerprint: 80, track_id: 16, track_name: 32, title_text: 400, day_us: 86_400_000_000 } as const;
export type Stored = { [key: string]: StoredValue };
export type StoredValue = string | number | boolean | Stored | StoredValue[];
const TRACK_FLAGS = ["hidden", "muted", "locked"] as const;
const ALIGNMENTS = ["left", "center", "right"] as const;
const WEIGHTS = ["normal", "bold"] as const;
const EASINGS = ["linear", "ease_in_out"] as const;
const EFFECT_TYPES = Object.keys(EFFECT_CATALOG) as EffectType[];
const TRANSITION_TYPES = Object.keys(TRANSITION_LABELS) as TransitionType[];

function storedTitle(title: TitleSpec): Stored {
  const out: Stored = { text: title.text, font_px: title.font_px, color: title.color, align: title.align, y_milli: title.y_milli, weight: title.weight };
  if (title.background !== null) out.background = title.background;
  return out;
}
function storedShape(shape: ShapeSpec): Stored {
  const out: Stored = { type: shape.type, stroke_px: shape.stroke_px, radius_milli: shape.radius_milli, points: shape.points, inner_milli: shape.inner_milli, width_milli: shape.width_milli, height_milli: shape.height_milli };
  if (shape.fill !== null) out.fill = shape.fill;
  if (shape.stroke !== null) out.stroke = shape.stroke;
  return out;
}
function storedMedia(media: TimelineMedia): Stored {
  const out: Stored = { id: media.id, name: media.name, size_bytes: media.size_bytes, fingerprint: media.fingerprint, duration_us: media.duration_us, has_video: media.has_video, has_audio: media.has_audio };
  if (media.width !== null) out.width = media.width;
  if (media.height !== null) out.height = media.height;
  if (media.kind) out.kind = media.kind;
  if (media.title) out.title = storedTitle(media.title);
  if (media.shape) out.shape = storedShape(media.shape);
  return out;
}
function storedTrack(track: TimelineTrack): Stored {
  const out: Stored = { id: track.id, kind: track.kind, name: track.name };
  for (const flag of TRACK_FLAGS) if (track[flag] === true) out[flag] = true;
  return out;
}
function storedAnimation(animation: ClipAnimation): Stored | null {
  const out: Stored = {};
  for (const property of ANIMATED_PROPERTIES) {
    const frames = animation[property];
    if (frames?.length) out[property] = frames.map((frame) => ({ t_us: frame.t_us, value: frame.value, ease: frame.ease }));
  }
  return Object.keys(out).length ? out : null;
}
function storedClip(clip: TimelineClip): Stored {
  const out: Stored = {
    id: clip.id, media_id: clip.media_id, track: clip.track, start_us: clip.start_us, in_us: clip.in_us, out_us: clip.out_us,
    gain_milli: clip.gain_milli, opacity_milli: clip.opacity_milli,
    transform: { x_milli: clip.transform.x_milli, y_milli: clip.transform.y_milli, scale_milli: clip.transform.scale_milli, rotation_millideg: clip.transform.rotation_millideg },
    effects: clip.effects.map((effect) => ({ id: effect.id, type: effect.type, enabled: effect.enabled, params: { ...effect.params } })),
    fade_in_us: clip.fade_in_us, fade_out_us: clip.fade_out_us,
  };
  if (clip.transition_in) out.transition_in = { type: clip.transition_in.type, duration_us: clip.transition_in.duration_us };
  const animation = clip.animation ? storedAnimation(clip.animation) : null;
  if (animation) out.animation = animation;
  if (clip.mask) out.mask = { shape: clip.mask.shape, x_milli: clip.mask.x_milli, y_milli: clip.mask.y_milli, width_milli: clip.mask.width_milli, height_milli: clip.mask.height_milli,
    feather_milli: clip.mask.feather_milli, rotation_millideg: clip.mask.rotation_millideg, invert: clip.mask.invert };
  if (clip.matte) out.matte = clip.matte;
  return out;
}
/** The record field for a timeline. Only declared fields are copied, so nothing outside the closed schema can leak in. */
export function toStored(document: TimelineDocument): Stored {
  const { settings } = document;
  return {
    schema: TIMELINE_SCHEMA,
    settings: { width: settings.width, height: settings.height, fps_num: settings.fps_num, fps_den: settings.fps_den, sample_rate: settings.sample_rate },
    media: document.media.map(storedMedia),
    tracks: document.tracks.map(storedTrack),
    clips: document.clips.map(storedClip),
  };
}
/** Canonical text of a stored value (sorted keys, no whitespace), for equality only. */
export function storedText(value: StoredValue): string {
  if (Array.isArray(value)) return `[${value.map(storedText).join(",")}]`;
  if (typeof value === "object") return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${storedText(value[key]!)}`).join(",")}}`;
  return JSON.stringify(value);
}
export function storedEquals(left: StoredValue, right: StoredValue): boolean { return storedText(left) === storedText(right); }
/** Whether two cuts would be stored identically. */
export function sameCut(left: TimelineDocument, right: TimelineDocument): boolean { return storedEquals(toStored(left), toStored(right)); }

class StoredError extends Error {}
const fail = (label: string, detail: string): never => { throw new StoredError(`The saved timeline is invalid: ${label} ${detail}.`); };
function record(value: unknown, label: string, allowed: readonly string[]): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) fail(label, "must be an object");
  const item = value as Record<string, unknown>;
  for (const key of Object.keys(item)) if (!allowed.includes(key)) fail(label, `has an unknown field ${key}`);
  return item;
}
function list(value: unknown, label: string, maximum: number): unknown[] {
  if (!Array.isArray(value) || value.length > maximum) fail(label, `must be a list of at most ${maximum} items`);
  return value as unknown[];
}
function str(value: unknown, label: string, minimum: number, maximum: number): string {
  if (typeof value !== "string" || value.length < minimum || value.length > maximum) fail(label, `must be text of ${minimum} to ${maximum} characters`);
  return value as string;
}
function int(value: unknown, label: string, minimum: number, maximum: number): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < minimum || value > maximum) fail(label, `must be a whole number from ${minimum} to ${maximum}`);
  return value as number;
}
function bool(value: unknown, label: string): boolean {
  if (typeof value !== "boolean") fail(label, "must be true or false");
  return value as boolean;
}
function pick<T extends string>(value: unknown, label: string, choices: readonly T[]): T {
  if (typeof value !== "string" || !(choices as readonly string[]).includes(value)) fail(label, `must be one of ${choices.join(", ")}`);
  return value as T;
}
function color(value: unknown, label: string): string {
  const text = str(value, label, 7, 7);
  if (!HEX_COLOR.test(text)) fail(label, "must be a hex colour");
  return text;
}
const DAY = STORAGE_LIMITS.day_us;
function readTitle(value: unknown): TitleSpec {
  const item = record(value, "title", ["text", "font_px", "color", "background", "align", "y_milli", "weight"]);
  return { text: str(item.text, "title text", 0, STORAGE_LIMITS.title_text), font_px: int(item.font_px, "title size", 8, 400), color: color(item.color, "title colour"),
    background: item.background === undefined ? null : color(item.background, "title background"), align: pick(item.align, "title alignment", ALIGNMENTS),
    y_milli: int(item.y_milli, "title position", 0, 1000), weight: pick(item.weight, "title weight", WEIGHTS) };
}
function readShape(value: unknown): ShapeSpec {
  const item = record(value, "shape", ["type", "fill", "stroke", "stroke_px", "radius_milli", "points", "inner_milli", "width_milli", "height_milli"]);
  const bounded = (key: keyof typeof SHAPE_LIMITS) => int(item[key], `shape ${key}`, ...SHAPE_LIMITS[key]);
  return { type: pick(item.type, "shape type", SHAPE_TYPES), fill: item.fill === undefined ? null : color(item.fill, "shape fill"), stroke: item.stroke === undefined ? null : color(item.stroke, "shape stroke"),
    stroke_px: bounded("stroke_px"), radius_milli: bounded("radius_milli"), points: bounded("points"), inner_milli: bounded("inner_milli"), width_milli: bounded("width_milli"), height_milli: bounded("height_milli") };
}
function readMask(value: unknown): ClipMask {
  const item = record(value, "mask", ["shape", "x_milli", "y_milli", "width_milli", "height_milli", "feather_milli", "rotation_millideg", "invert"]);
  return { shape: pick(item.shape, "mask shape", MASK_SHAPES), x_milli: int(item.x_milli, "mask x", ...PROPERTY_RANGES.mask_x_milli), y_milli: int(item.y_milli, "mask y", ...PROPERTY_RANGES.mask_y_milli),
    width_milli: int(item.width_milli, "mask width", ...PROPERTY_RANGES.mask_width_milli), height_milli: int(item.height_milli, "mask height", ...PROPERTY_RANGES.mask_height_milli),
    feather_milli: int(item.feather_milli, "mask feather", ...PROPERTY_RANGES.mask_feather_milli), rotation_millideg: int(item.rotation_millideg, "mask rotation", ...PROPERTY_RANGES.rotation_millideg),
    invert: bool(item.invert, "mask invert") };
}
function readMedia(value: unknown): TimelineMedia {
  const item = record(value, "media", ["id", "name", "size_bytes", "fingerprint", "duration_us", "width", "height", "has_video", "has_audio", "kind", "title", "shape"]);
  const media: TimelineMedia = { id: str(item.id, "media id", 1, STORAGE_LIMITS.id), name: str(item.name, "media name", 1, STORAGE_LIMITS.name),
    size_bytes: int(item.size_bytes, "media size", 0, Number.MAX_SAFE_INTEGER), fingerprint: str(item.fingerprint, "media fingerprint", 0, STORAGE_LIMITS.fingerprint),
    duration_us: int(item.duration_us, "media duration", 0, DAY), width: item.width === undefined ? null : int(item.width, "media width", 1, 16_384),
    height: item.height === undefined ? null : int(item.height, "media height", 1, 16_384), has_video: bool(item.has_video, "media video flag"), has_audio: bool(item.has_audio, "media audio flag") };
  if (item.kind !== undefined) media.kind = pick(item.kind, "media kind", MEDIA_KINDS);
  if (item.title !== undefined) media.title = readTitle(item.title);
  if (item.shape !== undefined) media.shape = readShape(item.shape);
  if (media.kind === "title" && !media.title) fail("title media", "has no title");
  if (media.kind === "shape" && !media.shape) fail("shape media", "has no shape");
  return media;
}
function readTrack(value: unknown): TimelineTrack {
  const item = record(value, "track", ["id", "kind", "name", ...TRACK_FLAGS]);
  const track: TimelineTrack = { id: str(item.id, "track id", 1, STORAGE_LIMITS.track_id), kind: pick(item.kind, "track kind", ["video", "audio"] as const), name: str(item.name, "track name", 1, STORAGE_LIMITS.track_name) };
  for (const flag of TRACK_FLAGS) if (item[flag] !== undefined) track[flag] = bool(item[flag], `track ${flag} flag`);
  return track;
}
function readEffect(value: unknown): ClipEffect {
  const item = record(value, "effect", ["id", "type", "enabled", "params"]);
  const type = pick(item.type, "effect type", EFFECT_TYPES);
  const params = record(item.params, "effect parameters", EFFECT_CATALOG[type].params.map((parameter) => parameter.key));
  const values: Record<string, number> = {};
  for (const parameter of EFFECT_CATALOG[type].params) if (params[parameter.key] !== undefined) values[parameter.key] = int(params[parameter.key], `effect ${parameter.key}`, parameter.min, parameter.max);
  return { id: str(item.id, "effect id", 1, STORAGE_LIMITS.id), type, enabled: bool(item.enabled, "effect switch"), params: values };
}
function readKeyframe(property: AnimatedProperty, value: unknown): Keyframe {
  const item = record(value, `${property} keyframe`, ["t_us", "value", "ease"]);
  const [minimum, maximum] = PROPERTY_RANGES[property];
  return { t_us: int(item.t_us, `${property} keyframe time`, 0, DAY), value: int(item.value, `${property} keyframe value`, minimum, maximum), ease: pick(item.ease, `${property} keyframe easing`, EASINGS) };
}
function readAnimation(value: unknown): ClipAnimation {
  const item = record(value, "animation", ANIMATED_PROPERTIES);
  const animation: ClipAnimation = {};
  for (const property of ANIMATED_PROPERTIES) if (item[property] !== undefined) animation[property] = list(item[property], `${property} keyframes`, MAX_KEYFRAMES).map((frame) => readKeyframe(property, frame));
  return animation;
}
function readClip(value: unknown): TimelineClip {
  const item = record(value, "clip", ["id", "media_id", "track", "start_us", "in_us", "out_us", "gain_milli", "opacity_milli", "transform", "effects", "transition_in", "fade_in_us", "fade_out_us", "animation", "mask", "matte"]);
  const transform = record(item.transform, "clip transform", ["x_milli", "y_milli", "scale_milli", "rotation_millideg"]);
  const transition = item.transition_in === undefined ? null : record(item.transition_in, "transition", ["type", "duration_us"]);
  const range = (property: AnimatedProperty) => PROPERTY_RANGES[property];
  const clip: TimelineClip = { id: str(item.id, "clip id", 1, STORAGE_LIMITS.id), media_id: str(item.media_id, "clip media", 1, STORAGE_LIMITS.id), track: int(item.track, "clip track", 0, STORAGE_LIMITS.tracks - 1),
    start_us: int(item.start_us, "clip start", 0, DAY), in_us: int(item.in_us, "clip in point", 0, DAY), out_us: int(item.out_us, "clip out point", 1, DAY),
    gain_milli: int(item.gain_milli, "clip gain", ...range("gain_milli")), opacity_milli: int(item.opacity_milli, "clip opacity", ...range("opacity_milli")),
    transform: { x_milli: int(transform.x_milli, "clip position", ...range("x_milli")), y_milli: int(transform.y_milli, "clip position", ...range("y_milli")),
      scale_milli: int(transform.scale_milli, "clip scale", ...range("scale_milli")), rotation_millideg: int(transform.rotation_millideg, "clip rotation", ...range("rotation_millideg")) },
    effects: list(item.effects, "clip effects", STORAGE_LIMITS.effects).map(readEffect),
    transition_in: transition === null ? null : { type: pick(transition.type, "transition type", TRANSITION_TYPES), duration_us: int(transition.duration_us, "transition length", 1, DAY) },
    fade_in_us: int(item.fade_in_us, "clip fade in", 0, DAY), fade_out_us: int(item.fade_out_us, "clip fade out", 0, DAY) };
  if (item.animation !== undefined) clip.animation = readAnimation(item.animation);
  if (item.mask !== undefined) clip.mask = readMask(item.mask);
  if (item.matte !== undefined) clip.matte = pick(item.matte, "matte mode", MATTE_MODES);
  return clip;
}
/** Reads a stored timeline strictly; anything outside the schema or the timeline invariants throws with the reason. */
export function fromStored(value: unknown): TimelineDocument {
  const item = record(value, "timeline", ["schema", "settings", "media", "tracks", "clips"]);
  if (item.schema !== TIMELINE_SCHEMA) fail("timeline", "uses an unknown schema");
  const settings = record(item.settings, "settings", ["width", "height", "fps_num", "fps_den", "sample_rate"]);
  const document: TimelineDocument = {
    schema: TIMELINE_SCHEMA,
    settings: { width: int(settings.width, "width", 2, 16_384), height: int(settings.height, "height", 2, 16_384), fps_num: int(settings.fps_num, "frame rate", 1, 1000),
      fps_den: int(settings.fps_den, "frame rate divisor", 1, 1001), sample_rate: int(settings.sample_rate, "sample rate", 8000, 192_000) },
    media: list(item.media, "media", STORAGE_LIMITS.media).map(readMedia),
    tracks: list(item.tracks, "tracks", STORAGE_LIMITS.tracks).map(readTrack),
    clips: list(item.clips, "clips", STORAGE_LIMITS.clips).map(readClip),
  };
  const problem = validateTimeline(document);
  if (problem) fail("timeline", problem.replace(/\.$/, ""));
  return document;
}
/** Why the current cut cannot be stored, or null. The editing model keeps a cut valid; this adds the record schema's counts and lengths. */
export function storedProblem(document: TimelineDocument): string | null {
  const problem = validateTimeline(document);
  if (problem) return problem;
  if (document.media.length > STORAGE_LIMITS.media) return `A project record holds at most ${STORAGE_LIMITS.media} media entries.`;
  if (document.clips.length > STORAGE_LIMITS.clips) return `A project record holds at most ${STORAGE_LIMITS.clips} clips.`;
  if (document.tracks.length > STORAGE_LIMITS.tracks) return `A project record holds at most ${STORAGE_LIMITS.tracks} tracks.`;
  for (const media of document.media) {
    if (!media.name.length || media.name.length > STORAGE_LIMITS.name) return `The media name "${media.name.slice(0, 40)}…" must have 1 to ${STORAGE_LIMITS.name} characters.`;
    if (media.id.length > STORAGE_LIMITS.id || media.fingerprint.length > STORAGE_LIMITS.fingerprint) return `Media ${media.name} has an identity the record cannot hold.`;
  }
  try { fromStored(toStored(document)); } catch (error) { return error instanceof Error ? error.message : "The cut cannot be stored."; }
  return null;
}
