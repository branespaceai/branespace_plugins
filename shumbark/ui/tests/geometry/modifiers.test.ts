// @vitest-environment node
import { describe, expect, it } from "vitest";
import { evaluateNode, UNKNOWN_MODIFIER_NOTE } from "../../src/document/evaluate";
import { type Modifier, type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { faceCount, meshBounds, signedVolume, uniqueEdges, vertexCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { bend, noise, skew, spherify, stretch, taper, twist } from "../../src/geometry/modifiers/deformers";
import { meshSmooth } from "../../src/geometry/modifiers/meshsmooth";
import { MODIFIERS, type ModifierKind } from "../../src/geometry/modifiers/registry";
import { defaults, type ParamValues } from "../../src/geometry/objects/params";
import { buildPrimitive } from "../../src/geometry/objects/primitives";

const params = (kind: ModifierKind, values: Record<string, number | boolean | string>): ParamValues => ({ ...defaults(MODIFIERS[kind].params), ...values });
/** Three points up the Z axis: the deformers' behaviour along their axis in plain numbers. */
const column: PolyMesh = { positions: new Float32Array([0, 0, 0, 0, 0, 50, 0, 0, 100]), faceStarts: new Uint32Array([0]), faceVertices: new Uint32Array(), smoothing: new Uint32Array() };
const point = (mesh: PolyMesh, index: number) => [...mesh.positions.slice(index * 3, index * 3 + 3)].map((value) => Math.round(value * 100) / 100);
const euler = (mesh: PolyMesh) => vertexCount(mesh) - uniqueEdges(mesh).length / 2 + faceCount(mesh);

describe("deformers", () => {
  it("bend the axis into an arc, continuing straight past a limit", () => {
    const radius = 100 / (Math.PI / 2);
    const bent = bend(column, params("bend", { angle: 90 }));
    expect([point(bent, 0), point(bent, 2)]).toEqual([[0, 0, 0], [Math.round(radius * 100) / 100, 0, Math.round(radius * 100) / 100]]);
    const toward = bend(column, params("bend", { angle: 90, direction: 90 }));
    expect(point(toward, 2).map(Math.round)).toEqual([0, Math.round(radius), Math.round(radius)]);
    const limited = bend(column, params("bend", { angle: 90, limit: true, upper: 50 }));
    const small = 50 / (Math.PI / 2);
    expect(point(limited, 2).map(Math.round)).toEqual([Math.round(small + 50), 0, Math.round(small)]);
    expect(bend(column, params("bend", { angle: 0 }))).toBe(column);
  });

  it("taper, twist, skew and stretch along the axis from the pivot", () => {
    const side: PolyMesh = { ...column, positions: new Float32Array([10, 0, 0, 10, 0, 50, 10, 0, 100]) };
    expect(point(taper(side, params("taper", { amount: 1 })), 2)).toEqual([20, 0, 100]);
    expect(point(twist(side, params("twist", { angle: 90 })), 2).map(Math.round)).toEqual([0, 10, 100]);
    expect(point(skew(side, params("skew", { amount: 25 })), 2)).toEqual([35, 0, 100]);
    const stretched = stretch(side, params("stretch", { stretch: 1 }));
    // Twice as tall, squeezed most in the middle and not at the ends.
    expect([point(stretched, 2)[2], point(stretched, 1)[0], point(stretched, 0)[0]]).toEqual([200, 7.07, 10]);
    expect(twist(side, params("twist", { angle: 90, axis: "x" }))).toBe(side);
  });

  it("spherify a box onto one radius and keep noise repeatable per seed", () => {
    const cube = buildPrimitive("box", { length: 50, width: 50, height: 50, length_segments: 2, width_segments: 2, height_segments: 2 });
    const round = spherify(cube, params("spherify", { percent: 100 }));
    const { min, max } = meshBounds(cube);
    const center = [0, 1, 2].map((axis) => (min[axis]! + max[axis]!) / 2);
    const distances = Array.from({ length: vertexCount(round) }, (_, index) => Math.hypot(...point(round, index).map((value, axis) => value - center[axis]!)));
    expect(Math.max(...distances) - Math.min(...distances)).toBeLessThan(0.05);
    const shaken = params("noise", { strength_z: 10, seed: 3 });
    expect(noise(cube, shaken).positions).toEqual(noise(cube, shaken).positions);
    expect(noise(cube, shaken).positions).not.toEqual(noise(cube, { ...shaken, seed: 4 }).positions);
    expect(noise(cube, params("noise", {}))).toBe(cube);
    expect(noise(cube, shaken).faceVertices).toBe(cube.faceVertices);
  });
});

describe("MeshSmooth", () => {
  it("turns a cube into a closed, rounded mesh of quads", () => {
    const cube = buildPrimitive("box", { length: 50, width: 50, height: 50, length_segments: 1, width_segments: 1, height_segments: 1 });
    const { mesh, applied } = meshSmooth(cube, 2, true);
    expect([applied, faceCount(mesh), vertexCount(mesh), euler(mesh)]).toEqual([2, 96, 98, 2]);
    expect(signedVolume(mesh)).toBeGreaterThan(0);
    expect(signedVolume(mesh)).toBeLessThan(signedVolume(cube));
    expect([...mesh.smoothing].every((group) => group === 1)).toBe(true);
  });

  it("keeps an open plane's border on its edges and stops at the face limit", () => {
    const plane = buildPrimitive("plane", { length: 40, width: 40, length_segments: 2, width_segments: 2 });
    const { mesh } = meshSmooth(plane, 1, true);
    expect([...mesh.positions].filter((_, index) => index % 3 === 2).every((z) => z === 0)).toBe(true);
    expect(meshBounds(mesh)).toEqual(meshBounds(plane));
    // 16 corners, then 64, then 256: the third round would pass 100 faces.
    expect(meshSmooth(plane, 4, true, 100).applied).toBe(2);
  });
});

describe("stack evaluation", () => {
  const node = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", modifiers: [
    { id: "m1", kind: "twist", params: { angle: 45 } }, { id: "m2", kind: "taper", params: { amount: 1 } },
  ] }) as PrimitiveNode;

  it("applies the stack from the bottom up and reuses the unchanged part", () => {
    const [twisted, tapered] = node.modifiers as [Modifier, Modifier];
    const full = evaluateNode(node).mesh;
    const base = buildPrimitive("box", node.params);
    expect([full.faceVertices, full.positions.length]).toEqual([base.faceVertices, base.positions.length]);
    expect(full.positions).not.toEqual(base.positions);
    const off = evaluateNode({ ...node, modifiers: [twisted, { ...tapered, enabled: false }] }).mesh;
    const bottom = evaluateNode({ ...node, modifiers: [twisted] }).mesh;
    expect(off).toBe(bottom);
    expect(off).not.toBe(full);
  });

  it("notes modifiers it cannot apply", () => {
    const foreign = nodeFromJson({ id: "n2", kind: "box", name: "Box002", color: "#1a9a70", modifiers: [{ id: "m1", kind: "lattice", control: 3 }] }) as PrimitiveNode;
    const result = evaluateNode(foreign);
    expect([result.notes.get("m1"), meshBounds(result.mesh)]).toEqual([UNKNOWN_MODIFIER_NOTE, meshBounds(buildPrimitive("box", foreign.params))]);
  });
});
