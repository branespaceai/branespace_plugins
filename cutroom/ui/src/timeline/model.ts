import { EFFECT_CATALOG, HEX_COLOR, MASK_SHAPES, MATTE_MODES, SHAPE_LIMITS, SHAPE_TYPES, TRANSITION_LABELS, clampParams, type ClipMask, type EffectType, type MatteMode, type ShapeSpec, type TitleSpec, type TransitionType } from "./effects";
import { validateAnimation, type ClipAnimation } from "./keyframes";

/** Timeline document: integer microseconds and thousandths only, so it can cross the bridge and fit a record. */
export const TIMELINE_SCHEMA = "cutroom.project.timeline.v1";
export const MAX_DOCUMENT_BYTES = 65_536;
export interface ClipTransform { x_milli: number; y_milli: number; scale_milli: number; rotation_millideg: number }
export interface ClipEffect { id: string; type: EffectType; enabled: boolean; params: Record<string, number> }
export interface ClipTransition { type: TransitionType; duration_us: number }
export const IDENTITY_TRANSFORM: ClipTransform = { x_milli: 0, y_milli: 0, scale_milli: 1000, rotation_millideg: 0 };

export interface TimelineSettings { width: number; height: number; fps_num: number; fps_den: number; sample_rate: number }
/** `file` is a demuxed MP4, MOV or M4A; `image` a still with no length of its own; `audio` a decoded plain audio file; `title` and `shape` live in the document. */
export type MediaKind = "file" | "title" | "image" | "audio" | "shape";
export const MEDIA_KINDS: readonly MediaKind[] = ["file", "title", "image", "audio", "shape"];
export interface TimelineMedia {
  id: string; name: string; size_bytes: number; fingerprint: string; duration_us: number;
  width: number | null; height: number | null; has_video: boolean; has_audio: boolean;
  kind?: MediaKind; title?: TitleSpec; shape?: ShapeSpec;
}
/** Track flags are optional so older documents stay valid; a missing flag means false. */
export type TrackFlag = "hidden" | "muted" | "locked";
export interface TimelineTrack { id: string; kind: "video" | "audio"; name: string; hidden?: boolean; muted?: boolean; locked?: boolean }
export function trackFlag(document: TimelineDocument, track: number, flag: TrackFlag): boolean { return document.tracks[track]?.[flag] === true; }
export interface TimelineClip {
  id: string; media_id: string; track: number; start_us: number; in_us: number; out_us: number;
  gain_milli: number; opacity_milli: number;
  transform: ClipTransform; effects: ClipEffect[]; transition_in: ClipTransition | null;
  fade_in_us: number; fade_out_us: number;
  /** Keyframes per animated property; absent when every property is static. */
  animation?: ClipAnimation;
  /** A rectangle or ellipse in the clip's own frame that limits what shows; absent means the whole clip. */
  mask?: ClipMask;
  /** The clip directly above as a track matte; absent means none. */
  matte?: MatteMode;
}
export function defaultClipFields(): Pick<TimelineClip, "gain_milli" | "opacity_milli" | "transform" | "effects" | "transition_in" | "fade_in_us" | "fade_out_us"> {
  return { gain_milli: 1000, opacity_milli: 1000, transform: { ...IDENTITY_TRANSFORM }, effects: [], transition_in: null, fade_in_us: 0, fade_out_us: 0 };
}
export function isTitleMedia(media: TimelineMedia | undefined | null): boolean { return media?.kind === "title"; }
/** Titles and shapes are drawn from the document; they have no file, never go offline and need no decoder. */
export function isGenerated(media: TimelineMedia | undefined | null): boolean { return media?.kind === "title" || media?.kind === "shape"; }
export interface TimelineDocument {
  schema: typeof TIMELINE_SCHEMA;
  settings: TimelineSettings;
  media: TimelineMedia[];
  tracks: TimelineTrack[];
  clips: TimelineClip[];
}

export const DEFAULT_TRACKS: TimelineTrack[] = [
  { id: "v2", kind: "video", name: "V2" }, { id: "v1", kind: "video", name: "V1" },
  { id: "a1", kind: "audio", name: "A1" }, { id: "a2", kind: "audio", name: "A2" },
];

export function emptyTimeline(settings?: Partial<TimelineSettings>): TimelineDocument {
  return {
    schema: TIMELINE_SCHEMA,
    settings: { width: 1920, height: 1080, fps_num: 30, fps_den: 1, sample_rate: 48000, ...settings },
    media: [], tracks: DEFAULT_TRACKS.map((track) => ({ ...track })), clips: [],
  };
}
export function clipDuration(clip: Pick<TimelineClip, "in_us" | "out_us">): number { return clip.out_us - clip.in_us; }
export function clipEnd(clip: TimelineClip): number { return clip.start_us + clipDuration(clip); }
export function timelineDuration(document: TimelineDocument): number {
  return document.clips.reduce((longest, clip) => Math.max(longest, clipEnd(clip)), 0);
}
export function frameDuration(settings: TimelineSettings): number {
  return Math.round((1_000_000 * settings.fps_den) / settings.fps_num);
}
/** Snaps a time to the project's frame grid. */
export function toFrameGrid(time_us: number, settings: TimelineSettings): number {
  const frame = frameDuration(settings);
  return Math.max(0, Math.round(time_us / frame) * frame);
}
export function clipsOnTrack(document: TimelineDocument, track: number): TimelineClip[] {
  return document.clips.filter((clip) => clip.track === track).sort((left, right) => left.start_us - right.start_us);
}
export function clipAt(document: TimelineDocument, track: number, time_us: number): TimelineClip | null {
  return document.clips.find((clip) => clip.track === track && clip.start_us <= time_us && time_us < clipEnd(clip)) ?? null;
}
/** The topmost video clip showing at the time (tracks are listed top first). */
export function videoClipAt(document: TimelineDocument, time_us: number): TimelineClip | null {
  for (let track = 0; track < document.tracks.length; track++) {
    if (document.tracks[track]!.kind !== "video") continue;
    const clip = clipAt(document, track, time_us);
    if (clip) return clip;
  }
  return null;
}
export function serializedSize(document: TimelineDocument): number { return new TextEncoder().encode(JSON.stringify(document)).length; }

function integer(value: unknown, minimum = 0): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= minimum;
}
/** Returns the first invariant the document breaks, or null when it is sound. */
export function validateTimeline(document: TimelineDocument): string | null {
  if (document.schema !== TIMELINE_SCHEMA) return "Unknown timeline schema.";
  const { settings } = document;
  if (!integer(settings.width, 2) || !integer(settings.height, 2) || !integer(settings.fps_num, 1) || !integer(settings.fps_den, 1) || !integer(settings.sample_rate, 8000)) return "Settings must be positive integers.";
  const mediaIds = new Set(document.media.map((media) => media.id));
  if (mediaIds.size !== document.media.length) return "Media ids must be unique.";
  for (const media of document.media) if (media.kind !== undefined && !MEDIA_KINDS.includes(media.kind)) return `Media ${media.id} has an unknown kind.`;
  for (const track of document.tracks) {
    if ((track.kind !== "video" && track.kind !== "audio") || typeof track.name !== "string") return "Tracks must declare a kind and a name.";
    for (const flag of ["hidden", "muted", "locked"] as const) if (track[flag] !== undefined && typeof track[flag] !== "boolean") return `Track ${track.name} has an invalid ${flag} flag.`;
  }
  const clipIds = new Set<string>();
  for (const clip of document.clips) {
    if (clipIds.has(clip.id)) return "Clip ids must be unique.";
    clipIds.add(clip.id);
    if (!mediaIds.has(clip.media_id)) return `Clip ${clip.id} references unknown media.`;
    if (!integer(clip.track) || clip.track >= document.tracks.length) return `Clip ${clip.id} is on an unknown track.`;
    if (!integer(clip.start_us) || !integer(clip.in_us) || !integer(clip.out_us, 1) || clip.in_us >= clip.out_us) return `Clip ${clip.id} has an invalid range.`;
    if (!integer(clip.gain_milli) || !integer(clip.opacity_milli) || clip.opacity_milli > 1000) return `Clip ${clip.id} has invalid levels.`;
    const media = document.media.find((item) => item.id === clip.media_id)!;
    if (media.duration_us > 0 && clip.out_us > media.duration_us) return `Clip ${clip.id} runs past its media.`;
    const transform = clip.transform;
    if (!transform || ![transform.x_milli, transform.y_milli, transform.rotation_millideg].every((value) => Number.isSafeInteger(value))
      || !integer(transform.scale_milli, 1) || transform.scale_milli > 10_000 || Math.abs(transform.x_milli) > 2000 || Math.abs(transform.y_milli) > 2000) return `Clip ${clip.id} has an invalid transform.`;
    if (!Array.isArray(clip.effects) || clip.effects.length > 16) return `Clip ${clip.id} has too many effects.`;
    for (const effect of clip.effects) {
      if (!(effect.type in EFFECT_CATALOG) || typeof effect.id !== "string" || typeof effect.enabled !== "boolean") return `Clip ${clip.id} has an unknown effect.`;
      const clamped = clampParams(effect.type, effect.params);
      if (Object.keys(clamped).some((key) => clamped[key] !== effect.params[key])) return `Clip ${clip.id} has an effect parameter out of range.`;
    }
    if (!integer(clip.fade_in_us) || !integer(clip.fade_out_us) || clip.fade_in_us + clip.fade_out_us > clipDuration(clip)) return `Clip ${clip.id} fades longer than it lasts.`;
    const animation = validateAnimation(clip.animation, clipDuration(clip));
    if (animation) return `Clip ${clip.id} ${animation}.`;
    if (clip.transition_in !== null) {
      if (!(clip.transition_in.type in TRANSITION_LABELS) || !integer(clip.transition_in.duration_us, 1) || clip.transition_in.duration_us > clipDuration(clip)) return `Clip ${clip.id} has an invalid transition.`;
    }
    if (media.kind === "title") {
      const title = media.title;
      if (!title || typeof title.text !== "string" || title.text.length > 400 || !integer(title.font_px, 8) || title.font_px > 400
        || !HEX_COLOR.test(title.color) || (title.background !== null && !HEX_COLOR.test(title.background))
        || !["left", "center", "right"].includes(title.align) || !integer(title.y_milli) || title.y_milli > 1000) return `Title ${media.id} is invalid.`;
    }
    if (media.kind === "shape") {
      const shape = media.shape;
      if (!shape || !SHAPE_TYPES.includes(shape.type) || (shape.fill !== null && !HEX_COLOR.test(shape.fill)) || (shape.stroke !== null && !HEX_COLOR.test(shape.stroke))
        || (Object.keys(SHAPE_LIMITS) as (keyof typeof SHAPE_LIMITS)[]).some((key) => !Number.isSafeInteger(shape[key]) || shape[key] < SHAPE_LIMITS[key][0] || shape[key] > SHAPE_LIMITS[key][1])) return `Shape ${media.id} is invalid.`;
    }
    if (clip.mask !== undefined) {
      const mask = clip.mask;
      if (!mask || !MASK_SHAPES.includes(mask.shape) || !Number.isSafeInteger(mask.x_milli) || Math.abs(mask.x_milli) > 1000 || !Number.isSafeInteger(mask.y_milli) || Math.abs(mask.y_milli) > 1000
        || !integer(mask.width_milli) || mask.width_milli > 2000 || !integer(mask.height_milli) || mask.height_milli > 2000 || !integer(mask.feather_milli) || mask.feather_milli > 1000
        || !Number.isSafeInteger(mask.rotation_millideg) || Math.abs(mask.rotation_millideg) > 3_600_000 || typeof mask.invert !== "boolean") return `Clip ${clip.id} has an invalid mask.`;
    }
    if (clip.matte !== undefined && !MATTE_MODES.includes(clip.matte)) return `Clip ${clip.id} has an unknown matte mode.`;
  }
  for (let track = 0; track < document.tracks.length; track++) {
    const ordered = clipsOnTrack(document, track);
    for (let index = 1; index < ordered.length; index++) {
      if (ordered[index]!.start_us < clipEnd(ordered[index - 1]!)) return `Clips overlap on ${document.tracks[track]!.name}.`;
    }
  }
  if (serializedSize(document) > MAX_DOCUMENT_BYTES) return "The timeline exceeds the 64 KiB record budget.";
  return null;
}
