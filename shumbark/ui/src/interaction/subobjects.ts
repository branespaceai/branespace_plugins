/** Picking an editable mesh's sub-objects: vertices and edges near the pointer, polygons under it, and regions. */
import type { Matrix4, Vector2 } from "three";
import type { MeshNode } from "../document/nodes";
import { transformMatrix } from "../document/transforms";
import { edgeKey, elementFaces, type SubLevel } from "../geometry/mesh/editing";
import { uniqueEdges } from "../geometry/mesh/polymesh";
import { viewRay, type ViewCamera } from "../viewports/camera";
import { localRay, nearestTriangle, projectVertices, segmentCrossesBox, segmentDistance, triangleFaces, type Region } from "./picking";

/** Pixels between the pointer and a vertex or an edge that still count as a hit. */
export const VERTEX_TOLERANCE = 6;
export const EDGE_TOLERANCE = 4;

export interface SubPointer {
  readonly camera: ViewCamera;
  readonly size: Vector2;
  readonly point: Vector2;
  /** Orthographic views see along the whole line, so they also hit behind the ray's origin. */
  readonly ortho: boolean;
}

/** `matrix` places the mesh in the world; without one it stands where its own transform puts it. */
const asItem = (node: MeshNode, matrix = transformMatrix(node.transform)) => ({ id: node.id, mesh: node.mesh, matrix });

/** What a click names: the nearest vertex or edge, or the polygon under the pointer (with its element). */
export function pickSubObjects(node: MeshNode, level: SubLevel, pointer: SubPointer, matrix?: Matrix4): number[] {
  const item = asItem(node, matrix);
  if (level === "vertex" || level === "edge") {
    const screen = projectVertices(item, pointer.camera, pointer.size);
    let best: { key: number; distance: number; depth: number } | undefined;
    const consider = (key: number, distance: number, depth: number, tolerance: number) => {
      if (distance > tolerance) return;
      if (!best || distance < best.distance - 0.5 || (Math.abs(distance - best.distance) <= 0.5 && depth < best.depth)) best = { key, distance, depth };
    };
    if (level === "vertex") {
      screen.forEach((at, vertex) => { if (at) consider(vertex, at.distanceTo(pointer.point), at.depth, VERTEX_TOLERANCE); });
    } else {
      const pairs = uniqueEdges(node.mesh);
      for (let index = 0; index < pairs.length; index += 2) {
        const a = screen[pairs[index]!], b = screen[pairs[index + 1]!];
        if (a && b) consider(edgeKey(pairs[index]!, pairs[index + 1]!), segmentDistance(pointer.point, a, b), Math.min(a.depth, b.depth), EDGE_TOLERANCE);
      }
    }
    return best ? [(best as { key: number }).key] : [];
  }
  const ndc = { x: (pointer.point.x / pointer.size.x) * 2 - 1, y: 1 - (pointer.point.y / pointer.size.y) * 2 };
  const { origin, direction } = localRay(item.matrix, viewRay(pointer.camera, ndc));
  const hit = nearestTriangle(node.mesh, origin, direction, pointer.ortho);
  if (!hit) return [];
  const face = triangleFaces(node.mesh)[hit.triangle]!;
  return level === "element" ? [...elementFaces(node.mesh, face)] : [face];
}

/** What a region takes in: vertices inside it, edges crossing it, and polygons with a vertex or an edge inside. */
export function regionSubObjects(node: MeshNode, level: SubLevel, camera: ViewCamera, size: Vector2, region: Region, matrix?: Matrix4): number[] {
  const box = { x0: Math.min(region.x0, region.x1), y0: Math.min(region.y0, region.y1), x1: Math.max(region.x0, region.x1), y1: Math.max(region.y0, region.y1) };
  const screen = projectVertices(asItem(node, matrix), camera, size);
  const inside = (vertex: number) => {
    const at = screen[vertex];
    return at !== undefined && at.x >= box.x0 && at.x <= box.x1 && at.y >= box.y0 && at.y <= box.y1;
  };
  const crosses = (a: number, b: number) => {
    const pa = screen[a], pb = screen[b];
    return pa !== undefined && pb !== undefined && segmentCrossesBox(pa, pb, box);
  };
  const { mesh } = node;
  if (level === "vertex") return screen.flatMap((_, vertex) => (inside(vertex) ? [vertex] : []));
  if (level === "edge") {
    const pairs = uniqueEdges(mesh);
    const keys: number[] = [];
    for (let index = 0; index < pairs.length; index += 2) if (crosses(pairs[index]!, pairs[index + 1]!)) keys.push(edgeKey(pairs[index]!, pairs[index + 1]!));
    return keys;
  }
  const faces = new Set<number>();
  for (let face = 0; face < mesh.faceStarts.length - 1; face += 1) {
    const ring = mesh.faceVertices.subarray(mesh.faceStarts[face]!, mesh.faceStarts[face + 1]!);
    if (ring.some((vertex, index) => inside(vertex) || crosses(vertex, ring[(index + 1) % ring.length]!))) {
      if (level === "element") for (const other of elementFaces(mesh, face)) faces.add(other);
      else faces.add(face);
    }
  }
  return [...faces];
}
