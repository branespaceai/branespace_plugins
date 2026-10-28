// @vitest-environment node
import { describe, expect, it } from "vitest";
import { faceCount, signedVolume, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { defaults } from "../../src/geometry/objects/params";
import { curveValue, LOFT_PARAMS, loftMesh, loftOptions } from "../../src/geometry/shapes/loft";
import { parametricShape, SHAPES } from "../../src/geometry/shapes/parametric";
import { frameAt, locate, pathLine, pointAt } from "../../src/geometry/shapes/paths";
import { DEFAULT_INTERPOLATION, makeKnot, type Shape } from "../../src/geometry/shapes/spline";

const line = (...points: [number, number, number][]): Shape => ({ splines: [{ closed: false, knots: points.map((point) => makeKnot("corner", point)) }] });
const square = (side: number): Shape => {
  const h = side / 2;
  return { splines: [{ closed: true, knots: [[-h, -h], [h, -h], [h, h], [-h, h]].map(([x, y]) => makeKnot("corner", [x!, y!, 0])) }] };
};
const circle = (radius: number) => parametricShape("circle", { ...defaults(SHAPES.circle.params), radius });
const options = (extra: Record<string, number | boolean> = {}) => loftOptions({ ...defaults(LOFT_PARAMS), ...extra }, {});
const vertex = (mesh: PolyMesh, index: number) => [0, 1, 2].map((axis) => Math.round(mesh.positions[index * 3 + axis]! * 1e6) / 1e6 || 0);

describe("paths", () => {
  it("finds points along a path by length or segment by segment", () => {
    const path = pathLine(line([0, 0, 0], [10, 0, 0], [10, 30, 0]), DEFAULT_INTERPOLATION)!;
    expect([path.length, path.closed]).toEqual([40, false]);
    expect(pointAt(path, 0.25, true)).toEqual([10, 0, 0]);
    // Segment by segment, half way is the corner, however long each segment is.
    expect(pointAt(path, 0.5, false)).toEqual([10, 0, 0]);
    expect(locate(path, 1, true)).toEqual({ piece: 1, t: 1 });
    const frame = frameAt(path, 0.1, true);
    expect([frame.tangent, frame.binormal, frame.normal].map((v) => v.map((value) => Math.round(value * 1e6) / 1e6 || 0))).toEqual([[1, 0, 0], [0, 0, 1], [0, 1, 0]]);
  });
});

describe("loft", () => {
  it("sweeps a section along a path into a capped solid facing out", () => {
    const { mesh } = loftMesh(line([0, 0, 0], [0, 0, 40]), [{ at: 0, shape: square(10) }], options({ path_steps: 0, optimize_shapes: true }));
    // A box 10 by 10 by 40: four walls and two caps; without Optimize Shapes, each straight side would have Shape Steps too.
    expect([faceCount(mesh), signedVolume(mesh)]).toEqual([6, expect.any(Number)]);
    expect(signedVolume(mesh)).toBeCloseTo(4000, 6);
    const open = loftMesh(line([0, 0, 0], [0, 0, 40]), [{ at: 0, shape: square(10) }], options({ path_steps: 0, optimize_shapes: true, cap_start: false, cap_end: false })).mesh;
    expect(faceCount(open)).toBe(4);
    const flipped = loftMesh(line([0, 0, 0], [0, 0, 40]), [{ at: 0, shape: square(10) }], options({ path_steps: 0, flip: true })).mesh;
    expect(signedVolume(flipped)).toBeCloseTo(-4000, 6);
  });

  it("joins the ends of a closed path, and keeps sections upright along a flat one", () => {
    const ring = loftMesh(circle(30), [{ at: 0, shape: circle(5) }], options()).mesh;
    expect(signedVolume(ring)).toBeGreaterThan(0);
    // A square section along a path in the ground plane stands up: its corners rise 5 above and below the path.
    const along = loftMesh(line([0, 0, 0], [50, 0, 0]), [{ at: 0, shape: square(10) }], options({ path_steps: 0 })).mesh;
    const heights = Array.from({ length: along.positions.length / 3 }, (_, index) => vertex(along, index)[2]);
    expect([Math.min(...heights), Math.max(...heights)]).toEqual([-5, 5]);
  });

  it("blends from one section to the next and follows the deformation curves", () => {
    const blended = loftMesh(line([0, 0, 0], [0, 0, 10]), [{ at: 0, shape: square(10) }, { at: 100, shape: square(2) }], options({ path_steps: 0 })).mesh;
    expect(signedVolume(blended)).toBeCloseTo((10 / 3) * (100 + 4 + Math.sqrt(400)), 6);
    // Scaled from 100 down to 0 per cent, the box becomes a pyramid.
    const scaled = loftMesh(line([0, 0, 0], [0, 0, 30]), [{ at: 0, shape: square(10) }], loftOptions({ ...defaults(LOFT_PARAMS), path_steps: 0 }, { scale: { on: true, points: [[0, 100], [100, 0]] } })).mesh;
    expect(signedVolume(scaled)).toBeCloseTo(1000, 6);
    const twisted = loftMesh(line([0, 0, 0], [0, 0, 30]), [{ at: 0, shape: square(10) }], loftOptions({ ...defaults(LOFT_PARAMS), path_steps: 0, optimize_shapes: true }, { twist: { on: true, points: [[0, 0], [100, 45]] } })).mesh;
    // Turned 45 degrees at the end, the square's first corner (-5, -5) comes to (0, -7.071) across the path.
    expect(vertex(twisted, 4).map((value) => Math.round(value * 1000) / 1000)).toEqual([0, -7.071, 30]);
    expect([curveValue([[0, 100], [50, 50], [100, 50]], 25), curveValue([[0, 10]], 70)]).toEqual([75, 10]);
    const different = loftMesh(line([0, 0, 0], [0, 0, 10]), [{ at: 0, shape: square(10) }, { at: 100, shape: { splines: [...square(10).splines, ...square(2).splines] } }], options());
    expect(different.note).toBe("The shapes have different numbers of splines; the loft uses the 1 they all have.");
    expect(loftMesh(line([0, 0, 0], [0, 0, 10]), [], options()).note).toBe("Get a shape to loft along the path.");
  });
});
