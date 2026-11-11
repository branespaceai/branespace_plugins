// @vitest-environment node
import { Matrix4 } from "three";
import { describe, expect, it } from "vitest";
import { booleanMesh, booleanPolygons, BooleanTooComplex, meshPolygons, polygonsMesh } from "../../src/geometry/mesh/csg";
import { faceCount, signedVolume, type PolyMesh } from "../../src/geometry/mesh/polymesh";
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

  it("finish with faces that bend out of their plane, which go in as triangles", () => {
    // One corner of the second cube raised a thousandth: its three faces there are no longer flat.
    const positions = Float32Array.from(cube.positions);
    const top = positions.reduce((best, _, index) => (index % 3 === 2 && positions[index]! > positions[best]! ? index : best), 2);
    positions[top] = positions[top]! + 1e-3;
    const bent = meshPolygons({ ...cube, positions }, new Matrix4().makeTranslation(25, 0, 0).elements);
    expect(bent.length).toBeGreaterThan(6);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, bent, "union")))).toBeCloseTo(187500, -1);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, bent, "subtraction_ab")))).toBeCloseTo(62500, -1);
  });

  it("turn a mirrored operand's faces round, so it cuts as it stands", () => {
    const mirrored = meshPolygons(cube, new Matrix4().makeTranslation(25, 0, 0).multiply(new Matrix4().makeScale(-1, 1, 1)).elements);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, mirrored, "subtraction_ab")))).toBeCloseTo(62500, 3);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, mirrored, "intersection")))).toBeCloseTo(62500, 3);
    expect(signedVolume(polygonsMesh(booleanPolygons(a, mirrored, "union")))).toBeCloseTo(187500, 3);
  });

  it("leave every edge shared by two faces, where faces beyond the other solid's box meet ones it cut", () => {
    /** Edges run one way only: a face's edge with no neighbour running it back (a T-junction, or a hole). */
    const unmatched = (mesh: PolyMesh) => {
      const edges: string[] = [];
      for (let face = 0; face < faceCount(mesh); face += 1) {
        const from = mesh.faceStarts[face]!, to = mesh.faceStarts[face + 1]!;
        for (let corner = from; corner < to; corner += 1) edges.push(`${mesh.faceVertices[corner]},${mesh.faceVertices[corner + 1 < to ? corner + 1 : from]}`);
      }
      const all = new Set(edges);
      return edges.filter((edge) => !all.has(edge.split(",").reverse().join(","))).length;
    };
    const mesh = (kind: "box" | "sphere" | "cylinder") => primitiveMesh(kind, defaults(PRIMITIVES[kind].params));
    const at = (matrix: Matrix4, kind: "box" | "sphere" | "cylinder") => ({ mesh: mesh(kind), matrix: matrix.elements });
    const cases = [
      booleanMesh([at(new Matrix4(), "sphere"), at(new Matrix4().makeTranslation(20, 0, 0), "sphere")], "union"),
      booleanMesh([at(new Matrix4(), "cylinder"), at(new Matrix4().makeTranslation(0, 25, 25).multiply(new Matrix4().makeRotationX(Math.PI / 2)), "cylinder")], "union"),
      booleanMesh([at(new Matrix4(), "box"), at(new Matrix4().makeTranslation(25, 25, 50), "sphere")], "subtraction_ab"),
    ];
    expect(cases.map((made) => unmatched(made.mesh!))).toEqual([0, 0, 0]);
  });

  it("treat an empty operand as nothing, and stop a boolean that takes too much work", () => {
    const volume = (operation: Parameters<typeof booleanPolygons>[2], first = a, second = b) => signedVolume(polygonsMesh(booleanPolygons(first, second, operation)));
    expect([volume("union", a, []), volume("intersection", a, []), volume("subtraction_ab", a, []), volume("subtraction_ba", a, [])].map(Math.round)).toEqual([125000, 0, 125000, 0]);
    expect([volume("union", [], b), volume("intersection", [], b), volume("subtraction_ab", [], b), volume("subtraction_ba", [], b)].map(Math.round)).toEqual([125000, 0, 0, 125000]);
    expect(() => booleanPolygons(a, b, "union", 1e-5, { left: 10 })).toThrow(BooleanTooComplex);
    const placed = { mesh: cube, matrix: new Matrix4().elements };
    expect(faceCount(booleanMesh([placed, { mesh: cube, matrix: new Matrix4().makeTranslation(25, 0, 0).elements }], "union").mesh!)).toBe(10);
  });
});
