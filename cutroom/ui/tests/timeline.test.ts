import { createRoot } from "solid-js";
import { describe, expect, it, vi } from "vitest";
import { createTimelineState } from "../src/app/timelineState";
import type { IsoMedia } from "../src/media/iso";
import { TimelineHistory } from "../src/timeline/history";
import { MAX_KEYFRAMES, fitKeyframes, interpolate, keyframesOf, neighbourKeyframe, validateAnimation, type Keyframe } from "../src/timeline/keyframes";
import { clipDuration, clipEnd, emptyTimeline, serializedSize, timelineDuration, validateTimeline, videoClipAt, type TimelineClip, type TimelineDocument, type TimelineMedia } from "../src/timeline/model";
import { addShape, updateShape, addClip, addEffect, addTitle, applyClipEdit, moveClip, moveKeyframe, nearestFreeStart, removeClip, removeEffect, setAnimated, setKeyframeEase, setTrackFlags, splitClip, toggleKeyframe, trimClipEnd, trimClipStart, updateClip, updateEffect, updateTitle } from "../src/timeline/operations";
import { DEFAULT_SHAPE, DEFAULT_TITLE, defaultParams } from "../src/timeline/effects";
import { snapCandidates, snapTime } from "../src/timeline/snapping";

const FRAME = 33_333;
function media(id: string, duration_us = 5_000_000, overrides: Partial<TimelineMedia> = {}): TimelineMedia {
  return { id, name: `${id}.mp4`, size_bytes: 1000, fingerprint: `sha256:${id}`, duration_us, width: 1280, height: 720, has_video: true, has_audio: true, ...overrides };
}
function ok<T extends { ok: boolean }>(result: T): Extract<T, { ok: true }> {
  if (!result.ok) throw new Error((result as unknown as { reason: string }).reason);
  return result as Extract<T, { ok: true }>;
}

describe("timeline operations", () => {
  it("adds clips on the frame grid, clamps overlaps to the nearest free spot and validates", () => {
    let document = emptyTimeline();
    const first = ok(addClip(document, media("a"), 1, 10_000));
    document = first.document;
    const clipA = document.clips[0]!;
    expect(clipA.start_us).toBe(0);
    expect(clipEnd(clipA)).toBe(5_000_000);
    const second = ok(addClip(document, media("b", 2_000_000), 1, 1_000_000));
    document = second.document;
    const clipB = document.clips.find((clip) => clip.id === second.clipId)!;
    expect(clipB.start_us).toBe(5_000_000);
    expect(validateTimeline(document)).toBeNull();
    expect(timelineDuration(document)).toBe(7_000_000);
    expect(document.media.map((item) => item.id)).toEqual(["a", "b"]);
    expect(addClip(document, media("c", 1_000_000, { has_video: false }), 1, 0).ok).toBe(false);
    expect(addClip(document, media("c", 1_000_000, { has_audio: false }), 2, 0).ok).toBe(false);
  });

  it("moves clips between tracks of the same kind and refuses overlaps without room", () => {
    let document = emptyTimeline();
    document = ok(addClip(document, media("a"), 1, 0)).document;
    const added = ok(addClip(document, media("b", 2_000_000), 1, 5_000_000));
    document = added.document;
    const moved = ok(moveClip(document, added.clipId!, 1_000_000 + 10));
    expect(moved.document.clips.find((clip) => clip.id === added.clipId)!.start_us).toBe(5_000_000);
    const toV2 = ok(moveClip(document, added.clipId!, 1_000_000 - 5, 0));
    const movedClip = toV2.document.clips.find((clip) => clip.id === added.clipId)!;
    expect(movedClip.track).toBe(0);
    expect(movedClip.start_us % FRAME).toBe(0);
    expect(moveClip(document, added.clipId!, 0, 2).ok).toBe(false);
    expect(nearestFreeStart(document, 1, 2_000_000, 1_000_000)).toBe(7_000_000);
  });

  it("trims within the media and the neighbours, splits at the playhead and removes", () => {
    let document = emptyTimeline();
    const added = ok(addClip(document, media("a", 4_000_000), 1, 0));
    document = added.document;
    const id = added.clipId!;
    document = ok(trimClipStart(document, id, 1_000_000)).document;
    let clip = document.clips[0]!;
    expect(clip.start_us).toBe(999_990);
    expect(clip.in_us).toBe(999_990);
    document = ok(trimClipStart(document, id, -5_000_000)).document;
    clip = document.clips[0]!;
    expect(clip.start_us).toBe(0);
    expect(clip.in_us).toBe(0);
    document = ok(trimClipEnd(document, id, 9_000_000)).document;
    expect(document.clips[0]!.out_us).toBe(4_000_000);
    document = ok(trimClipEnd(document, id, 2_000_000)).document;
    expect(document.clips[0]!.out_us).toBe(1_999_980);
    const split = ok(splitClip(document, id, 1_000_000));
    expect(split.document.clips).toHaveLength(2);
    const [head, tail] = split.document.clips;
    expect(head!.out_us).toBe(tail!.in_us);
    expect(tail!.start_us).toBe(999_990);
    expect(validateTimeline(split.document)).toBeNull();
    expect(splitClip(document, id, 0).ok).toBe(false);
    expect(ok(removeClip(split.document, tail!.id)).document.clips).toHaveLength(1);
    expect(ok(updateClip(document, id, { gain_milli: 9_999, opacity_milli: -3 })).document.clips[0]).toMatchObject({ gain_milli: 2000, opacity_milli: 0 });
  });

  it("finds the topmost video clip and keeps documents inside the record budget", () => {
    let document = emptyTimeline();
    document = ok(addClip(document, media("a"), 1, 0)).document;
    document = ok(addClip(document, media("b", 1_000_000), 0, 2_000_000)).document;
    expect(videoClipAt(document, 500_000)?.media_id).toBe("a");
    expect(videoClipAt(document, 2_500_000)?.media_id).toBe("b");
    expect(videoClipAt(document, 6_000_000)).toBeNull();
    expect(serializedSize(document)).toBeLessThan(2_000);
    const broken = { ...document, clips: [{ ...document.clips[0]!, in_us: 5, out_us: 5 }] };
    expect(validateTimeline(broken)).toMatch(/invalid range/);
  });

  it("snaps to clip edges and the playhead within the threshold", () => {
    let document = emptyTimeline();
    document = ok(addClip(document, media("a", 2_000_000), 1, 0)).document;
    const candidates = snapCandidates(document, 3_000_000);
    expect(candidates).toEqual([0, 2_000_000, 3_000_000]);
    expect(snapTime(2_040_000, candidates, 50_000)).toBe(2_000_000);
    expect(snapTime(2_400_000, candidates, 50_000)).toBe(2_400_000);
    expect(snapCandidates(document, 0, document.clips[0]!.id)).toEqual([0]);
  });

  it("undoes and redoes snapshots and ignores transient replacements", () => {
    const base = emptyTimeline();
    const history = new TimelineHistory(base);
    const first = ok(addClip(base, media("a"), 1, 0)).document;
    history.push(first);
    const transient = { ...first, clips: [{ ...first.clips[0]!, start_us: 999 }] };
    history.replace(transient);
    expect(history.document).toBe(transient);
    expect(history.undo()).toBe(base);
    expect(history.canRedo).toBe(true);
    expect(history.redo()).toBe(transient);
    history.push(ok(addClip(first, media("b"), 0, 0)).document);
    expect(history.canRedo).toBe(false);
    expect(history.undo()).toBe(transient);
  });

  it("clamps transforms, fades and transitions and validates effect parameters", () => {
    let document = emptyTimeline();
    const added = ok(addClip(document, media("a", 4_000_000), 1, 0));
    document = added.document;
    const id = added.clipId!;
    document = ok(updateClip(document, id, { transform: { x_milli: 5000, scale_milli: 0, rotation_millideg: 400_000 }, fade_in_us: 3_000_000, fade_out_us: 3_000_000,
      transition_in: { type: "cross_dissolve", duration_us: 9_000_000 } })).document;
    const clip = document.clips[0]!;
    expect(clip.transform).toMatchObject({ x_milli: 2000, scale_milli: 1, rotation_millideg: 40_000 });
    expect(clip.fade_in_us).toBe(3_000_000);
    expect(clip.fade_out_us).toBe(1_000_000);
    expect(clip.transition_in).toEqual({ type: "cross_dissolve", duration_us: 4_000_000 });
    expect(validateTimeline(document)).toBeNull();
    const withEffect = ok(addEffect(document, id, "blur")).document;
    const effect = withEffect.clips[0]!.effects[0]!;
    expect(effect.params).toEqual(defaultParams("blur"));
    const tuned = ok(updateEffect(withEffect, id, effect.id, { params: { radius_px: 999 }, enabled: false })).document;
    expect(tuned.clips[0]!.effects[0]).toMatchObject({ enabled: false, params: { radius_px: 60 } });
    expect(validateTimeline(tuned)).toBeNull();
    const broken = { ...tuned, clips: [{ ...tuned.clips[0]!, effects: [{ ...effect, params: { radius_px: 61 } }] }] };
    expect(validateTimeline(broken)).toMatch(/out of range/);
    expect(ok(removeEffect(tuned, id, effect.id)).document.clips[0]!.effects).toHaveLength(0);
  });

  it("adds titles as media without a fixed duration and edits their text", () => {
    let document = emptyTimeline();
    const added = ok(addTitle(document, DEFAULT_TITLE, 0, 1_000_000));
    document = added.document;
    const media = document.media[0]!;
    expect(media.kind).toBe("title");
    expect(media.duration_us).toBe(0);
    expect(clipEnd(document.clips[0]!)).toBe(999_990 + 5_000_000);
    document = ok(trimClipEnd(document, added.clipId!, 20_000_000)).document;
    expect(clipEnd(document.clips[0]!)).toBe(19_999_800);
    document = ok(updateTitle(document, media.id, { text: "Hello" })).document;
    expect(document.media[0]!.name).toBe("Hello");
    expect(validateTimeline(document)).toBeNull();
    expect(addTitle(document, DEFAULT_TITLE, 2, 0).ok).toBe(false);
    const bad = ok(updateTitle(document, media.id, { color: "red" })).document;
    expect(validateTimeline(bad)).toMatch(/Title/);
  });

  it("makes no new fade at a cut, fits fades to a trimmed clip and lets a trim meet a neighbour between frames", () => {
    const SECOND = 1_000_000;
    let document = ok(addClip(emptyTimeline(), media("take", 16_033_333), 1, 0)).document;
    const id = document.clips[0]!.id;
    document = ok(updateClip(document, id, { fade_in_us: SECOND, fade_out_us: SECOND, transition_in: { type: "cross_dissolve", duration_us: SECOND } })).document;
    // The fade in and the transition stay with the head, the fade out with the tail.
    const cut = ok(splitClip(document, id, 8 * SECOND)).document;
    expect(cut.clips.map((clip) => [clip.fade_in_us, clip.fade_out_us, clip.transition_in?.duration_us ?? 0])).toEqual([[SECOND, 0, SECOND], [0, SECOND, 0]]);
    // A tail of one frame keeps as much of the fade out as it has room for; the cut stays one that validates.
    const sliver = ok(splitClip(document, id, 16 * SECOND)).document;
    expect(sliver.clips[1]!.fade_out_us).toBe(clipDuration(sliver.clips[1]!));
    expect(validateTimeline(sliver)).toBeNull();
    // A trim brings the fades down with the clip.
    const short = ok(trimClipEnd(document, id, SECOND / 2)).document.clips[0]!;
    expect([short.fade_in_us, short.fade_out_us, short.transition_in!.duration_us]).toEqual([clipDuration(short), 0, clipDuration(short)]);
    expect(validateTimeline(ok(trimClipEnd(document, id, SECOND / 2)).document)).toBeNull();
    // The media ends between two frames. A second clip starts there; the first, trimmed back and pulled out again
    // towards it, meets it exactly instead of stopping a part of a frame short.
    const pair = ok(addClip(ok(updateClip(document, id, { fade_in_us: 0, fade_out_us: 0, transition_in: null })).document, media("next", 4 * SECOND), 1, 16_033_333)).document;
    expect(pair.clips[1]!.start_us).toBe(16_033_333);
    const back = ok(trimClipEnd(pair, id, 9 * SECOND)).document;
    expect(clipEnd(ok(trimClipEnd(back, id, 16_033_000)).document.clips[0]!)).toBe(16_033_333);
    expect(clipEnd(ok(trimClipEnd(back, id, 16 * SECOND)).document.clips[0]!)).toBe(480 * FRAME);
    // And the head of the second clip, pushed in and pulled back to the first, meets the first.
    const pushed = ok(trimClipStart(pair, pair.clips[1]!.id, 18 * SECOND)).document;
    expect(ok(trimClipStart(pushed, pair.clips[1]!.id, 16_033_000)).document.clips[1]!.start_us).toBe(16_033_333);
  });

  it("lets a title or a still start earlier as far as the track is free, where a file stops at its media", () => {
    const SECOND = 1_000_000;
    let document = ok(addClip(emptyTimeline(), media("before", SECOND), 0, 0)).document;
    const added = ok(addTitle(document, DEFAULT_TITLE, 0, 4 * SECOND, 2 * SECOND));
    const id = added.clipId!;
    const end = clipEnd(added.document.clips[1]!);
    // Nothing runs out before a title's start: its head moves earlier and its end stays.
    document = ok(trimClipStart(added.document, id, 2 * SECOND)).document;
    let title = document.clips[1]!;
    expect([title.start_us, clipEnd(title), title.in_us]).toEqual([60 * FRAME, end, 0]);
    // The neighbour's end is as far as it goes.
    document = ok(trimClipStart(document, id, 0)).document;
    title = document.clips[1]!;
    expect([title.start_us, clipEnd(title)]).toEqual([SECOND, end]);
    // Trimmed later and pulled out again, a keyframe stays on its moment of the timeline.
    document = ok(setAnimated(document, id, "opacity_milli", true, 3 * SECOND)).document;
    const keyframeAt = () => { const clip = document.clips[1]!; return clip.start_us + clip.animation!.opacity_milli![0]!.t_us; };
    const moment = keyframeAt();
    document = ok(trimClipStart(document, id, 2 * SECOND)).document;
    expect(keyframeAt()).toBe(moment);
    document = ok(trimClipStart(document, id, SECOND)).document;
    expect(keyframeAt()).toBe(moment);
    expect(validateTimeline(document)).toBeNull();
    // A still behaves as a title does; a file keeps to its own material.
    const still = ok(addClip(emptyTimeline(), media("photo", 0, { kind: "image", has_audio: false }), 1, 6 * SECOND));
    expect(ok(trimClipStart(still.document, still.clipId!, 2 * SECOND)).document.clips[0]!.start_us).toBe(60 * FRAME);
    // A file whose length is unknown is still a file: its head does not slide over material it may not have.
    const unknown = ok(addClip(emptyTimeline(), media("stream", 0), 1, 6 * SECOND));
    expect(ok(trimClipStart(unknown.document, unknown.clipId!, 2 * SECOND)).document.clips[0]!.start_us).toBe(180 * FRAME);
    const file = ok(addClip(emptyTimeline(), media("take", 5 * SECOND), 1, 6 * SECOND));
    expect(ok(trimClipStart(file.document, file.clipId!, 2 * SECOND)).document.clips[0]!.start_us).toBe(180 * FRAME);
  });

  it("locks tracks against every edit, drops false flags and validates flag types", () => {
    let document = emptyTimeline();
    const added = ok(addClip(document, media("a"), 1, 0)); document = added.document;
    document = ok(setTrackFlags(document, 1, { locked: true, muted: false })).document;
    expect(document.tracks[1]).toEqual({ id: "v1", kind: "video", name: "V1", locked: true });
    expect(validateTimeline(document)).toBeNull();
    const clipId = added.clipId!;
    for (const result of [addClip(document, media("b"), 1, 6_000_000), moveClip(document, clipId, 1_000_000), moveClip(document, clipId, 0, 1),
      trimClipStart(document, clipId, 1_000_000), trimClipEnd(document, clipId, 4_000_000), splitClip(document, clipId, 2_000_000), removeClip(document, clipId),
      updateClip(document, clipId, { opacity_milli: 500 }), addEffect(document, clipId, "sepia"), addTitle(document, DEFAULT_TITLE, 1, 6_000_000)]) {
      expect(result.ok).toBe(false);
      expect(!result.ok && result.reason).toBe("V1 is locked.");
    }
    expect(addClip(document, media("b"), 0, 0).ok).toBe(true);
    document = ok(setTrackFlags(document, 1, { locked: false, hidden: true })).document;
    expect(document.tracks[1]).toEqual({ id: "v1", kind: "video", name: "V1", hidden: true });
    expect(moveClip(document, clipId, 1_000_000).ok).toBe(true);
    expect(setTrackFlags(document, 9, { muted: true }).ok).toBe(false);
    const broken = { ...document, tracks: document.tracks.map((track, index) => index === 2 ? { ...track, muted: "yes" as unknown as boolean } : track) };
    expect(validateTimeline(broken)).toBe("Track A1 has an invalid muted flag.");
  });
});

const SECOND = 1_000_000;
const linear = (t_us: number, value: number): Keyframe => ({ t_us, value, ease: "linear" });
/** A four-second clip on V1 whose position X runs from 0 to 1000 and whose opacity dips to zero in the middle. */
function animatedDocument(): { document: TimelineDocument; id: string } {
  const added = ok(addClip(emptyTimeline(), media("a", 4 * SECOND), 1, 0));
  const id = added.clipId!;
  let document = added.document;
  document = ok(setAnimated(document, id, "x_milli", true, 0)).document;
  document = ok(applyClipEdit(document, id, { transform: { x_milli: 1000 } }, 4 * SECOND)).document;
  document = ok(setAnimated(document, id, "opacity_milli", true, 0)).document;
  document = ok(applyClipEdit(document, id, { opacity_milli: 0 }, 2 * SECOND)).document;
  document = ok(applyClipEdit(document, id, { opacity_milli: 1000 }, 4 * SECOND)).document;
  return { document, id };
}
const clipOf = (document: TimelineDocument, id: string): TimelineClip => document.clips.find((clip) => clip.id === id)!;

describe("keyframes", () => {
  it("holds outside the first and last keyframes and interpolates linearly or with ease in and out between them", () => {
    const frames: Keyframe[] = [linear(SECOND, 0), { t_us: 3 * SECOND, value: 1000, ease: "ease_in_out" }, linear(5 * SECOND, 0)];
    expect(interpolate(frames, 0)).toBe(0);
    expect(interpolate(frames, 9 * SECOND)).toBe(0);
    expect(interpolate(frames, 2 * SECOND)).toBe(500);
    expect(interpolate(frames, 1_500_000)).toBe(250);
    expect(interpolate(frames, 4 * SECOND)).toBe(500);
    expect(interpolate(frames, 3_500_000)).toBe(844);
    expect(interpolate(frames, 4_500_000)).toBe(156);
    expect(interpolate([linear(0, 1), linear(3, 2)], 1)).toBe(1);
    expect(neighbourKeyframe(frames, 2 * SECOND, 1)?.t_us).toBe(3 * SECOND);
    expect(neighbourKeyframe(frames, 3 * SECOND, 1)?.t_us).toBe(5 * SECOND);
    expect(neighbourKeyframe(frames, 3 * SECOND, -1)?.t_us).toBe(SECOND);
    expect(neighbourKeyframe(frames, SECOND, -1)).toBeNull();
    expect(neighbourKeyframe(frames, 5 * SECOND, 1)).toBeNull();
  });

  it("validates sorted, unique, in-clip, bounded, integer keyframes with known easings", () => {
    const length = 4 * SECOND;
    expect(validateAnimation(undefined, length)).toBeNull();
    expect(validateAnimation({ x_milli: [linear(0, -2000), { t_us: length, value: 2000, ease: "ease_in_out" }] }, length)).toBeNull();
    expect(validateAnimation([], length)).toMatch(/invalid animation/);
    expect(validateAnimation({ speed: [linear(0, 1)] }, length)).toMatch(/unknown property speed/);
    expect(validateAnimation({ x_milli: [] }, length)).toMatch(/empty keyframe list/);
    expect(validateAnimation({ x_milli: Array.from({ length: MAX_KEYFRAMES + 1 }, (_, index) => linear(index, 0)) }, length)).toMatch(/more than 32/);
    expect(validateAnimation({ x_milli: [linear(SECOND, 0), linear(SECOND, 5)] }, length)).toMatch(/out of order/);
    expect(validateAnimation({ x_milli: [linear(SECOND, 0), linear(0, 5)] }, length)).toMatch(/out of order/);
    expect(validateAnimation({ x_milli: [linear(length + 1, 0)] }, length)).toMatch(/outside the clip/);
    expect(validateAnimation({ x_milli: [linear(-1, 0)] }, length)).toMatch(/outside the clip/);
    expect(validateAnimation({ x_milli: [linear(0.5, 0)] }, length)).toMatch(/outside the clip/);
    expect(validateAnimation({ x_milli: [linear(0, 2001)] }, length)).toMatch(/value out of range/);
    expect(validateAnimation({ opacity_milli: [linear(0, 10.5)] }, length)).toMatch(/value out of range/);
    expect(validateAnimation({ gain_milli: [{ t_us: 0, value: 1000, ease: "bounce" as "linear" }] }, length)).toMatch(/unknown easing/);
    expect(validateAnimation({ x_milli: [null] }, length)).toMatch(/invalid x_milli keyframe/);
    const { document, id } = animatedDocument();
    expect(validateTimeline(document)).toBeNull();
    const broken = { ...document, clips: [{ ...clipOf(document, id), animation: { x_milli: [linear(5 * SECOND, 0)] } }] };
    expect(validateTimeline(broken)).toBe(`Clip ${id} has a x_milli keyframe outside the clip.`);
  });

  it("turns the stopwatch on and off, writes keyframes under the playhead and toggles them", () => {
    const { document, id } = animatedDocument();
    const clip = clipOf(document, id);
    expect(keyframesOf(clip, "x_milli")).toEqual([linear(0, 0), linear(4 * SECOND, 1000)]);
    expect(keyframesOf(clip, "opacity_milli")).toEqual([linear(0, 1000), linear(2 * SECOND, 0), linear(4 * SECOND, 1000)]);
    expect(clip.transform.x_milli).toBe(0);
    expect(keyframesOf(clip, "y_milli")).toBeNull();
    const nudged = ok(applyClipEdit(document, id, { transform: { x_milli: 400, y_milli: 50 }, gain_milli: 500 }, 2 * SECOND)).document;
    expect(keyframesOf(clipOf(nudged, id), "x_milli")).toEqual([linear(0, 0), linear(2 * SECOND, 400), linear(4 * SECOND, 1000)]);
    expect(clipOf(nudged, id).transform.y_milli).toBe(50);
    expect(clipOf(nudged, id).gain_milli).toBe(500);
    const eased = ok(setKeyframeEase(nudged, id, "x_milli", 2 * SECOND, "ease_in_out")).document;
    expect(keyframesOf(clipOf(eased, id), "x_milli")![1]).toEqual({ t_us: 2 * SECOND, value: 400, ease: "ease_in_out" });
    expect(keyframesOf(clipOf(ok(applyClipEdit(eased, id, { transform: { x_milli: 450 } }, 2 * SECOND)).document, id), "x_milli")![1]!.ease).toBe("ease_in_out");
    expect(setKeyframeEase(nudged, id, "x_milli", SECOND, "ease_in_out").ok).toBe(false);
    const outside = ok(applyClipEdit(nudged, id, { transform: { x_milli: 700 } }, 9 * SECOND)).document;
    expect(keyframesOf(clipOf(outside, id), "x_milli")!.at(-1)).toEqual(linear(4 * SECOND, 700));
    const added = ok(toggleKeyframe(nudged, id, "x_milli", 3 * SECOND)).document;
    expect(keyframesOf(clipOf(added, id), "x_milli")!.map((frame) => frame.value)).toEqual([0, 400, 700, 1000]);
    const removed = ok(toggleKeyframe(added, id, "x_milli", 2 * SECOND)).document;
    expect(keyframesOf(clipOf(removed, id), "x_milli")!.map((frame) => frame.t_us)).toEqual([0, 3 * SECOND, 4 * SECOND]);
    const off = ok(setAnimated(removed, id, "x_milli", false, 3 * SECOND)).document;
    expect(keyframesOf(clipOf(off, id), "x_milli")).toBeNull();
    expect(clipOf(off, id).transform.x_milli).toBe(700);
    expect(clipOf(off, id).animation).toEqual({ opacity_milli: keyframesOf(clip, "opacity_milli") });
    expect(ok(setAnimated(off, id, "x_milli", false, 0)).document).toBe(off);
    let single = ok(setAnimated(off, id, "opacity_milli", false, SECOND)).document;
    expect(clipOf(single, id).opacity_milli).toBe(500);
    expect(clipOf(single, id).animation).toBeUndefined();
    single = ok(toggleKeyframe(single, id, "gain_milli", SECOND)).document;
    expect(keyframesOf(clipOf(single, id), "gain_milli")).toEqual([linear(SECOND, 500)]);
    single = ok(toggleKeyframe(single, id, "gain_milli", SECOND)).document;
    expect(clipOf(single, id).animation).toBeUndefined();
    expect(clipOf(single, id).gain_milli).toBe(500);
    const clamped = ok(applyClipEdit(ok(setAnimated(single, id, "rotation_millideg", true, 0)).document, id, { transform: { rotation_millideg: 9_999_999 } }, SECOND)).document;
    expect(keyframesOf(clipOf(clamped, id), "rotation_millideg")!.at(-1)!.value).toBe(3_600_000);
    expect(validateTimeline(clamped)).toBeNull();
    const locked = ok(setTrackFlags(document, 1, { locked: true })).document;
    for (const result of [setAnimated(locked, id, "y_milli", true, 0), toggleKeyframe(locked, id, "x_milli", SECOND), moveKeyframe(locked, id, "x_milli", 0, SECOND),
      setKeyframeEase(locked, id, "x_milli", 0, "ease_in_out"), applyClipEdit(locked, id, { opacity_milli: 1 }, 0)]) expect(!result.ok && result.reason).toBe("V1 is locked.");
  });

  it("moves keyframes in time within the clip and refuses a time another keyframe holds", () => {
    const { document, id } = animatedDocument();
    const moved = ok(moveKeyframe(document, id, "opacity_milli", 2 * SECOND, 3 * SECOND)).document;
    expect(keyframesOf(clipOf(moved, id), "opacity_milli")!.map((frame) => frame.t_us)).toEqual([0, 3 * SECOND, 4 * SECOND]);
    expect(moveKeyframe(document, id, "opacity_milli", 2 * SECOND, 4 * SECOND).ok).toBe(false);
    expect(moveKeyframe(document, id, "opacity_milli", SECOND, 3 * SECOND).ok).toBe(false);
    expect(moveKeyframe(document, id, "y_milli", 0, SECOND).ok).toBe(false);
    const clamped = ok(moveKeyframe(document, id, "x_milli", 4 * SECOND, 9 * SECOND)).document;
    expect(keyframesOf(clipOf(clamped, id), "x_milli")).toEqual(keyframesOf(clipOf(document, id), "x_milli"));
    expect(moveKeyframe(document, id, "opacity_milli", 2 * SECOND, -SECOND).ok).toBe(false);
    expect(validateTimeline(moved)).toBeNull();
  });

  it("keeps keyframes glued to the content through trims and splits", () => {
    const frames = [linear(0, 0), linear(4 * SECOND, 1000)];
    expect(fitKeyframes(frames, -SECOND, 3 * SECOND)).toEqual([linear(0, 250), linear(3 * SECOND, 1000)]);
    expect(fitKeyframes(frames, 0, 2 * SECOND)).toEqual([linear(0, 0), linear(2 * SECOND, 500)]);
    expect(fitKeyframes(frames, SECOND, 5 * SECOND)).toEqual([linear(SECOND, 0), linear(5 * SECOND, 1000)]);
    expect(fitKeyframes(frames, -5 * SECOND, 2 * SECOND)).toEqual([linear(0, 1000)]);
    expect(fitKeyframes([{ t_us: 0, value: 0, ease: "ease_in_out" }, linear(2 * SECOND, 1000)], -SECOND, SECOND)).toEqual([{ t_us: 0, value: 500, ease: "ease_in_out" }, linear(SECOND, 1000)]);
    const { document, id } = animatedDocument();
    const headTrimmed = ok(trimClipStart(document, id, SECOND)).document;
    const trimmedClip = clipOf(headTrimmed, id);
    expect(trimmedClip.start_us).toBe(999_990);
    expect(keyframesOf(trimmedClip, "x_milli")).toEqual([linear(0, 250), linear(4 * SECOND - 999_990, 1000)]);
    expect(keyframesOf(trimmedClip, "opacity_milli")!.map((frame) => frame.t_us)).toEqual([0, 2 * SECOND - 999_990, 4 * SECOND - 999_990]);
    expect(validateTimeline(headTrimmed)).toBeNull();
    const tailTrimmed = ok(trimClipEnd(document, id, 2 * SECOND)).document;
    expect(keyframesOf(clipOf(tailTrimmed, id), "x_milli")).toEqual([linear(0, 0), linear(1_999_980, 500)]);
    expect(keyframesOf(clipOf(tailTrimmed, id), "opacity_milli")).toEqual([linear(0, 1000), linear(1_999_980, 0)]);
    expect(validateTimeline(tailTrimmed)).toBeNull();
    const split = ok(splitClip(document, id, 2 * SECOND)).document;
    const [head, tail] = split.clips;
    expect(keyframesOf(head!, "x_milli")).toEqual([linear(0, 0), linear(1_999_980, 500)]);
    expect(keyframesOf(tail!, "x_milli")).toEqual([linear(0, 500), linear(2_000_020, 1000)]);
    expect(keyframesOf(tail!, "opacity_milli")).toEqual([linear(0, 0), linear(20, 0), linear(2_000_020, 1000)]);
    expect(validateTimeline(split)).toBeNull();
    const grown = ok(trimClipStart(headTrimmed, id, 0)).document;
    expect(keyframesOf(clipOf(grown, id), "x_milli")).toEqual([linear(999_990, 250), linear(4 * SECOND, 1000)]);
  });

  it("bounds the keyframe count and the document budget", () => {
    const { document, id } = animatedDocument();
    let crowded = document;
    for (let index = 1; index < MAX_KEYFRAMES - 1; index++) crowded = ok(applyClipEdit(crowded, id, { transform: { x_milli: index } }, index * 10_000)).document;
    expect(keyframesOf(clipOf(crowded, id), "x_milli")).toHaveLength(MAX_KEYFRAMES);
    expect(validateTimeline(crowded)).toBeNull();
    const over = ok(applyClipEdit(crowded, id, { transform: { x_milli: 5 } }, 3 * SECOND)).document;
    expect(validateTimeline(over)).toMatch(/more than 32 keyframes/);
    expect(serializedSize(crowded)).toBeLessThan(3_000);
  });

  it("edits keyframes through the editing state with transient previews and undo", () => {
    createRoot((dispose) => {
      const iso = { duration_us: 4 * SECOND, video: { width: 1280, height: 720 }, audio: null } as unknown as IsoMedia;
      const report = vi.fn();
      const state = createTimelineState({ sources: () => [{ id: "s1", file: new File(["x"], "s1.mp4"), source: { kind: "iso", file: new File(["x"], "s1.mp4"), iso }, fingerprint: null }], report });
      expect(state.addSource("s1")).toBe(true);
      const id = state.selectedClipId()!;
      state.setPlayhead(SECOND);
      state.animateProperty("x_milli", true);
      expect(keyframesOf(state.selectedClip()!, "x_milli")).toEqual([linear(SECOND, 0)]);
      expect(state.shownProperty()).toBe("x_milli");
      state.setPlayhead(3 * SECOND);
      state.editClip({ transform: { x_milli: 300 } }, true);
      state.editClip({ transform: { x_milli: 600 } }, true);
      expect(state.historyState()).toEqual({ canUndo: true, canRedo: false });
      state.editClip({ transform: { x_milli: 800 } }, false);
      expect(keyframesOf(state.selectedClip()!, "x_milli")).toEqual([linear(SECOND, 0), linear(3 * SECOND, 800)]);
      state.keyframeAction("x_milli", "previous");
      expect(state.playhead()).toBe(SECOND);
      state.keyframeAction("x_milli", "next");
      expect(state.playhead()).toBe(3 * SECOND);
      state.keyframeAction("x_milli", "next");
      expect(state.playhead()).toBe(3 * SECOND);
      state.easeKeyframe("x_milli", "ease_in_out");
      expect(keyframesOf(state.selectedClip()!, "x_milli")![1]!.ease).toBe("ease_in_out");
      state.previewEdit({ kind: "keyframe", clipId: id, property: "x_milli", from_us: 3 * SECOND, time_us: 2 * SECOND });
      state.previewEdit({ kind: "keyframe", clipId: id, property: "x_milli", from_us: 3 * SECOND, time_us: 2_500_000 });
      state.commitEdit();
      expect(keyframesOf(state.document().clips[0]!, "x_milli")!.map((frame) => frame.t_us)).toEqual([SECOND, 2_500_000]);
      state.undo();
      expect(keyframesOf(state.document().clips[0]!, "x_milli")!.map((frame) => frame.t_us)).toEqual([SECOND, 3 * SECOND]);
      state.undo();
      expect(keyframesOf(state.document().clips[0]!, "x_milli")![1]!.ease).toBe("linear");
      state.undo();
      expect(keyframesOf(state.document().clips[0]!, "x_milli")).toEqual([linear(SECOND, 0)]);
      state.redo(); state.redo(); state.redo();
      expect(keyframesOf(state.document().clips[0]!, "x_milli")).toEqual([linear(SECOND, 0), { t_us: 2_500_000, value: 800, ease: "ease_in_out" }]);
      state.setSelectedClipId(id);
      state.setPlayhead(2_500_000);
      state.keyframeAction("x_milli", "toggle");
      expect(keyframesOf(state.selectedClip()!, "x_milli")).toEqual([linear(SECOND, 0)]);
      state.setPlayhead(SECOND);
      state.keyframeAction("x_milli", "toggle");
      expect(state.selectedClip()!.animation).toBeUndefined();
      expect(state.selectedClip()!.transform.x_milli).toBe(0);
      expect(validateTimeline(state.document())).toBeNull();
      expect(report).not.toHaveBeenCalledWith(expect.any(String), true);
      dispose();
    });
  });
});

describe("split at the playhead", () => {
  it("cuts the selected clip alone, otherwise every clip under the playhead on unlocked tracks, and reports when nothing is there", () => {
    createRoot((dispose) => {
      const report = vi.fn();
      const file = new File(["x"], "s.mp4");
      const iso = { duration_us: 4 * SECOND, video: { width: 1280, height: 720 }, audio: { sampleRate: 48000 } } as unknown as IsoMedia;
      const state = createTimelineState({ sources: () => [{ id: "s1", file, source: { kind: "iso", file, iso }, fingerprint: null }], report });
      expect(state.addSource("s1", 1, 0)).toBe(true);
      expect(state.addSource("s1", 2, 0)).toBe(true);
      state.setSelectedClipId(null);
      state.setPlayhead(0);
      expect(state.canSplit()).toBe(false);
      state.split();
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("Nothing to split"), true);
      state.setPlayhead(SECOND);
      expect(state.canSplit()).toBe(true);
      state.split();
      expect(state.document().clips).toHaveLength(4);
      expect(report).toHaveBeenLastCalledWith("Split 2 clips at the playhead.");
      state.setTrackFlag(2, "locked", true);
      state.setPlayhead(3 * SECOND);
      state.split();
      expect(state.document().clips.filter((clip) => clip.track === 1)).toHaveLength(3);
      expect(state.document().clips.filter((clip) => clip.track === 2)).toHaveLength(2);
      const head = state.document().clips.find((clip) => clip.track === 1 && clip.start_us === 0)!;
      state.setSelectedClipId(head.id);
      state.setPlayhead(SECOND / 2);
      state.split();
      expect(state.document().clips.filter((clip) => clip.track === 1)).toHaveLength(4);
      expect(state.document().clips.filter((clip) => clip.track === 2)).toHaveLength(2);
      expect(state.selectedClipId()).not.toBe(head.id);
      state.undo();
      expect(state.document().clips.filter((clip) => clip.track === 1)).toHaveLength(3);
      dispose();
    });
  });
});

describe("shapes and masks", () => {
  it("adds and updates shapes within their ranges, masks and mattes clips, and validates the document", () => {
    let document = emptyTimeline();
    const added = ok(addShape(document, DEFAULT_SHAPE, 1, 0));
    document = added.document;
    const mediaId = document.clips[0]!.media_id;
    expect(document.media[0]).toMatchObject({ kind: "shape", name: "Rectangle", has_video: true, has_audio: false });
    document = ok(updateShape(document, mediaId, { type: "polygon", points: 40, width_milli: 5, stroke: "#ff0000", stroke_px: 999 })).document;
    expect(document.media[0]!.shape).toMatchObject({ type: "polygon", points: 12, width_milli: 10, stroke: "#ff0000", stroke_px: 200 });
    expect(document.media[0]!.name).toBe("Polygon");
    expect(addShape(document, DEFAULT_SHAPE, 2, 0).ok).toBe(false);
    expect(updateShape(document, "nope", { points: 3 }).ok).toBe(false);
    const masked = ok(updateClip(document, added.clipId!, { mask: { shape: "ellipse", x_milli: 5000, feather_milli: -5 }, matte: "luma" })).document;
    expect(masked.clips[0]!.mask).toEqual({ shape: "ellipse", x_milli: 1000, y_milli: 0, width_milli: 600, height_milli: 600, feather_milli: 0, rotation_millideg: 0, invert: false });
    expect(masked.clips[0]!.matte).toBe("luma");
    expect(validateTimeline(masked)).toBeNull();
    const badMask = { ...masked, clips: [{ ...masked.clips[0]!, mask: { ...masked.clips[0]!.mask!, width_milli: 2001 } }] };
    expect(validateTimeline(badMask)).toMatch(/invalid mask/);
    const badShape = { ...masked, media: [{ ...masked.media[0]!, shape: { ...masked.media[0]!.shape!, fill: "red" } }] };
    expect(validateTimeline(badShape)).toMatch(/Shape .* is invalid/);
    const unmatted = ok(updateClip(masked, added.clipId!, { matte: null })).document;
    expect(unmatted.clips[0]!.matte).toBeUndefined();
    expect(serializedSize(masked)).toBeLessThan(1_500);
  });
});
