// @vitest-environment node
import { describe, expect, it } from "vitest";
import { faceCount, signedVolume, triangulateCorners, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { defaults } from "../../src/geometry/objects/params";
import { parametricShape, SHAPES, type ShapeKind } from "../../src/geometry/shapes/parametric";
import { fillRings } from "../../src/geometry/shapes/regions";
import { DEFAULT_INTERPOLATION, makeKnot, shapePolylines, type Polyline, type Shape } from "../../src/geometry/shapes/spline";
import { bevelLines, extrudeLines, fillLines, latheLines, tubeLines } from "../../src/geometry/shapes/sweeps";

const shapeOf = (kind: ShapeKind, params: Record<string, number | boolean | string> = {}) => parametricShape(kind, { ...defaults(SHAPES[kind].params), ...params });
const linesOf = (shape: Shape, steps = 6) => shapePolylines(shape, { ...DEFAULT_INTERPOLATION, steps });
const square = (side: number, x = 0, y = 0): Shape => ({ splines: [{ closed: true, knots: [[x, y], [x + side, y], [x + side, y + side], [x, y + side]].map(([a, b]) => makeKnot("corner", [a!, b!, 0])) }] });
/** Total area of a mesh's faces, from its triangulation. */
function area(mesh: PolyMesh): number {
  const triangles = triangulateCorners(mesh);
  const p = mesh.positions, at = (corner: number) => mesh.faceVertices[corner]! * 3;
  let total = 0;
  for (let index = 0; index < triangles.length; index += 3) {
    const a = at(triangles[index]!), b = at(triangles[index + 1]!), c = at(triangles[index + 2]!);
    const u = [p[b]! - p[a]!, p[b + 1]! - p[a + 1]!, p[b + 2]! - p[a + 2]!], v = [p[c]! - p[a]!, p[c + 1]! - p[a + 1]!, p[c + 2]! - p[a + 2]!];
    total += Math.hypot(u[1]! * v[2]! - u[2]! * v[1]!, u[2]! * v[0]! - u[0]! * v[2]!, u[0]! * v[1]! - u[1]! * v[0]!) / 2;
  }
  return total;
}
const polygonArea = (line: Polyline) => {
  let total = 0;
  const n = line.points.length / 3;
  for (let index = 0; index < n; index += 1) {
    const next = (index + 1) % n;
    total += line.points[index * 3]! * line.points[next * 3 + 1]! - line.points[next * 3]! * line.points[index * 3 + 1]!;
  }
  return total / 2;
};

describe("parametric shapes", () => {
  it("draws circles, rounded rectangles, arcs, stars and helices as Bezier knots on true curves", () => {
    const circle = linesOf(shapeOf("circle", { radius: 25 }))[0]!;
    expect([shapeOf("circle").splines[0]!.knots.length, circle.points.length / 3, circle.closed]).toEqual([4, 28, true]);
    for (let index = 0; index < circle.points.length; index += 3) expect(Math.hypot(circle.points[index]!, circle.points[index + 1]!)).toBeCloseTo(25, 1);
    // A rectangle keeps four corners; rounded, eight knots; rounded by half its side, it is a circle of four.
    expect(shapeOf("rectangle").splines[0]!.knots.map((knot) => knot.type)).toEqual(["corner", "corner", "corner", "corner"]);
    expect(linesOf(shapeOf("rectangle"))[0]!.points.length / 3).toBe(4);
    expect(shapeOf("rectangle", { corner_radius: 5 }).splines[0]!.knots.length).toBe(8);
    expect(shapeOf("rectangle", { corner_radius: 25 }).splines[0]!.knots.length).toBe(4);
    const arc = shapeOf("arc", { from: 0, to: 180 }).splines[0]!;
    expect([arc.closed, arc.knots.length, arc.knots[0]!.point, arc.knots.at(-1)!.point.map((value) => Math.round(value))]).toEqual([false, 3, [25, 0, 0], [-25, 0, 0]]);
    expect(shapeOf("arc", { pie: true }).splines[0]!.knots.length).toBe(3);
    expect(shapeOf("star", { points: 5 }).splines[0]!.knots.length).toBe(10);
    expect(shapeOf("donut").splines.length).toBe(2);
    const helix = shapeOf("helix", { radius1: 10, radius2: 20, height: 40, turns: 2 }).splines[0]!;
    expect([helix.knots.length, helix.knots[0]!.point, helix.knots.at(-1)!.point.map((value) => Math.round(value * 1e6) / 1e6 || 0)]).toEqual([9, [10, 0, 0], [20, 0, 40]]);
  });
});

describe("filling and caps", () => {
  it("fills outlines and their holes as one polygon each, and triangulates hollow faces correctly", () => {
    const donut = linesOf(shapeOf("donut", { radius1: 25, radius2: 15 }));
    const rings = donut.map((line) => Array.from({ length: line.points.length / 3 }, (_, index) => [line.points[index * 3]!, line.points[index * 3 + 1]!] as const));
    const filled = fillRings(rings);
    expect([filled.length, filled[0]!.length]).toEqual([1, 28 + 28 + 2]);
    const mesh = fillLines(donut);
    expect(area(mesh)).toBeCloseTo(polygonArea(donut[0]!) - Math.abs(polygonArea(donut[1]!)), 6);
    // An L, whose fan from its first corner would cover its hollow.
    const ell: Shape = { splines: [{ closed: true, knots: [[0, 0], [20, 0], [20, 10], [10, 10], [10, 20], [0, 20]].map(([x, y]) => makeKnot("corner", [x!, y!, 0])) }] };
    expect([faceCount(fillLines(linesOf(ell))), area(fillLines(linesOf(ell)))]).toEqual([1, 300]);
  });
});

describe("shape modifiers", () => {
  it("extrudes closed shapes into closed solids facing out, open ones into walls, and nothing into a flat fill", () => {
    const solid = extrudeLines(linesOf(square(10)), { amount: 5, segments: 2, capStart: true, capEnd: true, smooth: true });
    expect([faceCount(solid), signedVolume(solid)]).toEqual([4 * 2 + 2, 500]);
    expect(signedVolume(extrudeLines(linesOf(square(10)), { amount: -5, segments: 1, capStart: true, capEnd: true, smooth: false }))).toBeCloseTo(500, 9);
    const donut = linesOf(shapeOf("donut"));
    const ring = extrudeLines(donut, { amount: 10, segments: 1, capStart: true, capEnd: true, smooth: true });
    expect(signedVolume(ring)).toBeCloseTo((polygonArea(donut[0]!) - Math.abs(polygonArea(donut[1]!))) * 10, 3);
    expect(faceCount(extrudeLines(linesOf(square(10)), { amount: 0, segments: 1, capStart: true, capEnd: true, smooth: true }))).toBe(1);
    const open: Shape = { splines: [{ closed: false, knots: [makeKnot("corner", [0, 0, 0]), makeKnot("corner", [10, 0, 0])] }] };
    expect(faceCount(extrudeLines(linesOf(open), { amount: 5, segments: 1, capStart: true, capEnd: true, smooth: true }))).toBe(1);
  });

  it("lathes a profile about its edge into a solid facing out, and bevels in levels", () => {
    const profile = square(10, 10, 0);
    const solid = latheLines(linesOf(profile), { degrees: 360, segments: 16, axis: "y", align: "min", weldCore: true, flip: false, capStart: true, capEnd: true, smooth: true });
    // A cylinder of radius 10 and height 10, as a 16-sided prism.
    expect(signedVolume(solid)).toBeCloseTo(8 * 100 * Math.sin(Math.PI / 8) * 10, 3);
    const half = latheLines(linesOf(profile), { degrees: 180, segments: 8, axis: "y", align: "min", weldCore: true, flip: false, capStart: true, capEnd: true, smooth: true });
    expect(signedVolume(half)).toBeCloseTo(4 * 100 * Math.sin(Math.PI / 8) * 10, 3);
    expect(signedVolume(latheLines(linesOf(profile), { degrees: 360, segments: 16, axis: "y", align: "min", weldCore: true, flip: true, capStart: true, capEnd: true, smooth: true }))).toBeLessThan(0);
    // A frustum: a 10 by 10 base drawn in by 2 all round over a height of 10.
    const bevel = bevelLines(linesOf(square(10)), { startOutline: 0, levels: [{ height: 10, outline: -2 }], segments: 1, smoothAcross: false, capStart: true, capEnd: true });
    expect(signedVolume(bevel)).toBeCloseTo((10 / 3) * (100 + 36 + Math.sqrt(100 * 36)), 6);
  });

  it("renders splines as tubes that face out", () => {
    const tube = tubeLines(linesOf(shapeOf("circle", { radius: 25 })), 2, 12, 0);
    expect(faceCount(tube)).toBe(28 * 12);
    expect(signedVolume(tube)).toBeGreaterThan(0);
  });
});
