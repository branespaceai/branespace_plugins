import { DEFAULT_MASK, SHAPE_LABELS, SHAPE_LIMITS, clampParams, defaultParams, type ClipMask, type EffectType, type MatteMode, type ShapeSpec, type TitleSpec, type TransitionType } from "./effects";
import { clipDuration, clipEnd, clipsOnTrack, defaultClipFields, frameDuration, toFrameGrid, type ClipTransform, type TimelineClip, type TimelineDocument, type TimelineMedia, type TimelineTrack } from "./model";
import { ANIMATED_PROPERTIES, PROPERTY_RANGES, clampValue, fitAnimation, interpolate, isMaskProperty, isTransformProperty, keyframesOf, localKeyframeTime, maskField, moveKeyframeTo, removeKeyframeAt, setKeyframeValue, staticValue,
  type AnimatedProperty, type ClipAnimation, type Easing, type Keyframe } from "./keyframes";

export type OperationResult = { ok: true; document: TimelineDocument; clipId?: string } | { ok: false; reason: string };
/** Editable clip properties as the inspector sends them. */
export type ClipPatch = Partial<Pick<TimelineClip, "gain_milli" | "opacity_milli" | "fade_in_us" | "fade_out_us" | "transition_in">>
  & { transform?: Partial<ClipTransform>; mask?: Partial<ClipMask> | null; matte?: MatteMode | null };
const MIN_CLIP_US = 1;
const DEFAULT_TITLE_US = 5_000_000;

/** A fresh id for a clip, a media entry or an effect. */
export function newId(prefix: string): string { return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`; }
/** The refusal for edits on a locked track, or null when the track accepts edits. */
function lockedReason(document: TimelineDocument, track: number): string | null {
  const info = document.tracks[track];
  return info?.locked ? `${info.name} is locked.` : null;
}
/** The clip to edit, or the reason it cannot be edited. */
function editableClip(document: TimelineDocument, clipId: string): { clip: TimelineClip } | { reason: string } {
  const clip = document.clips.find((item) => item.id === clipId);
  if (!clip) return { reason: "Unknown clip." };
  const locked = lockedReason(document, clip.track);
  return locked ? { reason: locked } : { clip };
}
/** Sets a track's hidden, muted or locked flags; false flags are dropped so documents stay small. */
export function setTrackFlags(document: TimelineDocument, track: number, patch: Partial<Pick<TimelineTrack, "hidden" | "muted" | "locked">>): OperationResult {
  const info = document.tracks[track];
  if (!info) return { ok: false, reason: "Unknown track." };
  const next: TimelineTrack = { ...info, ...patch };
  for (const flag of ["hidden", "muted", "locked"] as const) if (next[flag] !== true) delete next[flag];
  return { ok: true, document: { ...document, tracks: document.tracks.map((item, index) => index === track ? next : item) } };
}
function replaceClip(document: TimelineDocument, clip: TimelineClip): TimelineDocument {
  return { ...document, clips: document.clips.map((item) => item.id === clip.id ? clip : item) };
}
/** The clip with its animation replaced; an empty animation leaves the field out so documents stay small. */
function withAnimation(clip: TimelineClip, animation: ClipAnimation | undefined): TimelineClip {
  const next = { ...clip };
  if (animation && Object.keys(animation).length) next.animation = animation; else delete next.animation;
  return next;
}
function withKeyframes(clip: TimelineClip, property: AnimatedProperty, frames: readonly Keyframe[] | null): TimelineClip {
  const animation: ClipAnimation = { ...clip.animation };
  if (frames && frames.length) animation[property] = [...frames]; else delete animation[property];
  return withAnimation(clip, animation);
}
/** The clip with a property's static value replaced, within the property's range. */
function withStaticValue(clip: TimelineClip, property: AnimatedProperty, value: number): TimelineClip {
  const clamped = clampValue(property, value);
  if (isMaskProperty(property)) return { ...clip, mask: { ...(clip.mask ?? DEFAULT_MASK), [maskField(property)]: clamped } };
  if (isTransformProperty(property)) return { ...clip, transform: { ...clip.transform, [property]: clamped } };
  return { ...clip, [property]: clamped };
}
/** A mask with every number inside its range. */
function clampMask(mask: ClipMask): ClipMask {
  const clamp = (value: number, [min, max]: readonly [number, number]) => Math.max(min, Math.min(max, Math.round(value)));
  return { ...mask, x_milli: clamp(mask.x_milli, PROPERTY_RANGES.mask_x_milli), y_milli: clamp(mask.y_milli, PROPERTY_RANGES.mask_y_milli),
    width_milli: clamp(mask.width_milli, PROPERTY_RANGES.mask_width_milli), height_milli: clamp(mask.height_milli, PROPERTY_RANGES.mask_height_milli),
    feather_milli: clamp(mask.feather_milli, PROPERTY_RANGES.mask_feather_milli), rotation_millideg: clamp(mask.rotation_millideg, PROPERTY_RANGES.rotation_millideg) };
}
/** Fades and the transition into the clip, fitted to its length: a cut or a trim never leaves one longer than the clip it is on. */
function fitted(clip: TimelineClip): TimelineClip {
  const duration = clipDuration(clip);
  const fade_in_us = Math.min(clip.fade_in_us, duration);
  const fade_out_us = Math.min(clip.fade_out_us, duration - fade_in_us);
  const transition_in = clip.transition_in && clip.transition_in.duration_us > duration ? { ...clip.transition_in, duration_us: Math.max(1, duration) } : clip.transition_in;
  return fade_in_us === clip.fade_in_us && fade_out_us === clip.fade_out_us && transition_in === clip.transition_in ? clip : { ...clip, fade_in_us, fade_out_us, transition_in };
}
/** Whether a span is free on the track, ignoring one clip. */
export function spanIsFree(document: TimelineDocument, track: number, start_us: number, end_us: number, ignoreId?: string): boolean {
  return !document.clips.some((clip) => clip.track === track && clip.id !== ignoreId && clip.start_us < end_us && start_us < clipEnd(clip));
}
/** Nearest free start for a span of the given length around the wanted start, or null when nothing fits. */
export function nearestFreeStart(document: TimelineDocument, track: number, wanted_us: number, length_us: number, ignoreId?: string): number | null {
  if (spanIsFree(document, track, wanted_us, wanted_us + length_us, ignoreId)) return wanted_us;
  const candidates: number[] = [0];
  for (const clip of clipsOnTrack(document, track)) {
    if (clip.id === ignoreId) continue;
    candidates.push(clipEnd(clip), Math.max(0, clip.start_us - length_us));
  }
  const free = candidates.filter((start) => spanIsFree(document, track, start, start + length_us, ignoreId));
  if (!free.length) return null;
  return free.reduce((best, start) => Math.abs(start - wanted_us) < Math.abs(best - wanted_us) ? start : best);
}
export function registerMedia(document: TimelineDocument, media: TimelineMedia): TimelineDocument {
  if (document.media.some((item) => item.id === media.id)) return document;
  return { ...document, media: [...document.media, media] };
}
/** Adds a whole media file as a clip at the wanted time, moving to the nearest free spot on that track. */
export function addClip(document: TimelineDocument, media: TimelineMedia, track: number, wanted_us: number): OperationResult {
  const trackInfo = document.tracks[track];
  if (!trackInfo) return { ok: false, reason: "Unknown track." };
  if (trackInfo.kind === "video" && !media.has_video) return { ok: false, reason: "Audio-only media goes on an audio track." };
  if (trackInfo.kind === "audio" && !media.has_audio) return { ok: false, reason: "This media has no audio track." };
  const locked = lockedReason(document, track);
  if (locked) return { ok: false, reason: locked };
  const length = Math.max(MIN_CLIP_US, media.duration_us > 0 ? media.duration_us : DEFAULT_TITLE_US);
  const start = nearestFreeStart(document, track, toFrameGrid(wanted_us, document.settings), length);
  if (start === null) return { ok: false, reason: "No room for this clip on that track." };
  const clip: TimelineClip = { id: newId("clip"), media_id: media.id, track, start_us: start, in_us: 0, out_us: length, ...defaultClipFields() };
  return { ok: true, document: { ...registerMedia(document, media), clips: [...document.clips, clip] }, clipId: clip.id };
}
export function moveClip(document: TimelineDocument, clipId: string, wanted_us: number, track?: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const target = track ?? clip.track;
  const trackInfo = document.tracks[target];
  if (!trackInfo) return { ok: false, reason: "Unknown track." };
  const locked = lockedReason(document, target);
  if (locked) return { ok: false, reason: locked };
  if (trackInfo.kind !== document.tracks[clip.track]!.kind) return { ok: false, reason: "Clips stay on their kind of track." };
  const start = nearestFreeStart(document, target, toFrameGrid(wanted_us, document.settings), clipDuration(clip), clipId);
  if (start === null) return { ok: false, reason: "No room for this clip there." };
  return { ok: true, document: replaceClip(document, { ...clip, start_us: start, track: target }), clipId };
}
/**
 * Trims the clip's head: the start moves and the source in-point follows, within the media and the neighbours.
 * A title, a shape or a still has no source to run out of, so its head may also move earlier, as far as the track is free.
 */
export function trimClipStart(document: TimelineDocument, clipId: string, wanted_us: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const end = clipEnd(clip);
  const media = document.media.find((item) => item.id === clip.media_id);
  const sourceless = media?.kind === "title" || media?.kind === "shape" || media?.kind === "image";
  const earliest = Math.max(0, sourceless ? 0 : clip.start_us - clip.in_us, ...clipsOnTrack(document, clip.track).filter((item) => item.id !== clipId && clipEnd(item) <= clip.start_us).map(clipEnd));
  const target = toFrameGrid(wanted_us, document.settings);
  // Media and neighbours rarely end on a frame. Within a frame of that limit the head meets it exactly, so no gap under a frame is left behind.
  const start = Math.min(end - MIN_CLIP_US, target - earliest < frameDuration(document.settings) ? earliest : target);
  const delta = start - clip.start_us;
  const in_us = Math.max(0, clip.in_us + delta);
  const trimmed: TimelineClip = fitted({ ...clip, start_us: start, in_us, out_us: in_us + (end - start) });
  return { ok: true, document: replaceClip(document, withAnimation(trimmed, fitAnimation(clip.animation, -delta, clipDuration(trimmed)))), clipId };
}
/** Trims the clip's tail within the media length and before the next clip. */
export function trimClipEnd(document: TimelineDocument, clipId: string, wanted_us: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const media = document.media.find((item) => item.id === clip.media_id);
  const mediaLimit = media && media.duration_us > 0 ? clip.start_us + (media.duration_us - clip.in_us) : Number.MAX_SAFE_INTEGER;
  const next = clipsOnTrack(document, clip.track).find((item) => item.id !== clipId && item.start_us >= clipEnd(clip));
  const latest = Math.min(mediaLimit, next ? next.start_us : Number.MAX_SAFE_INTEGER);
  const target = toFrameGrid(wanted_us, document.settings);
  // As for the head: within a frame of the media's end or the next clip, the tail meets it exactly.
  const end = Math.max(clip.start_us + MIN_CLIP_US, latest - target < frameDuration(document.settings) ? latest : target);
  const trimmed: TimelineClip = fitted({ ...clip, out_us: clip.in_us + (end - clip.start_us) });
  return { ok: true, document: replaceClip(document, withAnimation(trimmed, fitAnimation(clip.animation, 0, clipDuration(trimmed)))), clipId };
}
export function splitClip(document: TimelineDocument, clipId: string, at_us: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const at = toFrameGrid(at_us, document.settings);
  if (at <= clip.start_us || at >= clipEnd(clip)) return { ok: false, reason: "The playhead is not inside this clip." };
  const offset = at - clip.start_us;
  // A cut makes no new fade: the fade in and the transition stay with the head, the fade out with the tail.
  const head = withAnimation(fitted({ ...clip, out_us: clip.in_us + offset, fade_out_us: 0 }), fitAnimation(clip.animation, 0, offset));
  const tail = withAnimation(fitted({ ...clip, id: newId("clip"), start_us: at, in_us: clip.in_us + offset, fade_in_us: 0, transition_in: null }), fitAnimation(clip.animation, -offset, clipDuration(clip) - offset));
  return { ok: true, document: { ...document, clips: document.clips.flatMap((item) => item.id === clipId ? [head, tail] : [item]) }, clipId: tail.id };
}
export function removeClip(document: TimelineDocument, clipId: string): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  return { ok: true, document: { ...document, clips: document.clips.filter((item) => item.id !== clipId) } };
}

/** Creates a title media entry and places it on a video track; title media has no fixed duration. */
export function addTitle(document: TimelineDocument, spec: TitleSpec, track: number, wanted_us: number, duration_us = DEFAULT_TITLE_US): OperationResult {
  const media: TimelineMedia = { id: newId("title"), name: spec.text.slice(0, 40) || "Title", size_bytes: 0, fingerprint: "", duration_us: 0,
    width: null, height: null, has_video: true, has_audio: false, kind: "title", title: { ...spec } };
  const trackInfo = document.tracks[track];
  if (!trackInfo || trackInfo.kind !== "video") return { ok: false, reason: "Titles go on a video track." };
  const locked = lockedReason(document, track);
  if (locked) return { ok: false, reason: locked };
  const length = Math.max(MIN_CLIP_US, duration_us);
  const start = nearestFreeStart(document, track, toFrameGrid(wanted_us, document.settings), length);
  if (start === null) return { ok: false, reason: "No room for a title on that track." };
  const clip: TimelineClip = { id: newId("clip"), media_id: media.id, track, start_us: start, in_us: 0, out_us: length, ...defaultClipFields() };
  return { ok: true, document: { ...document, media: [...document.media, media], clips: [...document.clips, clip] }, clipId: clip.id };
}
/** Creates a shape media entry and places it on a video track; like a title it has no fixed duration. */
export function addShape(document: TimelineDocument, spec: ShapeSpec, track: number, wanted_us: number, duration_us = DEFAULT_TITLE_US): OperationResult {
  const media: TimelineMedia = { id: newId("shape"), name: SHAPE_LABELS[spec.type], size_bytes: 0, fingerprint: "", duration_us: 0,
    width: null, height: null, has_video: true, has_audio: false, kind: "shape", shape: { ...spec } };
  const trackInfo = document.tracks[track];
  if (!trackInfo || trackInfo.kind !== "video") return { ok: false, reason: "Shapes go on a video track." };
  const locked = lockedReason(document, track);
  if (locked) return { ok: false, reason: locked };
  const length = Math.max(MIN_CLIP_US, duration_us);
  const start = nearestFreeStart(document, track, toFrameGrid(wanted_us, document.settings), length);
  if (start === null) return { ok: false, reason: "No room for a shape on that track." };
  const clip: TimelineClip = { id: newId("clip"), media_id: media.id, track, start_us: start, in_us: 0, out_us: length, ...defaultClipFields() };
  return { ok: true, document: { ...document, media: [...document.media, media], clips: [...document.clips, clip] }, clipId: clip.id };
}
/** Replaces shape fields; numbers are clamped to their documented ranges and the entry's name follows the shape type. */
export function updateShape(document: TimelineDocument, mediaId: string, patch: Partial<ShapeSpec>): OperationResult {
  const media = document.media.find((item) => item.id === mediaId);
  if (!media || media.kind !== "shape" || !media.shape) return { ok: false, reason: "Unknown shape." };
  for (const clip of document.clips) {
    if (clip.media_id !== mediaId) continue;
    const locked = lockedReason(document, clip.track);
    if (locked) return { ok: false, reason: locked };
  }
  const shape: ShapeSpec = { ...media.shape, ...patch };
  for (const key of Object.keys(SHAPE_LIMITS) as (keyof typeof SHAPE_LIMITS)[]) {
    const [min, max] = SHAPE_LIMITS[key];
    shape[key] = Math.max(min, Math.min(max, Math.round(shape[key])));
  }
  return { ok: true, document: { ...document, media: document.media.map((item) => item.id === mediaId ? { ...item, shape, name: SHAPE_LABELS[shape.type] } : item) } };
}
export function updateTitle(document: TimelineDocument, mediaId: string, patch: Partial<TitleSpec>): OperationResult {
  const media = document.media.find((item) => item.id === mediaId);
  if (!media || media.kind !== "title" || !media.title) return { ok: false, reason: "Unknown title." };
  for (const clip of document.clips) {
    if (clip.media_id !== mediaId) continue;
    const locked = lockedReason(document, clip.track);
    if (locked) return { ok: false, reason: locked };
  }
  const title = { ...media.title, ...patch };
  return { ok: true, document: { ...document, media: document.media.map((item) => item.id === mediaId ? { ...item, title, name: title.text.slice(0, 40) || "Title" } : item) } };
}
/** Replaces editable clip properties; levels, fades and transforms are clamped to their documented ranges. */
export function updateClip(document: TimelineDocument, clipId: string, patch: ClipPatch): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const duration = clipDuration(clip);
  const transform: ClipTransform = { ...clip.transform, ...patch.transform };
  transform.x_milli = Math.max(-2000, Math.min(2000, Math.round(transform.x_milli)));
  transform.y_milli = Math.max(-2000, Math.min(2000, Math.round(transform.y_milli)));
  transform.scale_milli = Math.max(1, Math.min(10_000, Math.round(transform.scale_milli)));
  transform.rotation_millideg = Math.round(transform.rotation_millideg) % 360_000;
  const fadeIn = Math.max(0, Math.min(duration, Math.round(patch.fade_in_us ?? clip.fade_in_us)));
  const fadeOut = Math.max(0, Math.min(duration - fadeIn, Math.round(patch.fade_out_us ?? clip.fade_out_us)));
  const transition = patch.transition_in === undefined ? clip.transition_in : patch.transition_in === null ? null
    : { type: patch.transition_in.type, duration_us: Math.max(1, Math.min(duration, Math.round(patch.transition_in.duration_us))) };
  const next: TimelineClip = { ...clip, transform, fade_in_us: fadeIn, fade_out_us: fadeOut, transition_in: transition,
    gain_milli: Math.max(0, Math.min(2000, Math.round(patch.gain_milli ?? clip.gain_milli))),
    opacity_milli: Math.max(0, Math.min(1000, Math.round(patch.opacity_milli ?? clip.opacity_milli))) };
  // A mask patch merges into the current mask (or the default one); null removes the mask and its keyframes.
  if (patch.mask === null) { delete next.mask; if (next.animation) { const rest = fitMaskless(next.animation); if (rest) next.animation = rest; else delete next.animation; } }
  else if (patch.mask !== undefined) next.mask = clampMask({ ...(clip.mask ?? DEFAULT_MASK), ...patch.mask });
  if (patch.matte === null) delete next.matte; else if (patch.matte !== undefined) next.matte = patch.matte;
  return { ok: true, document: replaceClip(document, next), clipId };
}
/** Drops mask keyframes once the mask is gone; an animation left empty disappears. */
function fitMaskless(animation: ClipAnimation): ClipAnimation | undefined {
  const rest: ClipAnimation = {};
  for (const property of ANIMATED_PROPERTIES) if (!isMaskProperty(property) && animation[property]?.length) rest[property] = animation[property];
  return Object.keys(rest).length ? rest : undefined;
}
export function addEffect(document: TimelineDocument, clipId: string, type: EffectType): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  if (clip.effects.length >= 16) return { ok: false, reason: "A clip holds at most 16 effects." };
  const effect = { id: newId("effect"), type, enabled: true, params: defaultParams(type) };
  return { ok: true, document: replaceClip(document, { ...clip, effects: [...clip.effects, effect] }), clipId };
}
export function updateEffect(document: TimelineDocument, clipId: string, effectId: string, patch: { enabled?: boolean; params?: Record<string, number> }): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const effect = clip.effects.find((item) => item.id === effectId);
  if (!effect) return { ok: false, reason: "Unknown effect." };
  const next = { ...effect, enabled: patch.enabled ?? effect.enabled, params: clampParams(effect.type, { ...effect.params, ...patch.params }) };
  return { ok: true, document: replaceClip(document, { ...clip, effects: clip.effects.map((item) => item.id === effectId ? next : item) }), clipId };
}
export function removeEffect(document: TimelineDocument, clipId: string, effectId: string): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  return { ok: true, document: replaceClip(document, { ...clip, effects: clip.effects.filter((item) => item.id !== effectId) }), clipId };
}

/** Turns a property's stopwatch on (one keyframe at the time holding the static value) or off (the value at the time becomes static). */
export function setAnimated(document: TimelineDocument, clipId: string, property: AnimatedProperty, animated: boolean, time_us: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const frames = keyframesOf(clip, property);
  if (animated === (frames !== null)) return { ok: true, document, clipId };
  const local = localKeyframeTime(clip, time_us);
  if (animated) return { ok: true, document: replaceClip(document, withKeyframes(clip, property, [{ t_us: local, value: staticValue(clip, property), ease: "linear" }])), clipId };
  return { ok: true, document: replaceClip(document, withStaticValue(withKeyframes(clip, property, null), property, interpolate(frames!, local))), clipId };
}
/** Adds a keyframe at the time holding the property's value there, or removes the keyframe already there; removing the last one ends the animation and keeps its value. */
export function toggleKeyframe(document: TimelineDocument, clipId: string, property: AnimatedProperty, time_us: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const frames = keyframesOf(clip, property);
  if (!frames) return setAnimated(document, clipId, property, true, time_us);
  const local = localKeyframeTime(clip, time_us);
  if (!frames.some((frame) => frame.t_us === local)) return { ok: true, document: replaceClip(document, withKeyframes(clip, property, setKeyframeValue(frames, local, interpolate(frames, local)))), clipId };
  if (frames.length === 1) return setAnimated(document, clipId, property, false, time_us);
  return { ok: true, document: replaceClip(document, withKeyframes(clip, property, removeKeyframeAt(frames, local))), clipId };
}
/** Moves a keyframe in time within the clip; refused when another keyframe already holds the target time. */
export function moveKeyframe(document: TimelineDocument, clipId: string, property: AnimatedProperty, from_us: number, to_us: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const frames = keyframesOf(clip, property);
  const moved = frames ? moveKeyframeTo(frames, from_us, localKeyframeTime(clip, clip.start_us + to_us)) : null;
  if (!moved) return { ok: false, reason: "Another keyframe is already there." };
  return { ok: true, document: replaceClip(document, withKeyframes(clip, property, moved)), clipId };
}
export function setKeyframeEase(document: TimelineDocument, clipId: string, property: AnimatedProperty, time_us: number, ease: Easing): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  const clip = found.clip;
  const frames = keyframesOf(clip, property);
  const local = localKeyframeTime(clip, time_us);
  if (!frames?.some((frame) => frame.t_us === local)) return { ok: false, reason: "No keyframe under the playhead." };
  return { ok: true, document: replaceClip(document, withKeyframes(clip, property, frames.map((frame) => frame.t_us === local ? { ...frame, ease } : frame))), clipId };
}
/** Applies an inspector edit at a time: animated properties get the value as a keyframe there, everything else changes statically. */
export function applyClipEdit(document: TimelineDocument, clipId: string, patch: ClipPatch, time_us: number): OperationResult {
  const found = editableClip(document, clipId);
  if ("reason" in found) return { ok: false, reason: found.reason };
  let clip = found.clip;
  const rest: ClipPatch = { ...patch, transform: { ...patch.transform }, ...(patch.mask ? { mask: { ...patch.mask } } : {}) };
  for (const property of ANIMATED_PROPERTIES) {
    const value = isTransformProperty(property) ? rest.transform![property] : isMaskProperty(property) ? (rest.mask?.[maskField(property)] as number | undefined) : rest[property];
    const frames = keyframesOf(clip, property);
    if (value === undefined || !frames) continue;
    clip = withKeyframes(clip, property, setKeyframeValue(frames, localKeyframeTime(clip, time_us), clampValue(property, value)));
    if (isTransformProperty(property)) delete rest.transform![property]; else if (isMaskProperty(property)) delete rest.mask![maskField(property)]; else delete rest[property];
  }
  return updateClip(replaceClip(document, clip), clipId, rest);
}
