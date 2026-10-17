import { describe, expect, it } from "vitest";
import { layerMatrix, type Layer } from "../src/render/compositor";
import { IDENTITY_TRANSFORM } from "../src/timeline/model";
import { rasterTitle } from "../src/render/titles";
import { DEFAULT_TITLE } from "../src/timeline/effects";

function layer(width: number, height: number, overrides: Partial<Layer> = {}): Layer {
  return { image: {} as unknown as ImageBitmap, width, height, transform: { ...IDENTITY_TRANSFORM }, opacity: 1, effects: [], ...overrides };
}
function apply(matrix: Float32Array, x: number, y: number): [number, number] {
  return [matrix[0]! * x + matrix[3]! * y + matrix[6]!, matrix[1]! * x + matrix[4]! * y + matrix[7]!];
}

describe("layer matrix", () => {
  it("fits a same-aspect source to the full frame and a square source by height", () => {
    const full = layerMatrix(layer(1920, 1080), 1920, 1080);
    expect(apply(full, 1, 1)).toEqual([1, 1]);
    expect(apply(full, -1, -1)).toEqual([-1, -1]);
    const square = layerMatrix(layer(1080, 1080), 1920, 1080);
    const [right, top] = apply(square, 1, 1);
    expect(right).toBeCloseTo(1080 / 1920, 5);
    expect(top).toBeCloseTo(1, 5);
  });
  it("applies scale, offset, rotation and slide transitions in frame units", () => {
    const scaled = layerMatrix(layer(1920, 1080, { transform: { x_milli: 250, y_milli: -500, scale_milli: 500, rotation_millideg: 0 } }), 1920, 1080);
    expect(apply(scaled, 1, 1)[0]).toBeCloseTo(0.5 + 0.5, 5);
    expect(apply(scaled, 1, 1)[1]).toBeCloseTo(0.5 + 1, 5);
    const rotated = layerMatrix(layer(1080, 1080, { transform: { ...IDENTITY_TRANSFORM, rotation_millideg: 90_000 } }), 1080, 1080);
    const [x, y] = apply(rotated, 1, 0);
    expect(Math.abs(x)).toBeLessThan(1e-6);
    expect(Math.abs(Math.abs(y) - 1)).toBeLessThan(1e-6);
    const sliding = layerMatrix(layer(1920, 1080, { transition: { type: "slide_left", progress: 0.25 } }), 1920, 1080);
    expect(apply(sliding, 0, 0)[0]).toBeCloseTo(1.5, 5);
  });
});

describe("title raster", () => {
  it("renders onto a frame-sized transparent canvas and caches by spec", () => {
    const first = rasterTitle({ ...DEFAULT_TITLE, text: "Hello world" }, 640, 360);
    expect(first.width).toBe(640);
    expect(first.height).toBe(360);
    expect(rasterTitle({ ...DEFAULT_TITLE, text: "Hello world" }, 640, 360)).toBe(first);
    expect(rasterTitle({ ...DEFAULT_TITLE, text: "Other" }, 640, 360)).not.toBe(first);
  });
});
