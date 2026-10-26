// @vitest-environment node
import { Matrix4 } from "three";
import { describe, expect, it } from "vitest";
import {
  bevelFaces, collapseVertices, edgeKey, elementFaces, extractFaces, extrudeFaces, flipFaces, insetFaces, removeFaces,
  selectedFaces, selectedVertices, transformVertices, weldVertices,
} from "../../src/geometry/mesh/editing";
import { faceCount, meshBounds, signedVolume, uniqueEdges, vertexCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { buildPrimitive } from "../../src/geometry/objects/primitives";

const cube = buildPrimitive("box", { length: 20, width: 20, height: 20, length_segments: 1, width_segments: 1, height_segments: 1 });
const euler = (mesh: PolyMesh) => vertexCount(mesh) - uniqueEdges(mesh).length / 2 + faceCount(mesh);
/** The cube's polygon whose vertices are all at the top. */
const top = (() => {
  for (let face = 0; face < faceCount(cube); face += 1) {
    const ring = cube.faceVertices.subarray(cube.faceStarts[face]!, cube.faceStarts[face + 1]!);
    if ([...ring].every((vertex) => cube.positions[vertex * 3 + 2] === 20)) return face;
  }
  throw new Error("no top");
})();
const ringOf = (mesh: PolyMesh, face: number) => [...mesh.faceVertices.subarray(mesh.faceStarts[face]!, mesh.faceStarts[face + 1]!)];
const zs = (mesh: PolyMesh, face: number) => ringOf(mesh, face).map((vertex) => mesh.positions[vertex * 3 + 2]);

describe("editable mesh operations", () => {
  it("find the vertices and polygons each sub-object level names", () => {
    const [a, b] = ringOf(cube, top) as [number, number];
    expect(selectedVertices(cube, "polygon", new Set([top])).length).toBe(4);
    expect([...selectedVertices(cube, "edge", new Set([edgeKey(b, a)]))]).toEqual([Math.min(a, b), Math.max(a, b)]);
    expect(selectedFaces(cube, "vertex", new Set([a])).size).toBe(3);
    expect(selectedFaces(cube, "edge", new Set([edgeKey(a, b)])).size).toBe(2);
    const moved = transformVertices(cube, selectedVertices(cube, "polygon", new Set([top])), new Matrix4().makeTranslation(0, 0, 5));
    expect(zs(moved, top)).toEqual([25, 25, 25, 25]);
  });

  it("extrude a polygon together or each on its own, keeping the mesh closed and the selection's index", () => {
    const up = extrudeFaces(cube, new Set([top]), 10, false);
    expect([vertexCount(up), faceCount(up), euler(up), zs(up, top)]).toEqual([12, 10, 2, [30, 30, 30, 30]]);
    expect(signedVolume(up)).toBeCloseTo(20 * 20 * 30, 3);
    const neighbour = selectedFaces(cube, "edge", new Set([edgeKey(ringOf(cube, top)[0]!, ringOf(cube, top)[1]!)]));
    const both = new Set([...neighbour]);
    expect(faceCount(extrudeFaces(cube, both, 5, false))).toBe(6 + 6);
    expect(faceCount(extrudeFaces(cube, both, 5, true))).toBe(6 + 8);
  });

  it("inset and bevel inside the polygon's border", () => {
    const inset = insetFaces(cube, new Set([top]), 2, false);
    const ring = ringOf(inset, top);
    const xs = ring.map((vertex) => inset.positions[vertex * 3]!);
    expect([faceCount(inset), Math.max(...xs), Math.min(...xs), zs(inset, top)]).toEqual([10, 8, -8, [20, 20, 20, 20]]);
    expect(euler(inset)).toBe(2);
    const bevel = bevelFaces(cube, new Set([top]), 10, -5, false);
    expect([Math.max(...ringOf(bevel, top).map((vertex) => bevel.positions[vertex * 3]!)), zs(bevel, top)[0]]).toEqual([5, 30]);
  });

  it("delete, flip and split polygons, dropping vertices nothing uses", () => {
    const open = removeFaces(cube, new Set([top]));
    expect([faceCount(open), vertexCount(open)]).toEqual([5, 8]);
    const corner = ringOf(cube, top)[0]!;
    const cut = removeFaces(cube, selectedFaces(cube, "vertex", new Set([corner])));
    expect([faceCount(cut), vertexCount(cut)]).toEqual([3, 7]);
    const all = new Set(Array.from({ length: 6 }, (_, face) => face));
    expect(signedVolume(flipFaces(cube, all))).toBeCloseTo(-signedVolume(cube));
    const { rest, part } = extractFaces(cube, new Set([top]));
    expect([faceCount(rest), faceCount(part), vertexCount(part), meshBounds(part).min[2]]).toEqual([5, 1, 4, 20]);
  });

  it("weld vertices that meet and collapse a polygon into a point", () => {
    const pair: PolyMesh = {
      positions: new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0.001]),
      faceStarts: new Uint32Array([0, 3, 6]), faceVertices: new Uint32Array([0, 1, 2, 3, 4, 5]), smoothing: new Uint32Array([1, 1]),
    };
    const welded = weldVertices(pair, Uint32Array.from([0, 1, 2, 3, 4, 5]), 0.01);
    expect([vertexCount(welded), faceCount(welded)]).toEqual([4, 2]);
    expect(vertexCount(weldVertices(pair, Uint32Array.from([0, 1, 2, 3, 4, 5]), 0.0001))).toBe(5);
    const pyramid = collapseVertices(cube, selectedVertices(cube, "polygon", new Set([top])));
    expect([vertexCount(pyramid), faceCount(pyramid), euler(pyramid)]).toEqual([5, 5, 2]);
  });

  it("find every polygon of an element", () => {
    const shifted = { ...cube, positions: cube.positions.map((value, index) => (index % 3 === 0 ? value + 100 : value)) };
    const two: PolyMesh = {
      positions: new Float32Array([...cube.positions, ...shifted.positions]),
      faceStarts: Uint32Array.from([...cube.faceStarts, ...[...cube.faceStarts].slice(1).map((start) => start + cube.faceVertices.length)]),
      faceVertices: Uint32Array.from([...cube.faceVertices, ...[...cube.faceVertices].map((vertex) => vertex + 8)]),
      smoothing: Uint32Array.from([...cube.smoothing, ...cube.smoothing]),
    };
    expect([...elementFaces(two, 7)].sort((a, b) => a - b)).toEqual([6, 7, 8, 9, 10, 11]);
  });
});
