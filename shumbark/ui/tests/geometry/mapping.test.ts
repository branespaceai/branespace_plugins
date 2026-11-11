// @vitest-environment node
import { describe, expect, it } from "vitest";
import { collapseNodes } from "../../src/document/editmesh";
import { evaluateNode } from "../../src/document/evaluate";
import { type GeometryNode, type MeshNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { addModifier, setModifierParam } from "../../src/document/stack";
import { BOX_MAPPING, cornerUVs, mapMesh } from "../../src/geometry/mesh/mapping";
import { Matrix4 } from "three";
import { faceCount, faceNormal, transformMesh, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { defaults } from "../../src/geometry/objects/params";
import { PRIMITIVES, primitiveMesh } from "../../src/geometry/objects/primitives";

const primitive = (kind: keyof typeof PRIMITIVES, params: Record<string, unknown> = {}) => primitiveMesh(kind, { ...defaults(PRIMITIVES[kind].params), ...params } as never);
const uv = (uvs: Float32Array, corner: number) => [uvs[corner * 2]!, uvs[corner * 2 + 1]!];
const faceUs = (mesh: PolyMesh, uvs: Float32Array, face: number) => Array.from({ length: mesh.faceStarts[face + 1]! - mesh.faceStarts[face]! }, (_, at) => uvs[(mesh.faceStarts[face]! + at) * 2]!);

describe("mapping coordinates", () => {
  it("stay with their corners when a mirror turns the faces round", () => {
    const plane = mapMesh(primitive("plane", { length: 20, width: 40, length_segments: 1, width_segments: 1 }), BOX_MAPPING);
    const mirrored = transformMesh(plane, new Matrix4().makeScale(-1, 1, 1));
    // Each vertex keeps the coordinates it had, at whichever corner of its face it now stands.
    const byVertex = (mesh: PolyMesh) => Array.from(mesh.faceVertices, (vertex, corner) => `${vertex}:${uv(mesh.uvs!, corner).join(",")}`).sort();
    expect([Array.from(mirrored.faceVertices), byVertex(mirrored)]).toEqual([Array.from(plane.faceVertices).reverse(), byVertex(plane)]);
  });

  it("project a plane flat and tile it", () => {
    const plane = primitive("plane", { length: 20, width: 40, length_segments: 1, width_segments: 1 });
    const uvs = cornerUVs(plane, { type: "planar", axis: 2, uTile: 2, vTile: 3 });
    const corners = Array.from({ length: plane.faceVertices.length }, (_, corner) => uv(uvs, corner));
    expect(corners.map(([u]) => u).sort()).toEqual([0, 0, 2, 2]);
    expect(corners.map(([, v]) => v).sort()).toEqual([0, 0, 3, 3]);
  });

  it("box-map each face along its main direction, the right way round from outside", () => {
    const box = primitive("box", { length: 10, width: 10, height: 10 });
    const uvs = cornerUVs(box, BOX_MAPPING);
    for (let face = 0; face < faceCount(box); face += 1) {
      for (const value of faceUs(box, uvs, face)) expect(value).toBeGreaterThanOrEqual(-1e-6);
      const normal = faceNormal(box, face);
      if (normal[0] > 0) {
        // The +X face seen from outside: u grows with +Y.
        const start = box.faceStarts[face]!;
        const corners = Array.from({ length: 4 }, (_, at) => ({ y: box.positions[box.faceVertices[start + at]! * 3 + 1]!, u: uvs[(start + at) * 2]! }));
        const low = corners.find((corner) => corner.y < 0)!, high = corners.find((corner) => corner.y > 0)!;
        expect(high.u).toBeGreaterThan(low.u);
      }
    }
  });

  it("wrap round a sphere without a face across the seam, and give pole corners their face's middle", () => {
    const sphere = primitive("sphere", { radius: 10, segments: 16 });
    const uvs = cornerUVs(sphere, { type: "spherical", axis: 2, uTile: 1, vTile: 1 });
    for (let face = 0; face < faceCount(sphere); face += 1) {
      const us = faceUs(sphere, uvs, face);
      expect(Math.max(...us) - Math.min(...us)).toBeLessThan(0.5);
      for (const value of us) expect(Number.isFinite(value)).toBe(true);
    }
    const vs = Array.from({ length: sphere.faceVertices.length }, (_, corner) => uvs[corner * 2 + 1]!);
    expect([Math.min(...vs), Math.max(...vs)]).toEqual([expect.closeTo(0, 6), expect.closeTo(1, 6)]);
  });

  it("map a cylinder's sides round its axis and its caps flat", () => {
    const cylinder = primitive("cylinder", { radius: 10, height: 20, sides: 12, height_segments: 1, cap_segments: 1 });
    const uvs = cornerUVs(cylinder, { type: "cylindrical", axis: 2, uTile: 1, vTile: 1, caps: true });
    const cap = Array.from({ length: faceCount(cylinder) }, (_, face) => face).find((face) => Math.abs(faceNormal(cylinder, face)[2]) > 0.9)!;
    // A flat cap spans the cylinder's width in u, not a sliver of the turn.
    const us = faceUs(cylinder, uvs, cap);
    expect(Math.max(...us) - Math.min(...us)).toBeGreaterThan(0.2);
    expect(mapMesh(cylinder, BOX_MAPPING).positions).toBe(cylinder.positions);
  });
});

describe("mapping through the stack", () => {
  const sphere = () => nodeFromJson({ id: "n1", kind: "sphere", name: "Sphere001", color: "#1a9a70", params: { radius: 10, segments: 16 } }) as GeometryNode;
  const withModifier = (node: GeometryNode, kind: "bend" | "meshsmooth" | "uvwmap") => {
    const scene = addModifier({ ...newScene(), nodes: [node] }, node.id, kind, node.modifiers.length).scene;
    return scene.nodes[0] as GeometryNode;
  };

  it("start from the natural mapping, keep it through deformers, and let UVW Map replace it", () => {
    const base = evaluateNode(sphere()).mesh;
    expect(base.uvs?.length).toBe(base.faceVertices.length * 2);
    const bent = withModifier(sphere(), "bend");
    const bentMesh = evaluateNode(bent).mesh;
    expect(bentMesh.uvs).toBe(evaluateNode({ ...bent, modifiers: [] }).mesh.uvs);
    const mapped = withModifier(sphere(), "uvwmap");
    const planar = evaluateNode(mapped).mesh.uvs!;
    expect(planar).not.toEqual(base.uvs);
    const tiled = setModifierParam({ ...newScene(), nodes: [mapped] }, "n1", mapped.modifiers[0]!.id, "u_tile", 4).nodes[0] as GeometryNode;
    expect(Math.max(...Array.from(evaluateNode(tiled).mesh.uvs!).filter((_, at) => at % 2 === 0))).toBeCloseTo(4 * Math.max(...Array.from(planar).filter((_, at) => at % 2 === 0)), 5);
  });

  it("fall back to box mapping after MeshSmooth, and never store mapping in editable meshes", () => {
    const smooth = evaluateNode(withModifier(sphere(), "meshsmooth")).mesh;
    expect(smooth.uvs?.length).toBe(smooth.faceVertices.length * 2);
    const collapsed = collapseNodes({ ...newScene(), nodes: [sphere()] }, ["n1"]).nodes[0] as MeshNode;
    expect(collapsed.mesh.uvs).toBeUndefined();
    expect(evaluateNode(collapsed).mesh.uvs?.length).toBe(collapsed.mesh.faceVertices.length * 2);
  });

  it("keep what a UVW Map or Unwrap UVW gave on an Unwrap UVW when the stack collapses", () => {
    const mapped = withModifier(sphere(), "uvwmap");
    const before = Array.from(evaluateNode(mapped).mesh.uvs!);
    const collapsed = collapseNodes({ ...newScene(), nodes: [mapped] }, ["n1"]).nodes[0] as MeshNode;
    expect(collapsed.mesh.uvs).toBeUndefined();
    expect(collapsed.modifiers.map((entry) => entry.kind)).toEqual(["unwrap"]);
    expect(Array.from(evaluateNode(collapsed).mesh.uvs!)).toEqual(before);
    // Collapsed again, it keeps them still.
    const again = collapseNodes({ ...newScene(), nodes: [collapsed] }, ["n1"]).nodes[0] as MeshNode;
    expect(Array.from(evaluateNode(again).mesh.uvs!)).toEqual(before);
  });
});
