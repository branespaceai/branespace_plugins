import { describe, expect, it } from "vitest";
import { TimelineHistory } from "../src/timeline/history";
import { clipEnd, emptyTimeline, serializedSize, timelineDuration, validateTimeline, videoClipAt, type TimelineMedia } from "../src/timeline/model";
import { addClip, addEffect, addTitle, moveClip, nearestFreeStart, removeClip, removeEffect, setTrackFlags, splitClip, trimClipEnd, trimClipStart, updateClip, updateEffect, updateTitle } from "../src/timeline/operations";
import { DEFAULT_TITLE, defaultParams } from "../src/timeline/effects";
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
