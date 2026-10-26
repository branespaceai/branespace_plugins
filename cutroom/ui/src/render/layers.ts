import { rasterShape } from "./shapes";
import { rasterTitle } from "./titles";
import type { Layer } from "./compositor";
import { clipMaskAt, clipTransformAt, clipValueAt, fadeFactor } from "../timeline/keyframes";
import { clipEnd, clipsOnTrack, type TimelineClip, type TimelineDocument } from "../timeline/model";

/** Opacity of a clip at a timeline time: fades, the (possibly keyframed) clip opacity and an incoming dissolve or dip. */
export function clipOpacity(clip: TimelineClip, time_us: number, incoming: boolean): number {
  const local = time_us - clip.start_us;
  let opacity = (clipValueAt(clip, "opacity_milli", time_us) / 1000) * fadeFactor(clip, local);
  const transition = clip.transition_in;
  if (incoming && transition && local < transition.duration_us) {
    const progress = local / transition.duration_us;
    if (transition.type === "cross_dissolve") opacity *= progress;
    if (transition.type === "dip_to_black") opacity *= Math.max(0, progress * 2 - 1);
  }
  return Math.max(0, Math.min(1, opacity));
}
/** The clip that precedes an incoming transition on the same track, while that transition is running. */
export function outgoingFor(document: TimelineDocument, clip: TimelineClip, time_us: number): TimelineClip | null {
  const transition = clip.transition_in;
  if (!transition || time_us >= clip.start_us + transition.duration_us) return null;
  return clipsOnTrack(document, clip.track).filter((item) => item.id !== clip.id && clipEnd(item) <= clip.start_us).pop() ?? null;
}
export function outgoingOpacity(clip: TimelineClip, incoming: TimelineClip, time_us: number): number {
  const transition = incoming.transition_in!;
  const progress = (time_us - incoming.start_us) / transition.duration_us;
  const base = clipValueAt(clip, "opacity_milli", time_us) / 1000;
  return transition.type === "dip_to_black" ? base * Math.max(0, 1 - progress * 2) : base;
}
/** Clips whose frames are needed at a time: visible clips on shown tracks plus outgoing sides of running transitions. */
export function clipsNeededAt(document: TimelineDocument, time_us: number): TimelineClip[] {
  const needed = new Map<string, TimelineClip>();
  for (const clip of document.clips) {
    const track = document.tracks[clip.track]!;
    if (track.kind !== "video" || track.hidden) continue;
    if (clip.start_us <= time_us && time_us < clipEnd(clip)) {
      needed.set(clip.id, clip);
      const outgoing = outgoingFor(document, clip, time_us);
      if (outgoing) needed.set(outgoing.id, outgoing);
    }
  }
  return [...needed.values()];
}
/** The time inside the clip's media that plays at a timeline time; may run past the out point for an outgoing transition. */
export function mediaTimeFor(clip: TimelineClip, timeline_us: number): number { return timeline_us - clip.start_us + clip.in_us; }
/** A decoded video frame or a still's bitmap; the two report their size differently. */
export type ClipImage = VideoFrame | ImageBitmap;
export function imageSize(image: ClipImage): { width: number; height: number } {
  return "displayWidth" in image ? { width: image.displayWidth, height: image.displayHeight } : { width: image.width, height: image.height };
}
/** The clip directly above (next video track up) at a time, which a matte mode uses as the matte; null when none is there. */
export function matteClipFor(document: TimelineDocument, clip: TimelineClip, time_us: number): TimelineClip | null {
  if (!clip.matte) return null;
  const above = document.tracks[clip.track - 1];
  if (!above || above.kind !== "video" || above.hidden) return null;
  return document.clips.find((item) => item.track === clip.track - 1 && item.start_us <= time_us && time_us < clipEnd(item)) ?? null;
}
/** Builds the compositor layer stack bottom to top for a time from an image lookup (video frames or still bitmaps); the one place a clip becomes a layer. */
export function buildLayers(document: TimelineDocument, time_us: number, frameFor: (clip: TimelineClip) => ClipImage | null, width: number, height: number): Layer[] {
  const layers: Layer[] = [];
  const layerFor = (clip: TimelineClip, opacity: number): Layer | null => {
    const media = document.media.find((item) => item.id === clip.media_id);
    if (!media) return null;
    const transform = clipTransformAt(clip, time_us);
    const mask = clipMaskAt(clip, time_us) ?? undefined;
    if (media.kind === "title" && media.title) {
      const image = rasterTitle(media.title, width, height);
      return { image, width, height, transform, opacity, effects: clip.effects ?? [], mask };
    }
    if (media.kind === "shape" && media.shape) {
      const image = rasterShape(media.shape, width, height);
      return { image, width, height, transform, opacity, effects: clip.effects ?? [], mask };
    }
    const frame = frameFor(clip);
    if (!frame) return null;
    const size = imageSize(frame);
    return { image: frame, width: size.width, height: size.height, transform, opacity, effects: clip.effects ?? [], mask };
  };
  // A clip serving as another clip's matte is drawn into the matte, never on its own.
  const consumed = new Set<string>();
  for (const clip of document.clips) {
    if (clip.start_us > time_us || time_us >= clipEnd(clip) || document.tracks[clip.track]?.kind !== "video" || document.tracks[clip.track]?.hidden) continue;
    const matte = matteClipFor(document, clip, time_us);
    if (matte) consumed.add(matte.id);
  }
  for (let track = document.tracks.length - 1; track >= 0; track--) {
    if (document.tracks[track]!.kind !== "video" || document.tracks[track]!.hidden) continue;
    const clip = document.clips.find((item) => item.track === track && item.start_us <= time_us && time_us < clipEnd(item));
    if (!clip || consumed.has(clip.id)) continue;
    const outgoing = outgoingFor(document, clip, time_us);
    if (outgoing) { const layer = layerFor(outgoing, outgoingOpacity(outgoing, clip, time_us)); if (layer) layers.push(layer); }
    const layer = layerFor(clip, clipOpacity(clip, time_us, true));
    if (!layer) continue;
    const matteClip = matteClipFor(document, clip, time_us);
    if (matteClip && clip.matte) {
      const matteLayer = layerFor(matteClip, clipOpacity(matteClip, time_us, true));
      if (matteLayer) layer.matte = { layer: matteLayer, mode: clip.matte };
    }
    const transition = clip.transition_in;
    if (transition && time_us < clip.start_us + transition.duration_us && transition.type !== "cross_dissolve" && transition.type !== "dip_to_black") {
      layer.transition = { type: transition.type, progress: (time_us - clip.start_us) / transition.duration_us };
    }
    layers.push(layer);
  }
  return layers;
}
