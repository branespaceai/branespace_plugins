// @vitest-environment node
import { Matrix4 } from "three";
import { describe, expect, it } from "vitest";
import {
  allItems, attachShape, breakKnots, closeSplines, deleteItems, detachSplines, divideSegments, makeFirst, moveHandle, outlineSplines,
  refineSegment, reverseSplines, selectedKnots, setKnotType, transformKnots, validItems, weldKnots,
} from "../../src/geometry/shapes/editing";
import { defaults } from "../../src/geometry/objects/params";
import { parametricShape, SHAPES } from "../../src/geometry/shapes/parametric";
import { bezierAt, makeKnot, segmentControls, segmentCount, type Shape, type Spline } from "../../src/geometry/shapes/spline";

const corner = (x: number, y: number) => makeKnot("corner", [x, y, 0]);
const open = (...points: [number, number][]): Spline => ({ closed: false, knots: points.map(([x, y]) => corner(x, y)) });
const closed = (...points: [number, number][]): Spline => ({ closed: true, knots: points.map(([x, y]) => corner(x, y)) });
const shapeOf = (...splines: Spline[]): Shape => ({ splines });
const points = (shape: Shape) => shape.splines.map((spline) => [spline.closed, spline.knots.map((knot) => [knot.point[0], knot.point[1]])]);
const circle = () => parametricShape("circle", { ...defaults(SHAPES.circle.params), radius: 10 });
/** Points along every segment of the shape, as its curves draw them. */
const trace = (shape: Shape) => shape.splines.flatMap((spline) => Array.from({ length: segmentCount(spline) }, (_, segment) => [0.25, 0.5, 0.75].map((t) => bezierAt(segmentControls(spline, segment), t))));
const radiusAt = (shape: Shape, spline = 0) => Array.from({ length: 16 }, (_, index) => {
  const s = shape.splines[spline]!;
  const p = bezierAt(segmentControls(s, index % segmentCount(s)), (index % 4) / 4 + 0.1);
  return Math.hypot(p[0], p[1]);
});

describe("editable spline edits", () => {
  it("names sub-objects through the shape and moves knots with their handles", () => {
    const shape = shapeOf(open([0, 0], [10, 0], [10, 10]), closed([0, 0], [5, 0], [5, 5]));
    expect([allItems(shape, "vertex"), allItems(shape, "segment"), allItems(shape, "spline")]).toEqual([[0, 1, 2, 3, 4, 5], [0, 1, 3, 4, 5], [0, 1]]);
    expect([...validItems(shape, "segment", new Set([1, 2, 5]))]).toEqual([1, 5]);
    expect(selectedKnots(shape, "segment", new Set([5]))).toEqual([3, 5]);
    expect(selectedKnots(shape, "spline", new Set([0]))).toEqual([0, 1, 2]);
    const moved = transformKnots(circle(), [0], new Matrix4().makeTranslation(5, 0, 0));
    // Moved knots are stored as a scene file keeps numbers; their handles move along unchanged.
    expect(moved.splines[0]!.knots[0]!.point).toEqual([15, 0, 0]);
    expect(moved.splines[0]!.knots[0]!.out[1]).toBeCloseTo(circle().splines[0]!.knots[0]!.out[1], 8);
  });

  it("sets vertex types and pulls Bezier handles, mirrored or free", () => {
    const line = shapeOf(open([0, 0], [10, 0], [20, 10]));
    const smooth = setKnotType(line, [1], "smooth");
    expect(smooth.splines[0]!.knots[1]!.type).toBe("smooth");
    const bezier = setKnotType(line, [1], "bezier").splines[0]!.knots[1]!;
    expect([bezier.type, bezier.in.map((value, axis) => value + bezier.out[axis]!)]).toEqual(["bezier", [0, 0, 0]]);
    const pulled = moveHandle(setKnotType(line, [1], "bezier"), 1, "out", [4, 2, 0]).splines[0]!.knots[1]!;
    expect([pulled.out, pulled.in]).toEqual([[4, 2, 0], [-4, -2, 0]]);
    const free = moveHandle(setKnotType(line, [1], "bezier_corner"), 1, "out", [4, 2, 0]).splines[0]!.knots[1]!;
    expect(free.in).toEqual(setKnotType(line, [1], "bezier_corner").splines[0]!.knots[1]!.in);
    expect(setKnotType(setKnotType(line, [1], "bezier"), [1], "corner").splines[0]!.knots[1]).toEqual(corner(10, 0));
  });

  it("refines and divides segments without moving the curve", () => {
    const refined = refineSegment(circle(), 0, 0.3);
    expect(refined.splines[0]!.knots.length).toBe(5);
    expect(Math.max(...radiusAt(refined).map((radius) => Math.abs(radius - 10)))).toBeLessThan(0.01);
    const divided = divideSegments(circle(), [0, 2], 3);
    expect(divided.splines[0]!.knots.length).toBe(10);
    expect(Math.max(...radiusAt(divided).map((radius) => Math.abs(radius - 10)))).toBeLessThan(0.01);
    expect(points(divideSegments(shapeOf(open([0, 0], [8, 0])), [0], 3))).toEqual([[false, [[0, 0], [2, 0], [4, 0], [6, 0], [8, 0]]]]);
  });

  it("deletes vertices, segments and splines, and breaks splines apart", () => {
    const square = shapeOf(closed([0, 0], [10, 0], [10, 10], [0, 10]));
    expect(points(deleteItems(square, "vertex", new Set([1])))).toEqual([[true, [[0, 0], [10, 10], [0, 10]]]]);
    expect(points(deleteItems(square, "segment", new Set([1])))).toEqual([[false, [[10, 10], [0, 10], [0, 0], [10, 0]]]]);
    expect(points(deleteItems(shapeOf(open([0, 0], [1, 0], [2, 0], [3, 0])), "segment", new Set([1])))).toEqual([[false, [[0, 0], [1, 0]]], [false, [[2, 0], [3, 0]]]]);
    expect(deleteItems(square, "spline", new Set([0])).splines).toEqual([]);
    expect(points(breakKnots(square, [2]))).toEqual([[false, [[10, 10], [0, 10], [0, 0], [10, 0], [10, 10]]]]);
    expect(points(breakKnots(shapeOf(open([0, 0], [1, 0], [2, 0])), [1]))).toEqual([[false, [[0, 0], [1, 0]]], [false, [[1, 0], [2, 0]]]]);
    // A broken curve keeps its shape on both sides.
    expect(trace(breakKnots(circle(), [1])).flat().map((p) => Math.round(Math.hypot(p[0], p[1]) * 100) / 100)).toEqual(new Array(12).fill(10));
  });

  it("welds neighbours, closes a spline whose ends meet, and joins the ends of two splines", () => {
    const near = shapeOf(open([0, 0], [10, 0], [10.05, 0], [20, 0]));
    expect(points(weldKnots(near, [1, 2], 0.1))).toEqual([[false, [[0, 0], [10.025, 0], [20, 0]]]]);
    expect(weldKnots(near, [1, 2], 0.01)).toBe(near);
    const ring = shapeOf(open([0, 0], [10, 0], [10, 10], [0.01, 0]));
    expect(points(weldKnots(ring, [0, 3], 0.1))).toEqual([[true, [[0.005, 0], [10, 0], [10, 10]]]]);
    // Two lines meeting end to start in reverse: the second is turned round to follow on.
    const two = shapeOf(open([0, 0], [10, 0]), open([20, 0], [10, 0]));
    expect(points(weldKnots(two, [1, 3], 0.1))).toEqual([[false, [[0, 0], [10, 0], [20, 0]]]]);
    // Three pairs at once make one closed triangle, whichever knot it starts from.
    const square = shapeOf(open([0, 0], [10, 0]), open([10, 0], [10, 10]), open([10, 10], [0, 0]));
    const triangle = weldKnots(square, [0, 1, 2, 3, 4, 5], 0.1).splines;
    expect([triangle.length, triangle[0]!.closed, triangle[0]!.knots.map((knot) => knot.point.join()).sort()]).toEqual([1, true, ["0,0,0", "10,0,0", "10,10,0"]]);
  });

  it("makes a knot first, closes, reverses, outlines, detaches and attaches splines", () => {
    const square = shapeOf(closed([0, 0], [10, 0], [10, 10], [0, 10]));
    expect(points(makeFirst(square, 2))).toEqual([[true, [[10, 10], [0, 10], [0, 0], [10, 0]]]]);
    expect(points(makeFirst(shapeOf(open([0, 0], [1, 0], [2, 0])), 2))).toEqual([[false, [[2, 0], [1, 0], [0, 0]]]]);
    expect(makeFirst(shapeOf(open([0, 0], [1, 0], [2, 0])), 1).splines[0]!.knots[0]!.point).toEqual([0, 0, 0]);
    expect(closeSplines(shapeOf(open([0, 0], [1, 0], [1, 1])), new Set([0])).splines[0]!.closed).toBe(true);
    expect(points(reverseSplines(shapeOf(open([0, 0], [1, 0])), new Set([0])))).toEqual([[false, [[1, 0], [0, 0]]]]);
    // A circle drawn anticlockwise outlines outward, its copy still a circle.
    const outlined = outlineSplines(circle(), new Set([0]), 2, false);
    expect([outlined.splines.length, Math.max(...radiusAt(outlined, 1).map((radius) => Math.abs(radius - 12)))]).toEqual([2, expect.any(Number)]);
    expect(Math.max(...radiusAt(outlined, 1).map((radius) => Math.abs(radius - 12)))).toBeLessThan(0.02);
    const band = outlineSplines(shapeOf(open([0, 0], [10, 0])), new Set([0]), 2, true);
    expect(points(band)).toEqual([[true, [[0, 1], [10, 1], [10, -1], [0, -1]]]]);
    const { rest, part } = detachSplines(shapeOf(open([0, 0], [1, 0]), open([5, 5], [6, 5])), new Set([1]));
    expect([points(rest), points(part)]).toEqual([[[false, [[0, 0], [1, 0]]]], [[false, [[5, 5], [6, 5]]]]]);
    expect(points(attachShape(rest, part, new Matrix4().makeTranslation(1, 0, 0)))).toEqual([[false, [[0, 0], [1, 0]]], [false, [[6, 5], [7, 5]]]]);
  });
});
