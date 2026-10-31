// @vitest-environment node
import { Matrix4 } from "three";
import { describe, expect, it } from "vitest";
import type { PolyMesh } from "../../src/geometry/mesh/polymesh";
import { displacePositions } from "../../src/geometry/modifiers/displace";
import { ffdPositions, latticeBox, latticeEdges, latticePoints, movedLattice } from "../../src/geometry/modifiers/ffd";
import { MODIFIERS, type ModifierKind } from "../../src/geometry/modifiers/registry";
import { defaults, type ParamValues } from "../../src/geometry/objects/params";
import { makeKnot, type Shape } from "../../src/geometry/shapes/spline";
import { newMap } from "../../src/textures/maps";

const round = (values: ArrayLike<number>) => Array.from(values, (value) => Math.round(value * 1000) / 1000);
const params = (kind: ModifierKind, values: Record<string, number | boolean | string> = {}): ParamValues => ({ ...defaults(MODIFIERS[kind].params), ...values });
/** The eight corners of a 20-unit box standing on the grid, and its middle. */
const corners = new Float32Array([-10, -10, 0, 10, -10, 0, -10, 10, 0, 10, 10, 0, -10, -10, 20, 10, -10, 20, -10, 10, 20, 10, 10, 20, 0, 0, 10]);

describe("FFD lattices", () => {
  it("fit the box round their points, a flat side a hundredth of the longest thick, and keep their points in x, y, z order", () => {
    expect(latticeBox(corners)).toEqual({ min: [-10, -10, 0], size: [20, 20, 20] });
    expect(latticeBox(new Float32Array([0, 0, 5, 100, 50, 5]))).toEqual({ min: [0, 0, 4.5], size: [100, 50, 1] });
    const box = latticeBox(corners);
    expect(round(latticePoints(box, 2))).toEqual(round(corners.subarray(0, 24)));
    expect(round(latticePoints(box, 3).subarray(13 * 3, 13 * 3 + 3))).toEqual([0, 0, 10]);
    // Neighbours along each axis: 12, 54 and 144 edges.
    expect([2, 3, 4].map((sides) => latticeEdges(sides).length / 2)).toEqual([12, 54, 144]);
  });

  it("move points with the control points that pull on them, and none until one moves", () => {
    expect(ffdPositions(corners, 2, undefined)).toBe(corners);
    const box = latticeBox(corners);
    // The top corner at +x +y pulled up by half the box.
    const moves = movedLattice(box, 2, undefined, [7], new Matrix4().makeTranslation(0, 0, 10));
    expect(round(moves.subarray(21, 24))).toEqual([0, 0, 0.5]);
    const moved = ffdPositions(corners, 2, moves);
    // That corner follows it all the way, the others not at all, and the middle by an eighth.
    expect(round(moved.subarray(21, 24))).toEqual([10, 10, 30]);
    expect(round(moved.subarray(0, 21))).toEqual(round(corners.subarray(0, 21)));
    expect(round(moved.subarray(24, 27))).toEqual([0, 0, 11.25]);
    // Moves are fractions of the box, so a larger object bends alike.
    const twice = corners.map((value) => value * 2);
    expect(round(ffdPositions(twice, 2, moves).subarray(21, 24))).toEqual([20, 20, 60]);
    // Moving again starts from where the control point stands; points outside the lattice are ignored.
    const again = movedLattice(box, 2, moves, [7, 8, -1], new Matrix4().makeScale(2, 1, 1));
    expect(round(again.subarray(21, 24))).toEqual([0.5, 0, 0.5]);
  });

  it("bend a shape's knots and handles, so it stays a shape", () => {
    const shape: Shape = { splines: [{ closed: false, knots: [makeKnot("corner", [0, 0, 0]), makeKnot("bezier", [100, 0, 0], [-20, 0, 0], [20, 0, 0])] }] };
    const box = latticeBox(new Float32Array([0, 0, 0, 100, 0, 0, 80, 0, 0, 120, 0, 0]));
    const lattice = movedLattice(box, 2, undefined, [1, 3, 5, 7], new Matrix4().makeTranslation(0, 30, 0));
    const result = MODIFIERS.ffd2.shape!({ shape, lines: [] }, params("ffd2"), { lattice });
    const bent = "shape" in result ? result.shape.splines[0]!.knots : [];
    // The knot at x 100 of a lattice from 0 to 120 rises by five sixths of the move.
    expect([bent.length, round(bent[0]!.point), round(bent[1]!.point)]).toEqual([2, [0, 0, 0], [100, 25, 0]]);
  });
});

describe("Displace", () => {
  const plane = new Float32Array([-10, -10, 0, 10, -10, 0, -10, 10, 0, 10, 10, 0]);

  it("push every point the whole Strength along the axis without a map, and nothing at Strength 0", () => {
    expect(displacePositions(plane, params("displace"), undefined)).toBe(plane);
    expect(round(displacePositions(plane, params("displace", { strength: 5 }), undefined))).toEqual([-10, -10, 5, 10, -10, 5, -10, 10, 5, 10, 10, 5]);
    expect(round(displacePositions(plane, params("displace", { strength: 5, axis: "x" }), undefined)).filter((_, index) => index % 3 === 0)).toEqual([-5, 15, -5, 15]);
    // Luminance Center keeps its brightness in place: white goes half the way over a centre of 0.5.
    expect(round(displacePositions(plane, params("displace", { strength: 4, luminance_center: true }), undefined))[2]).toBe(2);
  });

  it("push by the map's brightness and fade with Decay away from the gizmo", () => {
    // One checker tile across the plane (its corners set the gizmo): a dark and a light check push by their brightness.
    const checker = { ...newMap("checker"), params: { ...newMap("checker").params, u_tile: 1, v_tile: 1 } };
    const grid = new Float32Array([-5, -5, 0, 5, 5, 0, -2.5, -2.5, 0, 2.5, -2.5, 0]);
    const pushed = displacePositions(grid, params("displace", { strength: 10 }), checker);
    const dark = (0x1e / 255) * 10, light = (0xe6 / 255) * 10;
    expect(round([pushed[8]!, pushed[11]!])).toEqual(round([dark, light]));
    const deep = new Float32Array([0, 0, 0, 0, 0, 100]);
    const faded = displacePositions(deep, params("displace", { strength: 10, decay: 1 }), undefined);
    expect(round([faded[2]!, faded[5]! - 100])).toEqual(round([10 * Math.exp(-0.5), 10 * Math.exp(-0.5)]));
  });

  it("push away from the axis or the middle with cylindrical, spherical and shrink-wrap gizmos", () => {
    const ring = new Float32Array([10, 0, 0, 0, 10, 0, -10, 0, 10, 0, -10, 10]);
    const cylinder = displacePositions(ring, params("displace", { strength: 2, mapping: "cylindrical" }), undefined);
    expect(round(cylinder)).toEqual([12, 0, 0, 0, 12, 0, -12, 0, 10, 0, -12, 10]);
    const ball = new Float32Array([0, 0, 10, 0, 0, -10, 10, 0, 0, -10, 0, 0]);
    for (const mapping of ["spherical", "shrink_wrap"]) {
      expect(round(displacePositions(ball, params("displace", { strength: 2, mapping }), undefined))).toEqual([0, 0, 12, 0, 0, -12, 12, 0, 0, -12, 0, 0]);
    }
  });
});

describe("FFD and Displace as modifiers", () => {
  it("keep a mesh as it is until they move something", () => {
    const mesh: PolyMesh = { positions: corners, faceStarts: new Uint32Array([0]), faceVertices: new Uint32Array(), smoothing: new Uint32Array() };
    expect([MODIFIERS.ffd3.apply(mesh, params("ffd3")).mesh, MODIFIERS.displace.apply(mesh, params("displace")).mesh]).toEqual([mesh, mesh]);
    expect([MODIFIERS.ffd2.label, MODIFIERS.ffd3.label, MODIFIERS.ffd4.label, MODIFIERS.ffd4.params]).toEqual(["FFD 2x2x2", "FFD 3x3x3", "FFD 4x4x4", []]);
  });
});
