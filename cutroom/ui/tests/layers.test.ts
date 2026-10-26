import { describe, expect, it } from "vitest";
import { buildLayers, clipOpacity, clipsNeededAt, matteClipFor, outgoingFor, outgoingOpacity } from "../src/render/layers";
import { clipHasGain, clipMaskAt, clipTransformAt, gainAt, gainEnvelope } from "../src/timeline/keyframes";
import { emptyTimeline, type TimelineMedia } from "../src/timeline/model";
import { addClip, addShape, addTitle, applyClipEdit, setAnimated, setKeyframeEase, setTrackFlags, updateClip } from "../src/timeline/operations";
import { DEFAULT_SHAPE, DEFAULT_TITLE } from "../src/timeline/effects";

function media(id: string, duration_us = 4_000_000): TimelineMedia {
  return { id, name: `${id}.mp4`, size_bytes: 1, fingerprint: "", duration_us, width: 1280, height: 720, has_video: true, has_audio: true };
}
function ok<T extends { ok: boolean }>(result: T): Extract<T, { ok: true }> {
  if (!result.ok) throw new Error((result as unknown as { reason: string }).reason);
  return result as Extract<T, { ok: true }>;
}

describe("layer composition", () => {
  it("computes fades and transition opacities and finds the outgoing clip", () => {
    let document = emptyTimeline();
    const first = ok(addClip(document, media("a"), 1, 0)); document = first.document;
    const second = ok(addClip(document, media("b"), 1, 4_000_000)); document = second.document;
    document = ok(updateClip(document, second.clipId!, { transition_in: { type: "cross_dissolve", duration_us: 1_000_000 }, fade_out_us: 1_000_000 })).document;
    const incoming = document.clips[1]!; const outgoing = document.clips[0]!;
    expect(outgoingFor(document, incoming, 4_500_000)?.id).toBe(outgoing.id);
    expect(outgoingFor(document, incoming, 5_500_000)).toBeNull();
    expect(clipOpacity(incoming, 4_500_000, true)).toBeCloseTo(0.5, 5);
    expect(clipOpacity(incoming, 7_500_000, true)).toBeCloseTo(0.5, 5);
    expect(clipsNeededAt(document, 4_500_000).map((clip) => clip.id).sort()).toEqual([outgoing.id, incoming.id].sort());
    expect(clipsNeededAt(document, 6_000_000).map((clip) => clip.id)).toEqual([incoming.id]);
  });

  it("stacks title layers over video layers and skips clips without frames", () => {
    let document = emptyTimeline();
    document = ok(addClip(document, media("a"), 1, 0)).document;
    document = ok(addTitle(document, { ...DEFAULT_TITLE, text: "Over" }, 0, 0)).document;
    const layers = buildLayers(document, 1_000_000, () => null, 640, 360);
    expect(layers).toHaveLength(1);
    expect(layers[0]!.width).toBe(640);
    const fake = { displayWidth: 1280, displayHeight: 720 } as unknown as VideoFrame;
    const both = buildLayers(document, 1_000_000, (clip) => clip.track === 1 ? fake : null, 640, 360);
    expect(both).toHaveLength(2);
    expect(both[0]!.image).toBe(fake);
    expect(both[1]!.width).toBe(640);
  });

  it("skips hidden video tracks when collecting clips and layers", () => {
    let document = emptyTimeline();
    document = ok(addClip(document, media("a"), 1, 0)).document;
    document = ok(addClip(document, media("b"), 0, 0)).document;
    expect(clipsNeededAt(document, 1_000_000)).toHaveLength(2);
    document = ok(setTrackFlags(document, 0, { hidden: true })).document;
    expect(clipsNeededAt(document, 1_000_000).map((clip) => clip.media_id)).toEqual(["a"]);
    const frames = new Map<string, VideoFrame>();
    const fake = { displayWidth: 1280, displayHeight: 720 } as unknown as VideoFrame;
    for (const clip of document.clips) frames.set(clip.id, fake);
    const layers = buildLayers(document, 1_000_000, (clip) => frames.get(clip.id) ?? null, 1920, 1080);
    expect(layers).toHaveLength(1);
  });

  it("evaluates keyframed position and opacity through the layer builder, once for playback and render", () => {
    let document = emptyTimeline();
    const added = ok(addClip(document, media("a"), 1, 0)); document = added.document;
    const id = added.clipId!;
    document = ok(setAnimated(document, id, "x_milli", true, 0)).document;
    document = ok(applyClipEdit(document, id, { transform: { x_milli: 1000 }, opacity_milli: 500 }, 4_000_000)).document;
    document = ok(setAnimated(document, id, "opacity_milli", true, 4_000_000)).document;
    document = ok(applyClipEdit(document, id, { opacity_milli: 0 }, 0)).document;
    const clip = document.clips[0]!;
    expect(clipTransformAt(clip, 1_000_000)).toEqual({ x_milli: 250, y_milli: 0, scale_milli: 1000, rotation_millideg: 0 });
    const still = ok(setAnimated(document, id, "x_milli", false, 0)).document.clips[0]!;
    expect(clipTransformAt(still, 1_000_000)).toBe(still.transform);
    expect(clipOpacity(clip, 2_000_000, true)).toBeCloseTo(0.25, 5);
    const fake = { displayWidth: 1280, displayHeight: 720 } as unknown as VideoFrame;
    const layers = buildLayers(document, 3_000_000, () => fake, 1920, 1080);
    expect(layers).toHaveLength(1);
    expect(layers[0]!.transform.x_milli).toBe(750);
    expect(layers[0]!.opacity).toBeCloseTo(0.375, 5);
    const faded = ok(updateClip(document, id, { fade_in_us: 2_000_000 })).document;
    expect(clipOpacity(faded.clips[0]!, 1_000_000, true)).toBeCloseTo(0.0625, 5);
    const next = ok(addClip(faded, media("b"), 1, 4_000_000));
    const dipped = ok(updateClip(next.document, next.clipId!, { transition_in: { type: "dip_to_black", duration_us: 1_000_000 } })).document;
    expect(outgoingOpacity(dipped.clips[0]!, dipped.clips[1]!, 4_250_000)).toBeCloseTo(0.25, 5);
  });

  it("builds one gain envelope for playback and the offline mix from keyframes and fades", () => {
    let document = emptyTimeline();
    const added = ok(addClip(document, media("a"), 2, 0)); document = added.document;
    const id = added.clipId!;
    const flat = gainEnvelope(document.clips[0]!);
    expect(flat).toEqual([{ t_us: 0, level: 1 }, { t_us: 4_000_000, level: 1 }]);
    document = ok(updateClip(document, id, { fade_in_us: 1_000_000, fade_out_us: 1_000_000 })).document;
    expect(gainEnvelope(document.clips[0]!)).toEqual([{ t_us: 0, level: 0 }, { t_us: 1_000_000, level: 1 }, { t_us: 3_000_000, level: 1 }, { t_us: 4_000_000, level: 0 }]);
    document = ok(setAnimated(document, id, "gain_milli", true, 0)).document;
    document = ok(applyClipEdit(document, id, { gain_milli: 2000 }, 2_000_000)).document;
    document = ok(applyClipEdit(document, id, { gain_milli: 0 }, 4_000_000)).document;
    let clip = document.clips[0]!;
    expect(gainAt(clip, 2_000_000)).toBe(2);
    expect(gainAt(clip, 500_000)).toBeCloseTo(0.625, 5);
    expect(gainAt(clip, 3_000_000)).toBe(1);
    expect(gainAt(clip, 3_500_000)).toBeCloseTo(0.25, 5);
    expect(gainAt(clip, 9_000_000)).toBe(0);
    let envelope = gainEnvelope(clip, 250_000);
    expect(envelope.map((point) => point.t_us)).toEqual([0, 250_000, 500_000, 750_000, 1_000_000, 2_000_000, 3_000_000, 3_250_000, 3_500_000, 3_750_000, 4_000_000]);
    expect(envelope.every((point, index) => index === 0 || point.t_us > envelope[index - 1]!.t_us)).toBe(true);
    expect(envelope[4]!.level).toBe(1.5);
    expect(envelope.at(-1)!.level).toBe(0);
    document = ok(updateClip(document, id, { fade_in_us: 0, fade_out_us: 0 })).document;
    document = ok(setKeyframeEase(document, id, "gain_milli", 0, "ease_in_out")).document;
    clip = document.clips[0]!;
    envelope = gainEnvelope(clip, 500_000);
    expect(envelope.map((point) => point.t_us)).toEqual([0, 500_000, 1_000_000, 1_500_000, 2_000_000, 4_000_000]);
    expect(envelope[1]!.level).toBeCloseTo(1.156, 3);
    expect(clipHasGain(clip)).toBe(true);
    expect(clipHasGain({ ...clip, animation: { gain_milli: [{ t_us: 0, value: 0, ease: "linear" }] } })).toBe(false);
    expect(clipHasGain({ ...clip, animation: undefined, gain_milli: 0 })).toBe(false);
  });
});

describe("shapes, masks and track mattes", () => {
  it("rasterises shape media into frame-sized layers and carries the clip's mask evaluated at the time", () => {
    let document = emptyTimeline();
    const shape = ok(addShape(document, { ...DEFAULT_SHAPE, type: "ellipse" }, 1, 0)); document = shape.document;
    document = ok(updateClip(document, shape.clipId!, { mask: { shape: "ellipse", width_milli: 400 } })).document;
    document = ok(setAnimated(document, shape.clipId!, "mask_width_milli", true, 0)).document;
    document = ok(applyClipEdit(document, shape.clipId!, { mask: { width_milli: 1200 } }, 2_000_000)).document;
    const start = buildLayers(document, 0, () => null, 640, 360);
    expect(start).toHaveLength(1);
    expect(start[0]!.width).toBe(640);
    expect(start[0]!.mask).toMatchObject({ shape: "ellipse", width_milli: 400, height_milli: 600 });
    expect(buildLayers(document, 1_000_000, () => null, 640, 360)[0]!.mask!.width_milli).toBe(800);
    expect(clipMaskAt(document.clips[0]!, 2_000_000)!.width_milli).toBe(1200);
    const plain = ok(updateClip(document, shape.clipId!, { mask: null })).document;
    expect(plain.clips[0]!.mask).toBeUndefined();
    expect(plain.clips[0]!.animation).toBeUndefined();
  });
  it("uses the clip above as a track matte and draws it only inside the matte", () => {
    let document = emptyTimeline();
    document = ok(addClip(document, media("a"), 1, 0)).document;
    const star = ok(addShape(document, { ...DEFAULT_SHAPE, type: "star" }, 0, 0)); document = star.document;
    const fake = { displayWidth: 1280, displayHeight: 720 } as unknown as VideoFrame;
    expect(buildLayers(document, 1_000_000, () => fake, 640, 360)).toHaveLength(2);
    document = ok(updateClip(document, document.clips[0]!.id, { matte: "luma_inverted" })).document;
    expect(matteClipFor(document, document.clips[0]!, 1_000_000)?.id).toBe(star.clipId);
    const layers = buildLayers(document, 1_000_000, () => fake, 640, 360);
    expect(layers).toHaveLength(1);
    expect(layers[0]!.matte?.mode).toBe("luma_inverted");
    expect(layers[0]!.matte?.layer.width).toBe(640);
    expect(clipsNeededAt(document, 1_000_000)).toHaveLength(2);
    const hidden = ok(setTrackFlags(document, 0, { hidden: true })).document;
    expect(buildLayers(hidden, 1_000_000, () => fake, 640, 360)[0]!.matte).toBeUndefined();
  });
});
