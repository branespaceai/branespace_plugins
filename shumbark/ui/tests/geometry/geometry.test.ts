// @vitest-environment node
import { describe, expect, it } from "vitest";
import {
  cornerNormals, faceCount, MeshBuilder, meshBounds, signedVolume, triangulateCorners, uniqueEdges, vertexCount, type PolyMesh,
} from "../../src/geometry/mesh/polymesh";
import { defaults } from "../../src/geometry/objects/params";
import { buildPrimitive, PRIMITIVE_KINDS, PRIMITIVES, type PrimitiveKind } from "../../src/geometry/objects/primitives";

const make = (kind: PrimitiveKind, overrides: Record<string, number | boolean> = {}) =>
  buildPrimitive(kind, { ...defaults(PRIMITIVES[kind].params), ...overrides });
const euler = (mesh: PolyMesh) => vertexCount(mesh) - uniqueEdges(mesh).length / 2 + faceCount(mesh);
const closed: Partial<Record<PrimitiveKind, number>> = { box: 2, cone: 2, sphere: 2, geosphere: 2, cylinder: 2, pyramid: 2, tube: 0, torus: 0 };

describe("polygon mesh", () => {
  it("drops collapsed corners and degenerate faces", () => {
    const builder = new MeshBuilder();
    const [a, b, c] = [builder.vertex(0, 0, 0), builder.vertex(1, 0, 0), builder.vertex(0, 1, 0)];
    builder.face([a, b, c, c], 1);
    builder.face([a, a, b], 1);
    const mesh = builder.build();
    expect(faceCount(mesh)).toBe(1);
    expect([...mesh.faceVertices]).toEqual([a, b, c]);
    expect(triangulateCorners(mesh).length).toBe(3);
  });
});

describe("standard primitives", () => {
  it("are closed solids wound outwards where 3ds Max's are", () => {
    for (const [kind, characteristic] of Object.entries(closed) as [PrimitiveKind, number][]) {
      const mesh = make(kind);
      expect(euler(mesh), kind).toBe(characteristic);
      expect(signedVolume(mesh), kind).toBeGreaterThan(0);
      expect(triangulateCorners(mesh).length / 3, kind)
        .toBe([...Array(faceCount(mesh)).keys()].reduce((sum, face) => sum + mesh.faceStarts[face + 1]! - mesh.faceStarts[face]! - 2, 0));
    }
  });

  it("use Max's pivots and extents", () => {
    expect(meshBounds(make("box"))).toEqual({ min: [-25, -25, 0], max: [25, 25, 50] });
    expect(signedVolume(make("box", { width: 10, length: 20, height: 30 }))).toBeCloseTo(6000, 6);
    expect(meshBounds(make("sphere"))).toEqual({ min: [expect.closeTo(-25, 6), expect.closeTo(-25, 6), -25], max: [expect.closeTo(25, 6), expect.closeTo(25, 6), 25] });
    const cylinder = meshBounds(make("cylinder"));
    expect([cylinder.min[2], cylinder.max[2], cylinder.max[0]]).toEqual([0, 50, 25]);
    const torus = meshBounds(make("torus"));
    expect([torus.max[0], torus.min[2], torus.max[2]]).toEqual([35, -10, 10]);
    expect(meshBounds(make("pyramid")).max[2]).toBe(50);
    expect(meshBounds(make("plane"))).toEqual({ min: [-25, -25, 0], max: [25, 25, 0] });
    expect(meshBounds(make("teapot")).min[2]).toBeCloseTo(0, 9);
  });

  it("mirror a negative height without turning inside out", () => {
    for (const kind of ["box", "cylinder", "cone", "tube", "pyramid"] as const) {
      const mesh = make(kind, { height: -40 });
      expect(meshBounds(mesh).min[2], kind).toBe(-40);
      expect(meshBounds(mesh).max[2], kind).toBe(0);
      expect(signedVolume(mesh), kind).toBeGreaterThan(0);
    }
  });

  it("have the expected topology counts", () => {
    const sphere = make("sphere");
    expect([vertexCount(sphere), faceCount(sphere)]).toEqual([2 + 32 * 15, 32 * 16]);
    const geo = make("geosphere", { segments: 4 });
    expect([vertexCount(geo), faceCount(geo)]).toEqual([10 * 16 + 2, 20 * 16]);
    const box = make("box", { width_segments: 3, length_segments: 2, height_segments: 4 });
    expect(faceCount(box)).toBe(2 * (3 * 2 + 3 * 4 + 2 * 4));
    expect(euler(make("cylinder", { cap_segments: 3 }))).toBe(2);
    expect(euler(make("tube", { cap_segments: 2 }))).toBe(0);
    expect(euler(make("cone", { radius1: 0, radius2: 20 }))).toBe(2);
  });

  it("shade flat faces flat and smooth groups smooth", () => {
    const box = make("box");
    const normals = cornerNormals(box);
    for (let face = 0; face < faceCount(box); face += 1) {
      const corner = box.faceStarts[face]!;
      expect(Math.abs(normals[corner * 3]!) + Math.abs(normals[corner * 3 + 1]!) + Math.abs(normals[corner * 3 + 2]!)).toBeCloseTo(1, 6);
    }
    const sphere = make("sphere");
    const sphereNormals = cornerNormals(sphere);
    for (let corner = 0; corner < sphere.faceVertices.length; corner += 1) {
      const vertex = sphere.faceVertices[corner]! * 3;
      const radial = [sphere.positions[vertex]! / 25, sphere.positions[vertex + 1]! / 25, sphere.positions[vertex + 2]! / 25];
      expect(radial[0]! * sphereNormals[corner * 3]! + radial[1]! * sphereNormals[corner * 3 + 1]! + radial[2]! * sphereNormals[corner * 3 + 2]!).toBeGreaterThan(0.98);
    }
  });

  it("weld the teapot's patches into quads", () => {
    const teapot = make("teapot");
    const sizes = new Set([...Array(faceCount(teapot)).keys()].map((face) => teapot.faceStarts[face + 1]! - teapot.faceStarts[face]!));
    expect([...sizes].sort()).toEqual([3, 4]);
    expect(vertexCount(teapot)).toBeLessThan(32 * 25);
    expect([...teapot.positions].every(Number.isFinite)).toBe(true);
  });

  it("cover every kind with finite geometry at their limits", () => {
    for (const kind of PRIMITIVE_KINDS) {
      for (const pick of ["min", "max"] as const) {
        const params = Object.fromEntries(PRIMITIVES[kind].params.map((spec) =>
          [spec.key, spec.type === "integer" ? (pick === "min" ? spec.min! : Math.min(spec.max!, 24)) : spec.default]));
        const mesh = buildPrimitive(kind, params);
        expect([...mesh.positions].every(Number.isFinite), `${kind} ${pick}`).toBe(true);
        expect(faceCount(mesh), `${kind} ${pick}`).toBeGreaterThan(0);
      }
    }
  });
});
