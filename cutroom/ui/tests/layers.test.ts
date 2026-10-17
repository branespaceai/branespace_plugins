import { describe, expect, it } from "vitest";
import { buildLayers, clipOpacity, clipsNeededAt, outgoingFor } from "../src/render/layers";
import { emptyTimeline, type TimelineMedia } from "../src/timeline/model";
import { addClip, addTitle, setTrackFlags, updateClip } from "../src/timeline/operations";
import { DEFAULT_TITLE } from "../src/timeline/effects";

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
});
