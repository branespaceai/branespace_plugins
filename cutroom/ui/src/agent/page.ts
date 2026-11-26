import { EFFECT_TYPES } from "../timeline/effects";
import { animatedProperties, type AnimatedProperty } from "../timeline/keyframes";
import { clipEnd, frameDuration, timelineDuration, type TimelineClip, type TimelineDocument, type TimelineMedia } from "../timeline/model";
import { FIELDS, FIELD_NAMES, OPS, OP_NAMES, degFromMillideg, effectParams, fieldRange, msFromUs, pctFromMilli } from "./fields";
import { plain } from "./text";

/** The describe contract's bound for one page (scripts/agent_contracts.json). */
export const PAGE_LIMIT = 16_000;
const PAGE_CLIPS = 12;
const NAME_LIMIT = 90;
/** A pending preview's own request is shown back so the Agent can revise it; a long one is left out. */
const REQUEST_LIMIT = 3_000;
/** What the staged edits do, line by line, as far as this many characters go; then the page says how many more there are. */
const LINES_LIMIT = 2_400;

export interface PagePreview { lines: readonly string[]; request: unknown }
export interface PageState { playhead_us: number; selected: string | null; preview: PagePreview | null }

/** The fields the Agent may not set on a clip because the property is animated with keyframes. */
const ANIMATED_FIELDS: Partial<Record<AnimatedProperty, string>> = {
  x_milli: "x_pct", y_milli: "y_pct", scale_milli: "scale_pct", rotation_millideg: "rotation_deg", opacity_milli: "opacity_pct", gain_milli: "volume_pct",
};

/** Tracks as people count them: video from the bottom layer up, then audio. The cut itself keeps them top first. */
export function trackOrder(doc: TimelineDocument): { index: number; order: string }[] {
  const video = doc.tracks.flatMap((track, index) => track.kind === "video" ? [index] : []).reverse();
  const audio = doc.tracks.flatMap((track, index) => track.kind === "audio" ? [index] : []);
  const layer = (position: number) => video.length === 1 ? "the only video track" : position === 0 ? "the first video track, the bottom layer" : position === video.length - 1 ? "the top layer" : "covers the tracks before it";
  return [...video.map((index, position) => ({ index, order: `video ${position + 1} of ${video.length}, ${layer(position)}` })),
    ...audio.map((index, position) => ({ index, order: `audio ${position + 1} of ${audio.length}` }))];
}
/** Every clip in the order the page lists them: track by track as people count them, each track in time. */
export function clipOrder(doc: TimelineDocument): TimelineClip[] {
  const rank = new Map(trackOrder(doc).map((entry, position) => [entry.index, position]));
  return [...doc.clips].sort((left, right) => (rank.get(left.track) ?? 0) - (rank.get(right.track) ?? 0) || left.start_us - right.start_us);
}
function clipKind(doc: TimelineDocument, clip: TimelineClip, media: TimelineMedia | undefined): string {
  if (media?.kind === "title" || media?.kind === "shape" || media?.kind === "image") return media.kind;
  return doc.tracks[clip.track]?.kind === "audio" || media?.kind === "audio" || media?.has_video === false ? "audio" : "video";
}
function describeClip(doc: TimelineDocument, clip: TimelineClip): Record<string, unknown> {
  const media = doc.media.find((item) => item.id === clip.media_id);
  const kind = clipKind(doc, clip, media);
  const out: Record<string, unknown> = { id: clip.id, track: plain(doc.tracks[clip.track]?.name ?? "", NAME_LIMIT), start_ms: msFromUs(clip.start_us), end_ms: msFromUs(clipEnd(clip)), kind };
  if (media && media.kind !== "title") out.name = plain(media.name, NAME_LIMIT);
  if (media && media.duration_us > 0) { out.source_ms = [msFromUs(clip.in_us), msFromUs(clip.out_us)]; out.media_ms = msFromUs(media.duration_us); }
  if (kind === "video") out.sound = media?.has_audio === true;
  if (clip.gain_milli !== 1000) out.volume_pct = pctFromMilli(clip.gain_milli);
  if (clip.opacity_milli !== 1000) out.opacity_pct = pctFromMilli(clip.opacity_milli);
  if (clip.fade_in_us > 0) out.fade_in_ms = msFromUs(clip.fade_in_us);
  if (clip.fade_out_us > 0) out.fade_out_ms = msFromUs(clip.fade_out_us);
  if (clip.transition_in) { out.transition = clip.transition_in.type; out.transition_ms = msFromUs(clip.transition_in.duration_us); }
  const { x_milli, y_milli, scale_milli, rotation_millideg } = clip.transform;
  if (x_milli !== 0) out.x_pct = pctFromMilli(x_milli);
  if (y_milli !== 0) out.y_pct = pctFromMilli(y_milli);
  if (scale_milli !== 1000) out.scale_pct = pctFromMilli(scale_milli);
  if (rotation_millideg !== 0) out.rotation_deg = degFromMillideg(rotation_millideg);
  if (clip.effects.length) out.effects = clip.effects.map((effect) => ({ effect: effect.type, ...(effect.enabled ? {} : { enabled: false }),
    params: Object.fromEntries(effectParams(effect.type).map((parameter) => [parameter.name, Math.round((effect.params[parameter.key] ?? 0) / parameter.factor)])) }));
  if (media?.kind === "title" && media.title) {
    const title = media.title;
    out.title = { text: plain(title.text, FIELDS.text.max), font_px: title.font_px, color: title.color, background: title.background ?? "none", align: title.align, position_pct: pctFromMilli(title.y_milli), weight: title.weight };
  }
  if (media?.kind === "shape" && media.shape) {
    const shape = media.shape;
    out.shape = { shape: shape.type, fill: shape.fill ?? "none", stroke: shape.stroke ?? "none", stroke_px: shape.stroke_px, width_pct: pctFromMilli(shape.width_milli), height_pct: pctFromMilli(shape.height_milli),
      corner_pct: pctFromMilli(shape.radius_milli), points: shape.points, inner_pct: pctFromMilli(shape.inner_milli) };
  }
  const animated = [...new Set(animatedProperties(clip).map((property) => ANIMATED_FIELDS[property] ?? "mask"))];
  if (animated.length) out.keyframes = animated;
  if (clip.mask) out.mask = true;
  if (clip.matte) out.matte = clip.matte;
  return out;
}

/** The staged edits in words, within a bound: a long list must not crowd the guide or the clips off the page. */
function pendingLines(lines: readonly string[]): string[] {
  const shown: string[] = [];
  let used = 0;
  for (const line of lines) {
    const text = plain(line, 300);
    if (used + text.length > LINES_LIMIT) break;
    shown.push(text); used += text.length;
  }
  return shown.length < lines.length ? [...shown, `and ${lines.length - shown.length} more edits`] : shown;
}
/** What the Agent may ask for and how, generated from the same tables that check its edits. */
export function guide(doc: TimelineDocument): Record<string, unknown> {
  const frame = msFromUs(frameDuration(doc.settings));
  return {
    how: [
      "propose stages every edit of one request as a single preview in Cutroom. Only the person applies or discards it there. A new proposal replaces the pending preview, so always send the complete list of edits.",
      `Edits run in order on the cut listed here; the listed cut never includes a pending preview. Times are whole milliseconds on the timeline and snap to frames of ${frame} ms.`,
      "Use track names and clip ids exactly as listed. The first video track is the bottom layer; a higher one covers it. An edit that creates a clip can name it with as for later edits of the same list.",
      "When propose answers invalid, its reason names the edit and the correction: correct it and propose again in the same turn.",
    ],
    ops: Object.fromEntries(OP_NAMES.map((op) => [op, OPS[op].help])),
    fields: Object.fromEntries(FIELD_NAMES.filter((name) => !["clip", "track", "as", "text", "at_ms", "params", "effect"].includes(name) && FIELDS[name].kind !== "flag").map((name) => [name, fieldRange(name)])),
    // The value an effect starts with tells a percent that scales (contrast 100 leaves the picture as it is) from one that adds (brightness 0 does).
    effects: Object.fromEntries(EFFECT_TYPES.map((type) => [type, effectParams(type).map((parameter) => `${parameter.name} ${parameter.min}..${parameter.max} (starts at ${parameter.initial})`).join(", ")])),
    cannot: "The Agent cannot see or hear the media, add files or copies of clips, change keyframes, masks, mattes or project settings, save, render, export, or apply a preview. When a request needs one of these, tell the person it is done by hand in Cutroom.",
  };
}

/**
 * One page of the open cut for the Agent: the cut as it is applied, in the units and names its edits use, with the
 * guide on the first page and the pending preview, if any, described beside it. Names lose their control characters;
 * sizes, fingerprints and anything like a path never appear.
 */
export function describePage(doc: TimelineDocument, state: PageState, offset: number): string {
  const ordered = clipOrder(doc);
  const from = Number.isSafeInteger(offset) && offset > 0 ? Math.min(offset, ordered.length) : 0;
  const settings = doc.settings;
  const fps = settings.fps_num / settings.fps_den;
  const request = state.preview ? JSON.stringify(state.preview.request) : "";
  const head = {
    cut: { width: settings.width, height: settings.height, fps: Number.isInteger(fps) ? String(fps) : fps.toFixed(3), duration_ms: msFromUs(timelineDuration(doc)), clips: ordered.length },
    tracks: trackOrder(doc).map(({ index, order }) => {
      const track = doc.tracks[index]!;
      return { name: plain(track.name, NAME_LIMIT), order, clips: doc.clips.filter((clip) => clip.track === index).length,
        ...(track.hidden ? { hidden: true } : {}), ...(track.muted ? { muted: true } : {}), ...(track.locked ? { locked: true } : {}) };
    }),
    playhead_ms: msFromUs(state.playhead_us), selected: state.selected,
    preview: state.preview ? { pending: pendingLines(state.preview.lines),
      edits: request.length <= REQUEST_LIMIT ? state.preview.request : "left out for length; send a complete new list to change the preview" } : null,
  };
  const page = (count: number, withGuide: boolean) => JSON.stringify({ ...head, clips: ordered.slice(from, from + count).map((clip) => describeClip(doc, clip)),
    next: from + count < ordered.length ? from + count : null, ...(withGuide ? { guide: guide(doc) } : {}) });
  // Twelve clips fit a page unless a cut file carries unusual ids, names or long titles; then the page holds fewer and `next` says where to go on.
  for (let count = Math.min(PAGE_CLIPS, ordered.length - from); count >= 1; count--) {
    const text = page(count, from === 0);
    if (text.length <= PAGE_LIMIT) return text;
  }
  // A single clip that leaves no room for the guide still has to be readable; the contract's bound holds whatever the cut carries.
  const last = page(Math.min(1, ordered.length - from), ordered.length === from && from === 0);
  return last.length <= PAGE_LIMIT ? last : JSON.stringify({ ...head, clips: [], next: from + 1 < ordered.length ? from + 1 : null, omitted: "a clip too large to describe" });
}
