// @vitest-environment node
import { describe, expect, it } from "vitest";
import { evaluateNode, stackInput } from "../../src/document/evaluate";
import { type GeometryNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { setUnwrapUvs } from "../../src/document/stack";
import { faceCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import {
  aboutBox, charts, faceAt, facesBox, facesIn, flattenMapping, planarMap, transformCorners, transformFaces, UNWRAP_CHANGED_NOTE, uvsFromText, uvsToText,
} from "../../src/geometry/uv/unwrap";
import { defaults } from "../../src/geometry/objects/params";
import { MODIFIERS } from "../../src/geometry/modifiers/registry";
import { relaxVertices } from "../../src/geometry/uv/relax";
import { breakEdges, stitchEdges, weldVertices } from "../../src/geometry/uv/sewing";
import { unfoldIslands } from "../../src/geometry/uv/unfold";
import {
  cornersOf, edgeAt, edgesIn, isOpen, islandFaces, uvTopology, vertexAt, vertexPoint, verticesIn, verticesOf,
} from "../../src/geometry/uv/topology";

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
    scene = setUnwrapUvs(scene, "n1", "m1", flat, own);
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

describe("Unwrap UVW's input", () => {
  const sphere = (modifiers: unknown[]) => nodeFromJson({ id: "n3", kind: "sphere", name: "Sphere001", color: "#1a9a70", params: { radius: 20 }, modifiers }) as GeometryNode;
  const smooth = { id: "m2", kind: "meshsmooth", params: {} };

  it("pass on the mapping it receives, a sphere's own included, until edited", () => {
    const plain = evaluateNode(sphere([])).mesh.uvs;
    expect(evaluateNode(sphere([{ id: "m1", kind: "unwrap", params: {} }])).mesh.uvs).toEqual(plain);
    expect(stackInput(sphere([{ id: "m1", kind: "unwrap", params: {} }]), "m1").uvs).toEqual(plain);
  });

  it("leave the stack's chain in place when the editor asks what reaches it", () => {
    const node = sphere([{ id: "m1", kind: "unwrap", params: {} }, smooth]);
    const shown = evaluateNode(node).mesh;
    stackInput(node, "m1");
    expect(evaluateNode(node).mesh).toBe(shown);
  });

  it("say when the faces below change, even to as many corners in another order", () => {
    const node = box();
    const own = stackInput(node, "m1");
    let scene: Scene = setUnwrapUvs({ ...newScene(), nodes: [node] }, "n1", "m1", flattenMapping(own), own);
    expect(evaluateNode(scene.nodes[0] as GeometryNode).notes.get("m1")).toBeUndefined();
    // Two width segments and one length segment, then the other way round: as many corners, other faces.
    const two = (width: number, length: number) => ({ ...(scene.nodes[0] as GeometryNode), params: { ...(scene.nodes[0] as GeometryNode & { params: object }).params, width_segments: width, length_segments: length } }) as GeometryNode;
    scene = { ...scene, nodes: [two(2, 1)] };
    const made = stackInput(scene.nodes[0] as GeometryNode, "m1");
    scene = setUnwrapUvs(scene, "n1", "m1", flattenMapping(made), made);
    expect(evaluateNode(scene.nodes[0] as GeometryNode).notes.get("m1")).toBeUndefined();
    expect(evaluateNode(two(1, 2)).notes.get("m1")).toBe(UNWRAP_CHANGED_NOTE);
    expect(nodeFromJson(nodeToJson(scene.nodes[0]!))).toEqual(scene.nodes[0]);
    // 0.0.21 keeps the fingerprint and its checksum as fields it does not know, writing them back as they were
    // after mapping changed faces afresh: the checksum then shows the fingerprint is not the new coordinates'.
    const remapped = flattenMapping(stackInput(two(1, 2), "m1"));
    const json = nodeToJson(scene.nodes[0]!) as { params: object; modifiers: Record<string, unknown>[] };
    const older = { ...json, params: { ...json.params, width_segments: 1, length_segments: 2 }, modifiers: json.modifiers.map((entry) => ({ ...entry, uvs: uvsToText(remapped) })) };
    expect([json.modifiers[0]!.uvs_checksum !== undefined, evaluateNode(nodeFromJson(older) as GeometryNode).notes.get("m1")]).toEqual([true, undefined]);
  });
});

describe("Unwrap UVW sub-objects", () => {
  const plane = () => stackInput(nodeFromJson({ id: "n2", kind: "plane", name: "Plane001", color: "#1a9a70",
    params: { length: 40, width: 40, length_segments: 4, width_segments: 4 }, modifiers: [{ id: "m1", kind: "unwrap", params: {} }] }) as GeometryNode, "m1");
  /** Each face's edge lengths in mapping coordinates. */
  const sides = (mesh: PolyMesh, uvs: Float32Array, face: number) => {
    const out: number[] = [];
    for (let corner = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!; corner < end; corner += 1) {
      const next = corner + 1 < end ? corner + 1 : mesh.faceStarts[face]!;
      out.push(Math.hypot(uvs[next * 2]! - uvs[corner * 2]!, uvs[next * 2 + 1]! - uvs[corner * 2 + 1]!));
    }
    return out;
  };

  it("find vertices, edges and islands from the coordinates: a flattened box is six islands of open edges", () => {
    const mesh = stackInput(box(), "m1");
    const topology = uvTopology(mesh, flattenMapping(mesh));
    expect([topology.islands, topology.corners.length, topology.edges.length]).toEqual([6, 24, 24]);
    expect(topology.edges.every(isOpen)).toBe(true);
    // A plane's own mapping is one island: 25 vertices, 40 edges, of which the 16 round the border are open.
    const flat = plane();
    const grid = uvTopology(flat, flat.uvs!);
    expect([grid.islands, grid.corners.length, grid.edges.length, grid.edges.filter(isOpen).length]).toEqual([1, 25, 40, 16]);
    expect(islandFaces(grid, [0]).size).toBe(16);
  });

  it("weld the selected vertices of a model vertex, and stitch an island to its sister without changing its shape", () => {
    const mesh = stackInput(box(), "m1");
    const uvs = flattenMapping(mesh);
    const topology = uvTopology(mesh, uvs);
    const corner0 = [...topology.corners.keys()].filter((vertex) => topology.modelVertex[vertex] === 0);
    expect(corner0.length).toBe(3);
    expect(uvTopology(mesh, weldVertices(mesh, uvs, corner0)!).corners.length).toBe(22);
    expect(weldVertices(mesh, uvs, [corner0[0]!])).toBeUndefined();
    const side = mesh.faceStarts[0]!;
    const stitched = stitchEdges(mesh, uvs, [side])!;
    const after = uvTopology(mesh, stitched);
    expect(after.islands).toBe(5);
    expect(isOpen(after.edges[after.edgeOf[side]!]!)).toBe(false);
    // Every face keeps its shape: its edges all scale by one factor (1 for those that stayed).
    for (let face = 0; face < faceCount(mesh); face += 1) {
      const before = sides(mesh, uvs, face), now = sides(mesh, stitched, face);
      const ratios = now.map((length, index) => length / before[index]!);
      expect(Math.max(...ratios) - Math.min(...ratios)).toBeLessThan(1e-4);
    }
    // A plane's border has no sister across a seam to stitch to.
    const flat = plane();
    expect(stitchEdges(flat, flat.uvs!, [flat.faceStarts[0]!])).toBeUndefined();
    // Stitching every edge of a sphere flattened into hundreds of charts closes them all into one island.
    const sphere = stackInput(nodeFromJson({ id: "n2", kind: "sphere", name: "Sphere001", color: "#1a9a70", modifiers: [{ id: "m1", kind: "unwrap", params: {} }] }) as GeometryNode, "m1");
    const charted = flattenMapping(sphere, 10);
    expect(uvTopology(sphere, charted).islands).toBeGreaterThan(100);
    const joined = uvTopology(sphere, stitchEdges(sphere, charted, Array.from({ length: sphere.faceVertices.length }, (_, side) => side))!);
    expect([joined.islands, joined.edges.filter(isOpen).length]).toEqual([1, 0]);
  });

  it("relax a dragged vertex back towards even edges, its border kept still", () => {
    const flat = plane();
    const topology = uvTopology(flat, flat.uvs!);
    const border = new Set(topology.edges.filter(isOpen).flatMap((edge) => [edge.a, edge.b]));
    const inner = [...topology.corners.keys()].find((vertex) => !border.has(vertex))!;
    const [u, v] = vertexPoint(topology, flat.uvs!, inner);
    const pulled = transformCorners(flat.uvs!, cornersOf(topology, [inner]), [1, 0, 0, 1, 0.12, 0]);
    const relaxed = relaxVertices(flat, pulled, { iterations: 200, amount: 0.5, keepBoundary: true });
    const at = (uvs: Float32Array, vertex: number) => { const corner = topology.corners[vertex]![0]!; return [uvs[corner * 2]!, uvs[corner * 2 + 1]!]; };
    const [ru, rv] = at(relaxed, inner);
    expect(Math.hypot(ru! - u, rv! - v)).toBeLessThan(0.01);
    for (const vertex of border) expect(at(relaxed, vertex)).toEqual(at(flat.uvs!, vertex));
  });

  it("find the vertex or edge under the pointer, and those in a region", () => {
    const flat = plane();
    const topology = uvTopology(flat, flat.uvs!);
    const [u, v] = vertexPoint(topology, flat.uvs!, 0);
    expect(vertexAt(topology, flat.uvs!, u + 0.01, v, 0.02)).toBe(0);
    expect(vertexAt(topology, flat.uvs!, u + 0.1, v + 0.1, 0.02)).toBeUndefined();
    const edge = topology.edges[0]!;
    const [au, av] = vertexPoint(topology, flat.uvs!, edge.a), [bu, bv] = vertexPoint(topology, flat.uvs!, edge.b);
    expect(edgeAt(topology, flat.uvs!, (au + bu) / 2, (av + bv) / 2, 0.01)).toBe(0);
    const all = { minU: -1, minV: -1, maxU: 2, maxV: 2 };
    expect([verticesIn(topology, flat.uvs!, all).length, edgesIn(topology, flat.uvs!, all).length]).toEqual([25, 40]);
    expect([...verticesOf(topology, "edge", [flat.faceStarts[0]!])].length).toBe(2);
  });

  /** The plane's shared edges along its middle column of vertices, each named by one of its corner edges. */
  const middleColumn = (flat: PolyMesh, uvs: Float32Array) => {
    const topology = uvTopology(flat, uvs);
    const columns = [...new Set(topology.corners.map((_, vertex) => Math.round(vertexPoint(topology, uvs, vertex)[0] * 1e6)))].sort((a, b) => a - b);
    const middle = columns[2]! / 1e6;
    return topology.edges.filter((edge) => !isOpen(edge) && [edge.a, edge.b].every((vertex) => Math.abs(vertexPoint(topology, uvs, vertex)[0] - middle) < 1e-6)).map((edge) => edge.sides[0]!);
  };

  it("break a seam along a run of shared edges, parting an island it crosses from border to border", () => {
    const flat = plane();
    const cut = middleColumn(flat, flat.uvs!);
    expect(cut.length).toBe(4);
    const parted = breakEdges(flat, flat.uvs!, cut)!;
    expect([uvTopology(flat, parted).islands, uvTopology(flat, parted).edges.filter(isOpen).length]).toEqual([2, 16 + 8]);
    // One edge alone inside the island has no vertex where its faces part.
    expect(breakEdges(flat, flat.uvs!, [cut[1]!])).toBeUndefined();
  });

  it("unfold a squashed, sheared mapping of a flat island back to the model's own shape, the way the model winds", () => {
    const flat = plane();
    const squashed = transformCorners(flat.uvs!, Array.from({ length: flat.faceVertices.length }, (_, corner) => corner), [1, 0, 0.3, 0.2, 0.1, 0.1]);
    const { uvs, closed } = unfoldIslands(flat, squashed);
    expect(closed).toBe(0);
    for (let face = 0; face < faceCount(flat); face += 1) {
      const ratios = sides(flat, uvs!, face).map((length, index) => length / sides(flat, flat.uvs!, face)[index]!);
      expect(Math.max(...ratios) - Math.min(...ratios)).toBeLessThan(1e-3);
    }
    const winding = (coords: Float32Array) => {
      let total = 0;
      for (let face = 0; face < faceCount(flat); face += 1) {
        for (let corner = flat.faceStarts[face]!, end = flat.faceStarts[face + 1]!; corner < end; corner += 1) {
          const next = corner + 1 < end ? corner + 1 : flat.faceStarts[face]!;
          total += coords[corner * 2]! * coords[next * 2 + 1]! - coords[next * 2]! * coords[corner * 2 + 1]!;
        }
      }
      return Math.sign(total);
    };
    expect(winding(uvs!)).toBe(winding(flat.uvs!));
  });

  it("leave a closed island with no seam as it is, and open one along the seam Break cut", () => {
    const sphere = stackInput(nodeFromJson({ id: "n2", kind: "sphere", name: "Sphere001", color: "#1a9a70", modifiers: [{ id: "m1", kind: "unwrap", params: {} }] }) as GeometryNode, "m1");
    const charted = flattenMapping(sphere, 10);
    const whole = stitchEdges(sphere, charted, Array.from({ length: sphere.faceVertices.length }, (_, side) => side))!;
    expect(unfoldIslands(sphere, whole)).toEqual({ closed: 1, folded: 0 });
    // Cut from pole to pole along one meridian: the model's vertices with x = 0 and y > 0.
    const topology = uvTopology(sphere, whole);
    const on = (vertex: number) => { const at = topology.modelVertex[vertex]! * 3; return Math.abs(sphere.positions[at]!) < 1e-4 && sphere.positions[at + 1]! > -1e-4; };
    const meridian = topology.edges.filter((edge) => on(edge.a) && on(edge.b)).map((edge) => edge.sides[0]!);
    const opened = unfoldIslands(sphere, breakEdges(sphere, whole, meridian)!);
    const after = uvTopology(sphere, opened.uvs!);
    let flipped = 0, triangles = 0;
    for (let face = 0; face < faceCount(sphere); face += 1) {
      const from = sphere.faceStarts[face]!, to = sphere.faceStarts[face + 1]!;
      for (let corner = from + 1; corner + 1 < to; corner += 1) {
        const [a, b, c] = [from, corner, corner + 1].map((at) => [opened.uvs![at * 2]!, opened.uvs![at * 2 + 1]!]) as [number[], number[], number[]];
        const turn = (b[0]! - a[0]!) * (c[1]! - a[1]!) - (b[1]! - a[1]!) * (c[0]! - a[0]!);
        triangles += 1;
        if (turn < 0) flipped += 1;
      }
    }
    // One island still, open along both sides of the cut, every triangle wound as the model winds it.
    expect([opened.closed, opened.folded, after.islands, after.edges.filter(isOpen).length, flipped, triangles]).toEqual([0, 0, 1, 2 * meridian.length, 0, 960]);
  });
});
