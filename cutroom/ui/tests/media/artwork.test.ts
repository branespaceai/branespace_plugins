import { describe, expect, it } from "vitest";
import { accumulatePeaks, artworkWindow } from "../../src/media/artwork";

describe("artwork helpers", () => {
  it("folds planar samples into per-bin peaks by absolute value", () => {
    const peaks = new Float32Array(4);
    accumulatePeaks(peaks, [new Float32Array([0.1, -0.5, 0.2, 0.9]), new Float32Array([0.3, 0.1, -0.7, 0.0])], 0, 8);
    expect(peaks[0]).toBeCloseTo(0.5, 5); expect(peaks[1]).toBeCloseTo(0.9, 5); expect(peaks[2]).toBe(0); expect(peaks[3]).toBe(0);
    accumulatePeaks(peaks, [new Float32Array([0.4, 0.6])], 6, 8);
    expect(peaks[3]).toBeCloseTo(0.6, 5);
    accumulatePeaks(peaks, [new Float32Array([5])], 99, 8);
    expect(Array.from(peaks).every((value) => value <= 1)).toBe(true);
  });

  it("maps a trimmed clip window onto the full-media artwork", () => {
    expect(artworkWindow(10_000_000, 2_000_000, 4_000_000, 200)).toEqual({ widthPx: 500, offsetPx: -100 });
    expect(artworkWindow(0, 0, 4_000_000, 200)).toEqual({ widthPx: 200, offsetPx: 0 });
  });
});
