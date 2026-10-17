import { afterEach, describe, expect, it, vi } from "vitest";
import { ProgramPlayer } from "../src/media/timelinePlayer";
import type { Compositor } from "../src/render/compositor";
import { emptyTimeline, type TimelineMedia } from "../src/timeline/model";
import { addClip } from "../src/timeline/operations";

function media(id: string, duration_us = 4_000_000): TimelineMedia {
  return { id, name: `${id}.mp4`, size_bytes: 1, fingerprint: "", duration_us, width: 1280, height: 720, has_video: true, has_audio: true };
}
/** The player only sizes the canvas and hands layers to the compositor; neither needs WebGL here. */
function stubCompositor(): Compositor {
  return { canvas: { width: 0, height: 0 }, render: () => undefined, dispose: () => undefined } as unknown as Compositor;
}

describe("program player clock", () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it("reports integer microseconds, so the rounded playhead never reads back as a seek that restarts the streams", () => {
    const frames: FrameRequestCallback[] = [];
    vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { frames.push(callback); return frames.length; });
    vi.stubGlobal("cancelAnimationFrame", () => undefined);
    let now = 1000.125;
    vi.spyOn(performance, "now").mockImplementation(() => now);
    const reported: number[] = [];
    const player = new ProgramPlayer(stubCompositor(), { onTime: (time) => reported.push(time), onState: () => undefined });
    const added = addClip(emptyTimeline(), media("a"), 1, 0);
    if (!added.ok) throw new Error(added.reason);
    // Offline media: the clock runs without decoders, exactly as it does between restarts.
    player.setDocument(added.document, { media: () => null });
    player.play();
    const step = 16.6667;
    for (let frame = 0; frame < 5; frame++) { now += step; for (const callback of frames.splice(0)) callback(now); }
    player.pause();
    expect(reported.length).toBeGreaterThanOrEqual(5);
    expect(reported.every((time) => Number.isSafeInteger(time))).toBe(true);
    expect(Math.abs(reported.at(-1)! - 5 * step * 1000)).toBeLessThanOrEqual(0.5);
    expect(player.time).toBe(reported.at(-1));
  });
});
