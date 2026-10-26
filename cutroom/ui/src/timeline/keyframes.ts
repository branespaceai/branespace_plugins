import { DEFAULT_MASK, type ClipMask } from "./effects";
import type { ClipTransform, TimelineClip } from "./model";

/**
 * Keyframe animation of clip properties. A keyframe holds an integer clip-relative time in microseconds, an integer
 * value in the property's own unit and the easing of the segment that leaves it, so documents stay integer-only JSON.
 */
export type AnimatedProperty = "x_milli" | "y_milli" | "scale_milli" | "rotation_millideg" | "opacity_milli" | "gain_milli"
  | "mask_x_milli" | "mask_y_milli" | "mask_width_milli" | "mask_height_milli" | "mask_feather_milli";
export type MaskProperty = Extract<AnimatedProperty, `mask_${string}`>;
export type Easing = "linear" | "ease_in_out";
export interface Keyframe { t_us: number; value: number; ease: Easing }
/** Keyframes per property; a property without an entry keeps its static value. Lists are sorted and never empty. */
export type ClipAnimation = Partial<Record<AnimatedProperty, Keyframe[]>>;
export const ANIMATED_PROPERTIES: readonly AnimatedProperty[] = ["x_milli", "y_milli", "scale_milli", "rotation_millideg", "opacity_milli", "gain_milli",
  "mask_x_milli", "mask_y_milli", "mask_width_milli", "mask_height_milli", "mask_feather_milli"];
export const TRANSFORM_PROPERTIES: readonly AnimatedProperty[] = ["x_milli", "y_milli", "scale_milli", "rotation_millideg"];
export const MASK_PROPERTIES: readonly MaskProperty[] = ["mask_x_milli", "mask_y_milli", "mask_width_milli", "mask_height_milli", "mask_feather_milli"];
export const PROPERTY_LABELS: Record<AnimatedProperty, string> = {
  x_milli: "Position X", y_milli: "Position Y", scale_milli: "Scale", rotation_millideg: "Rotation", opacity_milli: "Opacity", gain_milli: "Audio gain",
  mask_x_milli: "Mask X", mask_y_milli: "Mask Y", mask_width_milli: "Mask width", mask_height_milli: "Mask height", mask_feather_milli: "Mask feather",
};
/** Keyframe value bounds per property, in the property's unit. Rotation may spin ten turns either way; mask fields are thousandths of the clip's frame. */
export const PROPERTY_RANGES: Record<AnimatedProperty, readonly [number, number]> = {
  x_milli: [-2000, 2000], y_milli: [-2000, 2000], scale_milli: [1, 10_000], rotation_millideg: [-3_600_000, 3_600_000], opacity_milli: [0, 1000], gain_milli: [0, 2000],
  mask_x_milli: [-1000, 1000], mask_y_milli: [-1000, 1000], mask_width_milli: [0, 2000], mask_height_milli: [0, 2000], mask_feather_milli: [0, 1000],
};
/** Per property; eleven properties at the limit stay near 17 KiB, inside the 64 KiB record budget the document check enforces. */
export const MAX_KEYFRAMES = 32;
/** Dense sampling step for gain ramps where the curve bends (eased segments, fades over a changing gain). */
const DENSE_STEP_US = 25_000;

export function isAnimatedProperty(value: unknown): value is AnimatedProperty { return typeof value === "string" && (ANIMATED_PROPERTIES as readonly string[]).includes(value); }
export function isTransformProperty(property: AnimatedProperty): property is keyof ClipTransform { return (TRANSFORM_PROPERTIES as readonly string[]).includes(property); }
export function isMaskProperty(property: AnimatedProperty): property is MaskProperty { return (MASK_PROPERTIES as readonly string[]).includes(property); }
/** The mask field a mask property animates. */
export function maskField(property: MaskProperty): "x_milli" | "y_milli" | "width_milli" | "height_milli" | "feather_milli" { return property.slice(5) as ReturnType<typeof maskField>; }
function clipLength(clip: Pick<TimelineClip, "in_us" | "out_us">): number { return clip.out_us - clip.in_us; }
export function clampValue(property: AnimatedProperty, value: number): number {
  const [min, max] = PROPERTY_RANGES[property];
  return Math.max(min, Math.min(max, Math.round(value)));
}
/** A property's static value, read from the transform, the mask or the clip levels. */
export function staticValue(clip: TimelineClip, property: AnimatedProperty): number {
  if (isMaskProperty(property)) return (clip.mask ?? DEFAULT_MASK)[maskField(property)];
  return isTransformProperty(property) ? clip.transform[property] : clip[property];
}
/** The clip's mask at a timeline time, with animated fields evaluated; null when the clip has no mask. */
export function clipMaskAt(clip: TimelineClip, timeline_us: number): ClipMask | null {
  if (!clip.mask) return null;
  if (!MASK_PROPERTIES.some((property) => isAnimated(clip, property))) return clip.mask;
  const mask = { ...clip.mask };
  for (const property of MASK_PROPERTIES) mask[maskField(property)] = clipValueAt(clip, property, timeline_us);
  return mask;
}
/** The property's keyframes, or null when it is not animated. */
export function keyframesOf(clip: TimelineClip, property: AnimatedProperty): readonly Keyframe[] | null {
  const frames = clip.animation?.[property];
  return frames && frames.length ? frames : null;
}
export function isAnimated(clip: TimelineClip, property: AnimatedProperty): boolean { return keyframesOf(clip, property) !== null; }
/** Animated properties of a clip in the fixed property order. */
export function animatedProperties(clip: TimelineClip): AnimatedProperty[] { return ANIMATED_PROPERTIES.filter((property) => isAnimated(clip, property)); }
/** Keyframe time inside the clip for a timeline time, clamped to the clip. */
export function localKeyframeTime(clip: TimelineClip, timeline_us: number): number {
  return Math.max(0, Math.min(clipLength(clip), Math.round(timeline_us - clip.start_us)));
}
function smoothstep(progress: number): number { return progress * progress * (3 - 2 * progress); }
/** The value of a sorted keyframe list at a clip-relative time: held outside the first and last keyframes, interpolated between. */
export function interpolate(frames: readonly Keyframe[], t_us: number): number {
  const first = frames[0]!; const last = frames[frames.length - 1]!;
  if (t_us <= first.t_us) return first.value;
  if (t_us >= last.t_us) return last.value;
  let index = 1;
  while (frames[index]!.t_us <= t_us) index++;
  const from = frames[index - 1]!; const to = frames[index]!;
  const progress = (t_us - from.t_us) / (to.t_us - from.t_us);
  const eased = from.ease === "ease_in_out" ? smoothstep(progress) : progress;
  return Math.round(from.value + (to.value - from.value) * eased);
}
/** A property's value at a timeline time: its keyframes when animated, otherwise the static field. */
export function clipValueAt(clip: TimelineClip, property: AnimatedProperty, timeline_us: number): number {
  const frames = keyframesOf(clip, property);
  return frames ? interpolate(frames, timeline_us - clip.start_us) : staticValue(clip, property);
}
/** The clip's transform at a timeline time; the static transform object itself when no transform property is animated. */
export function clipTransformAt(clip: TimelineClip, timeline_us: number): ClipTransform {
  if (!TRANSFORM_PROPERTIES.some((property) => isAnimated(clip, property))) return clip.transform;
  return { x_milli: clipValueAt(clip, "x_milli", timeline_us), y_milli: clipValueAt(clip, "y_milli", timeline_us),
    scale_milli: clipValueAt(clip, "scale_milli", timeline_us), rotation_millideg: clipValueAt(clip, "rotation_millideg", timeline_us) };
}
/** Whether a clip can be heard at all: a positive static gain, or an animated gain with any positive keyframe. */
export function clipHasGain(clip: TimelineClip): boolean {
  const frames = keyframesOf(clip, "gain_milli");
  return frames ? frames.some((frame) => frame.value > 0) : clip.gain_milli > 0;
}
/** Multiplier of the clip's fades at a clip-relative time, for opacity and gain alike. */
export function fadeFactor(clip: TimelineClip, local_us: number): number {
  const length = clipLength(clip);
  let factor = 1;
  if (clip.fade_in_us > 0 && local_us < clip.fade_in_us) factor *= Math.max(0, local_us / clip.fade_in_us);
  if (clip.fade_out_us > 0 && length - local_us < clip.fade_out_us) factor *= Math.max(0, (length - local_us) / clip.fade_out_us);
  return factor;
}
/** The gain level at a clip-relative time (1 is unity): the keyframed or static gain times the fades. */
export function gainAt(clip: TimelineClip, local_us: number): number {
  const inside = Math.max(0, Math.min(clipLength(clip), local_us));
  return (clipValueAt(clip, "gain_milli", clip.start_us + inside) / 1000) * fadeFactor(clip, inside);
}
export interface GainPoint { t_us: number; level: number }
/** Whether the gain curve is not a straight line between two neighbouring breakpoints: an eased segment, or a fade over a changing gain. */
function bends(clip: TimelineClip, frames: readonly Keyframe[], from_us: number, to_us: number): boolean {
  const mid = (from_us + to_us) / 2;
  let index = -1;
  for (let candidate = 0; candidate < frames.length; candidate++) if (frames[candidate]!.t_us <= mid) index = candidate;
  if (index < 0 || index >= frames.length - 1) return false;
  const from = frames[index]!; const to = frames[index + 1]!;
  if (from.value === to.value) return false;
  if (from.ease !== "linear") return true;
  const length = clipLength(clip);
  return (clip.fade_in_us > 0 && mid < clip.fade_in_us) || (clip.fade_out_us > 0 && mid > length - clip.fade_out_us);
}
/**
 * The gain curve as a polyline for Web Audio linear ramps: every breakpoint (clip edges, fade edges, keyframes) plus dense
 * samples where the curve bends. Playback and the offline mix schedule the same points, so they agree.
 */
export function gainEnvelope(clip: TimelineClip, step_us = DENSE_STEP_US): GainPoint[] {
  const length = clipLength(clip);
  const frames = keyframesOf(clip, "gain_milli") ?? [];
  const times = new Set<number>([0, length]);
  if (clip.fade_in_us > 0) times.add(clip.fade_in_us);
  if (clip.fade_out_us > 0) times.add(length - clip.fade_out_us);
  for (const frame of frames) if (frame.t_us >= 0 && frame.t_us <= length) times.add(frame.t_us);
  const breaks = [...times].sort((left, right) => left - right);
  const points: GainPoint[] = [];
  for (let index = 0; index < breaks.length; index++) {
    const at = breaks[index]!;
    points.push({ t_us: at, level: gainAt(clip, at) });
    const next = breaks[index + 1];
    if (next === undefined || !bends(clip, frames, at, next)) continue;
    for (let sample = at + step_us; sample < next; sample += step_us) points.push({ t_us: sample, level: gainAt(clip, sample) });
  }
  return points;
}

/** Returns the first invariant an animation map breaks for a clip of the given length, or null when it is sound. */
export function validateAnimation(animation: unknown, duration_us: number): string | null {
  if (animation === undefined) return null;
  if (!animation || typeof animation !== "object" || Array.isArray(animation)) return "has an invalid animation";
  for (const [key, frames] of Object.entries(animation as Record<string, unknown>)) {
    if (!isAnimatedProperty(key)) return `animates an unknown property ${key}`;
    if (!Array.isArray(frames) || frames.length === 0) return `has an empty keyframe list for ${key}`;
    if (frames.length > MAX_KEYFRAMES) return `has more than ${MAX_KEYFRAMES} keyframes for ${key}`;
    const [min, max] = PROPERTY_RANGES[key];
    let previous = -1;
    for (const frame of frames as unknown[]) {
      if (!frame || typeof frame !== "object") return `has an invalid ${key} keyframe`;
      const { t_us, value, ease } = frame as Partial<Keyframe>;
      if (!Number.isSafeInteger(t_us) || t_us! < 0 || t_us! > duration_us) return `has a ${key} keyframe outside the clip`;
      if (t_us! <= previous) return `has ${key} keyframes out of order`;
      previous = t_us!;
      if (!Number.isSafeInteger(value) || value! < min || value! > max) return `has a ${key} keyframe value out of range`;
      if (ease !== "linear" && ease !== "ease_in_out") return `has a ${key} keyframe with an unknown easing`;
    }
  }
  return null;
}

/** Sets the value of the keyframe at a time, keeping its easing, or inserts a linear keyframe there. */
export function setKeyframeValue(frames: readonly Keyframe[], t_us: number, value: number): Keyframe[] {
  const existing = frames.find((frame) => frame.t_us === t_us);
  const frame: Keyframe = { t_us, value, ease: existing?.ease ?? "linear" };
  return [...frames.filter((item) => item.t_us !== t_us), frame].sort((left, right) => left.t_us - right.t_us);
}
export function removeKeyframeAt(frames: readonly Keyframe[], t_us: number): Keyframe[] { return frames.filter((frame) => frame.t_us !== t_us); }
/** Moves one keyframe to another time; null when no keyframe is at the origin or another one already holds the target. */
export function moveKeyframeTo(frames: readonly Keyframe[], from_us: number, to_us: number): Keyframe[] | null {
  const moving = frames.find((frame) => frame.t_us === from_us);
  if (!moving) return null;
  if (from_us === to_us) return [...frames];
  if (frames.some((frame) => frame.t_us === to_us)) return null;
  return [...frames.filter((frame) => frame.t_us !== from_us), { ...moving, t_us: to_us }].sort((left, right) => left.t_us - right.t_us);
}
/** The next keyframe after (direction 1) or before (direction -1) a clip-relative time, or null at the ends. */
export function neighbourKeyframe(frames: readonly Keyframe[], t_us: number, direction: 1 | -1): Keyframe | null {
  if (direction === 1) return frames.find((frame) => frame.t_us > t_us) ?? null;
  for (let index = frames.length - 1; index >= 0; index--) if (frames[index]!.t_us < t_us) return frames[index]!;
  return null;
}
/**
 * Keeps keyframes glued to the clip's content through trims and splits: shifts every time, then folds keyframes that fall
 * outside the new length into boundary keyframes holding the curve's value there, so what remains plays unchanged.
 */
export function fitKeyframes(frames: readonly Keyframe[], shift_us: number, duration_us: number): Keyframe[] {
  const shifted = frames.map((frame) => ({ ...frame, t_us: frame.t_us + shift_us }));
  const inside = shifted.filter((frame) => frame.t_us >= 0 && frame.t_us <= duration_us);
  if (inside.length === shifted.length) return shifted;
  const fitted = [...inside];
  if (shifted.some((frame) => frame.t_us < 0) && !inside.some((frame) => frame.t_us === 0)) {
    const before = shifted.filter((frame) => frame.t_us < 0).pop()!;
    fitted.unshift({ t_us: 0, value: interpolate(shifted, 0), ease: before.ease });
  }
  if (shifted.some((frame) => frame.t_us > duration_us) && !inside.some((frame) => frame.t_us === duration_us)) {
    fitted.push({ t_us: duration_us, value: interpolate(shifted, duration_us), ease: "linear" });
  }
  return fitted;
}
/** Applies `fitKeyframes` to every animated property; an animation left without properties disappears. */
export function fitAnimation(animation: ClipAnimation | undefined, shift_us: number, duration_us: number): ClipAnimation | undefined {
  if (!animation) return undefined;
  const fitted: ClipAnimation = {};
  for (const property of ANIMATED_PROPERTIES) {
    const frames = animation[property];
    if (frames?.length) fitted[property] = fitKeyframes(frames, shift_us, duration_us);
  }
  return Object.keys(fitted).length ? fitted : undefined;
}
