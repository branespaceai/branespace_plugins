// @vitest-environment node
import { Matrix4 } from "three";
import { describe, expect, it } from "vitest";
import { booleanPolygons, meshPolygons, polygonsMesh } from "../../src/geometry/mesh/csg";
import { faceCount, signedVolume } from "../../src/geometry/mesh/polymesh";
import { defaults } from "../../src/geometry/objects/params";
import { primitiveMesh, PRIMITIVES } from "../../src/geometry/objects/primitives";

const cube = primitiveMesh("box", defaults(PRIMITIVES.box.params));
const a = meshPolygons(cube, new Matrix4().elements);
const b = meshPolygons(cube, new Matrix4().makeTranslation(25, 0, 0).elements);

describe("mesh booleans", () => {
  it("unite, subtract and intersect two overlapping boxes into closed solids of the right volume", () => {
    // Two 50-unit cubes overlapping by half: 125000 each, 62500 in common.
    expect(signedVolume(polygonsMesh(booleanPolygons(a, b, "union")))).toBeCloseTo(187500, 3);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, b, "subtraction_ab")))).toBeCloseTo(62500, 3);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, b, "subtraction_ba")))).toBeCloseTo(62500, 3);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, b, "intersection")))).toBeCloseTo(62500, 3);
    // The pieces of each face join again: the union's sides are one face from each cube, the rest whole faces.
    expect([faceCount(polygonsMesh(booleanPolygons(a, b, "union"))), faceCount(polygonsMesh(booleanPolygons(a, b, "subtraction_ab")))]).toEqual([10, 6]);
    // Apart, a union keeps both and an intersection is empty.
    const far = meshPolygons(cube, new Matrix4().makeTranslation(200, 0, 0).elements);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, far, "union")))).toBeCloseTo(250000, 3);
    expect(faceCount(polygonsMesh(booleanPolygons(a, far, "intersection")))).toBe(0);
  });

  it("cut a sphere's hole through a box, keeping smoothing on the sphere's faces only", () => {
    const sphere = primitiveMesh("sphere", { ...defaults(PRIMITIVES.sphere.params), radius: 20 });
    const hole = polygonsMesh(booleanPolygons(a, meshPolygons(sphere, new Matrix4().makeTranslation(0, 0, 50).elements), "subtraction_ab"));
    const volume = 125000 - (2 / 3) * Math.PI * 20 ** 3;
    // The sphere is faceted, so the hole is a little smaller than a true half sphere.
    expect(Math.abs(signedVolume(hole) - volume) / volume).toBeLessThan(0.01);
    expect(new Set(hole.smoothing).size).toBeGreaterThan(1);
  });
});
