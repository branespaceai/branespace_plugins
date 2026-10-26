import { describe, expect, it } from "vitest";
import { DEFAULT_SHAPE, DEFAULT_TITLE } from "../../src/timeline/effects";
import { emptyTimeline, type TimelineDocument, type TimelineMedia } from "../../src/timeline/model";
import { addClip, addEffect, addShape, addTitle, applyClipEdit, setAnimated, setTrackFlags, updateClip } from "../../src/timeline/operations";
import { fromStored, sameCut, STORAGE_LIMITS, storedProblem, toStored, type Stored, type StoredValue } from "../../src/timeline/storage";

const PRINT = `sha256:${"ab".repeat(32)}`;
function media(id: string, duration_us: number, overrides: Partial<TimelineMedia> = {}): TimelineMedia {
  return { id, name: `${id}.mp4`, size_bytes: 1000, fingerprint: PRINT, duration_us, width: 1280, height: 720, has_video: true, has_audio: true, ...overrides };
}
function ok<T extends { ok: boolean }>(result: T): Extract<T, { ok: true }> {
  if (!result.ok) throw new Error((result as unknown as { reason: string }).reason);
  return result as Extract<T, { ok: true }>;
}
/** A cut that uses every part of the vocabulary: a file clip with an effect, a transition, fades and keyframes, a title, an audio clip, track flags. */
export function richCut(): TimelineDocument {
  let document = emptyTimeline({ width: 1280, height: 720, fps_num: 30 });
  const first = ok(addClip(document, media("m1", 4_000_000), 1, 0)); document = first.document;
  const second = ok(addClip(document, media("m2", 2_000_000, { name: "b-roll.mov", has_audio: false }), 1, 4_000_000)); document = second.document;
  document = ok(addEffect(document, first.clipId!, "color")).document;
  document = ok(addEffect(document, first.clipId!, "blur")).document;
  document = ok(updateClip(document, second.clipId!, { transition_in: { type: "cross_dissolve", duration_us: 500_000 }, fade_out_us: 250_000, opacity_milli: 900 })).document;
  document = ok(setAnimated(document, first.clipId!, "x_milli", true, 0)).document;
  document = ok(applyClipEdit(document, first.clipId!, { transform: { x_milli: 600 } }, 2_000_000)).document;
  document = ok(addTitle(document, { ...DEFAULT_TITLE, text: "Hello", background: "#102030" }, 0, 1_000_000)).document;
  const shape = ok(addShape(document, { ...DEFAULT_SHAPE, type: "star", stroke: "#ffffff", stroke_px: 12 }, 0, 6_000_000)); document = shape.document;
  document = ok(updateClip(document, shape.clipId!, { mask: { shape: "ellipse", feather_milli: 120, invert: true }, matte: "alpha" })).document;
  document = ok(setAnimated(document, shape.clipId!, "mask_feather_milli", true, 6_000_000)).document;
  document = ok(applyClipEdit(document, shape.clipId!, { mask: { feather_milli: 400 } }, 8_000_000)).document;
  const audio = ok(addClip(document, media("m1", 4_000_000), 2, 0)); document = audio.document;
  document = ok(updateClip(document, audio.clipId!, { gain_milli: 800 })).document;
  document = ok(setTrackFlags(document, 3, { muted: true })).document;
  return document;
}
function walk(value: StoredValue, visit: (item: StoredValue) => void): void {
  visit(value);
  if (Array.isArray(value)) for (const item of value) walk(item, visit);
  else if (typeof value === "object") for (const item of Object.values(value)) walk(item, visit);
}
function clone(value: Stored): Stored { return JSON.parse(JSON.stringify(value)) as Stored; }

describe("stored timelines", () => {
  it("round-trips a rich cut through the closed stored form without nulls", () => {
    const document = richCut();
    const stored = toStored(document);
    walk(stored, (item) => { expect(item).not.toBeNull(); if (typeof item === "number") expect(Number.isSafeInteger(item)).toBe(true); });
    const title = (stored.media as Stored[]).find((item) => item.kind === "title")!;
    expect(title).not.toHaveProperty("width");
    expect((title.title as Stored).background).toBe("#102030");
    const clips = stored.clips as Stored[];
    expect(clips[0]).not.toHaveProperty("transition_in");
    expect(clips[0]!.animation).toEqual({ x_milli: [{ t_us: 0, value: 0, ease: "linear" }, { t_us: 2_000_000, value: 600, ease: "linear" }] });
    expect(clips[1]!.transition_in).toEqual({ type: "cross_dissolve", duration_us: 500_000 });
    expect((stored.tracks as Stored[])[3]).toEqual({ id: "a2", kind: "audio", name: "A2", muted: true });
    const star = (stored.media as Stored[]).find((item) => item.kind === "shape")!;
    expect(star.shape).toEqual({ type: "star", fill: "#4f9cf7", stroke: "#ffffff", stroke_px: 12, radius_milli: 0, points: 5, inner_milli: 500, width_milli: 500, height_milli: 300 });
    const masked = clips.find((clip) => clip.matte === "alpha")!;
    expect(masked.mask).toEqual({ shape: "ellipse", x_milli: 0, y_milli: 0, width_milli: 600, height_milli: 600, feather_milli: 120, rotation_millideg: 0, invert: true });
    const starClip = document.clips.find((clip) => clip.matte === "alpha")!;
    expect((masked.animation as Stored).mask_feather_milli).toEqual([{ t_us: 6_000_000 - starClip.start_us, value: 120, ease: "linear" }, { t_us: 8_000_000 - starClip.start_us, value: 400, ease: "linear" }]);
    expect(fromStored(JSON.parse(JSON.stringify(stored)))).toEqual(document);
    expect(sameCut(document, fromStored(stored))).toBe(true);
    expect(storedProblem(document)).toBeNull();
  });
  it("keeps a title's missing background and a file's missing size as null when read back", () => {
    let document = emptyTimeline();
    document = ok(addTitle(document, DEFAULT_TITLE, 0, 0)).document;
    document = ok(addClip(document, media("m1", 1_000_000, { width: null, height: null }), 1, 0)).document;
    const back = fromStored(toStored(document));
    expect(back.media[0]!.title!.background).toBeNull();
    expect(back.media[1]!.width).toBeNull();
    expect(back.clips[0]!.transition_in).toBeNull();
    expect(back.clips[0]!.animation).toBeUndefined();
  });
  it("refuses stored timelines outside the schema or the timeline invariants, naming the reason", () => {
    const base = toStored(richCut());
    const broken = (change: (stored: Stored) => void) => { const copy = clone(base); change(copy); return () => fromStored(copy); };
    expect(broken((stored) => { stored.schema = "cutroom.project.timeline.v2"; })).toThrow("unknown schema");
    expect(broken((stored) => { (stored.clips as Stored[])[0]!.extra = 1; })).toThrow("unknown field extra");
    expect(broken((stored) => { (stored.clips as Stored[])[0]!.start_us = 1.5; })).toThrow("clip start must be a whole number");
    expect(broken((stored) => { ((stored.clips as Stored[])[0]!.effects as Stored[])[0]!.type = "glow"; })).toThrow("effect type must be one of");
    expect(broken((stored) => { ((stored.clips as Stored[])[0]!.animation as Stored).x_milli = [{ t_us: 0, value: 9000, ease: "linear" }]; })).toThrow("keyframe value");
    expect(broken((stored) => { ((stored.clips as Stored[])[0]!.animation as Stored).x_milli = [{ t_us: 0, value: 0, ease: "bounce" }]; })).toThrow("easing");
    expect(broken((stored) => { (stored.media as Stored[])[0]!.name = "x".repeat(256); })).toThrow("media name");
    expect(broken((stored) => { (stored.media as Stored[])[0]!.width = null as unknown as StoredValue; })).toThrow("media width");
    expect(broken((stored) => { (stored.clips as Stored[])[1]!.start_us = 0; })).toThrow("Clips overlap");
    expect(broken((stored) => { (stored.media as Stored[])[2]!.title = undefined as unknown as StoredValue; })).toThrow("has no title");
    expect(broken((stored) => { ((stored.media as Stored[])[3]!.shape as Stored).points = 2; })).toThrow("shape points");
    const matted = (stored: Stored) => (stored.clips as Stored[]).find((clip) => clip.matte === "alpha")!;
    expect(broken((stored) => { (matted(stored).mask as Stored).shape = "triangle"; })).toThrow("mask shape");
    expect(broken((stored) => { matted(stored).matte = "difference"; })).toThrow("matte mode");
  });
  it("reports counts and lengths the record cannot hold before a proposal is built", () => {
    let document = emptyTimeline();
    for (let index = 0; index < STORAGE_LIMITS.media + 1; index++) document = { ...document, media: [...document.media, media(`m${index}`, 1_000_000)] };
    expect(storedProblem(document)).toContain(`at most ${STORAGE_LIMITS.media} media entries`);
    const named = ok(addClip(emptyTimeline(), media("m1", 1_000_000, { name: "n".repeat(300) }), 1, 0)).document;
    expect(storedProblem(named)).toContain("must have 1 to 255 characters");
  });
});
