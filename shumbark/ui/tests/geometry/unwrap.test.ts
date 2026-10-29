// @vitest-environment node
import { describe, expect, it } from "vitest";
import { evaluateNode, stackInput } from "../../src/document/evaluate";
import { nodeFromJson, nodeToJson, type GeometryNode } from "../../src/document/nodes";
import { newScene, type Scene } from "../../src/document/scene";
import { setUnwrapUvs } from "../../src/document/stack";
import { faceCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import {
  aboutBox, charts, faceAt, facesBox, facesIn, flattenMapping, planarMap, transformFaces, UNWRAP_CHANGED_NOTE, uvsFromText, uvsToText,
} from "../../src/geometry/mesh/unwrap";
import { defaults } from "../../src/geometry/objects/params";
import { MODIFIERS } from "../../src/geometry/modifiers/registry";

const box = (modifiers: unknown[] = [{ id: "m1", kind: "unwrap", params: {} }]) =>
  nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { width: 40, length: 20, height: 10 }, modifiers }) as GeometryNode;
/** A face's area in mapping coordinates. */
const area = (mesh: PolyMesh, uvs: Float32Array, face: number) => {
  let total = 0;
  for (let corner = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!; corner < end; corner += 1) {
    const next = corner + 1 < end ? corner + 1 : mesh.faceStarts[face]!;
    total += uvs[corner * 2]! * uvs[next * 2 + 1]! - uvs[next * 2]! * uvs[corner * 2 + 1]!;
  }
  return Math.abs(total) / 2;
};

describe("Unwrap UVW", () => {
  it("flatten a box into six charts packed in the 0-1 square without overlap, keeping their sizes in proportion", () => {
    const mesh = stackInput(box(), "m1");
    expect(charts(mesh, 66).length).toBe(6);
    const uvs = flattenMapping(mesh);
    expect(Array.from(uvs).every((value) => value >= -1e-6 && value <= 1 + 1e-6)).toBe(true);
    // Ends of 20 x 10, sides of 40 x 10 and top and bottom of 40 x 20: one, two and four times an end's area.
    const areas = Array.from({ length: faceCount(mesh) }, (_, face) => area(mesh, uvs, face));
    const end = Math.min(...areas);
    expect([...areas].sort((a, b) => a - b).map((value) => Math.round(value / end))).toEqual([1, 1, 2, 2, 4, 4]);
    // No two charts' boxes overlap.
    const boxes = Array.from({ length: faceCount(mesh) }, (_, face) => facesBox(mesh, uvs, new Set([face])));
    for (let a = 0; a < boxes.length; a += 1) {
      for (let b = a + 1; b < boxes.length; b += 1) {
        const p = boxes[a]!, q = boxes[b]!;
        expect(p.maxU <= q.minU + 1e-6 || q.maxU <= p.minU + 1e-6 || p.maxV <= q.minV + 1e-6 || q.maxV <= p.minV + 1e-6).toBe(true);
      }
    }
  });

  it("turn, mirror, scale, pick and planar map faces about their own box", () => {
    const mesh = stackInput(box(), "m1");
    const uvs = flattenMapping(mesh);
    const one = new Set([0]), where = facesBox(mesh, uvs, one);
    const turned = transformFaces(mesh, uvs, one, aboutBox(where, "rotate", 90));
    const after = facesBox(mesh, turned, one);
    expect([after.maxU - after.minU, after.maxV - after.minV].map((value) => Math.round(value * 1e5))).toEqual([where.maxV - where.minV, where.maxU - where.minU].map((value) => Math.round(value * 1e5)));
    expect(facesBox(mesh, transformFaces(mesh, uvs, one, aboutBox(where, "mirror_u")), one)).toEqual(where);
    const middle = [(where.minU + where.maxU) / 2, (where.minV + where.maxV) / 2] as const;
    expect(faceAt(mesh, uvs, ...middle)).toBe(0);
    expect(facesIn(mesh, uvs, where)).toEqual([0]);
    // Planar Map puts the chosen faces back into the box their coordinates had.
    const planar = planarMap(mesh, uvs, new Set([0, 1]));
    const before = facesBox(mesh, uvs, new Set([0, 1])), placed = facesBox(mesh, planar, new Set([0, 1]));
    expect(placed.minU).toBeGreaterThanOrEqual(before.minU - 1e-6);
    expect(placed.maxV).toBeLessThanOrEqual(before.maxV + 1e-6);
  });

  it("carry its coordinates up the stack and through files, and say when the faces below changed", () => {
    let scene: Scene = { ...newScene(), nodes: [box()] };
    const own = stackInput(scene.nodes[0] as GeometryNode, "m1");
    // Untouched, it passes on the box's own mapping.
    expect(evaluateNode(scene.nodes[0] as GeometryNode).mesh.uvs).toEqual(own.uvs);
    const flat = flattenMapping(own);
    scene = setUnwrapUvs(scene, "n1", "m1", flat);
    expect(evaluateNode(scene.nodes[0] as GeometryNode).mesh.uvs).toEqual(flat);
    const json = nodeToJson(scene.nodes[0]!);
    expect(uvsFromText(uvsToText(flat))).toEqual(flat);
    expect(evaluateNode(nodeFromJson(json) as GeometryNode).mesh.uvs).toEqual(flat);
    expect(() => nodeFromJson({ ...json, modifiers: [{ id: "m1", kind: "unwrap", params: {}, uvs: "not base64!" }] })).toThrow(/mapping coordinates of a modifier on Box001/);
    // A MeshSmooth below changes the faces: the coordinates no longer fit, and the panel says so.
    const smoothed = { ...(scene.nodes[0] as GeometryNode), modifiers: [{ type: "modifier" as const, id: "m2", kind: "meshsmooth" as const, enabled: true,
      params: defaults(MODIFIERS.meshsmooth.params), extraParams: {}, extra: {} }, ...(scene.nodes[0] as GeometryNode).modifiers] } as GeometryNode;
    expect(evaluateNode(smoothed).notes.get("m1")).toBe(UNWRAP_CHANGED_NOTE);
    expect(setUnwrapUvs(scene, "n1", "m1", undefined).nodes[0]).toEqual(box());
  });
});
