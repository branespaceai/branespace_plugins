/** Which handle of the transform gizmo is under the pointer, and the centre a transform works about. */
import { Matrix4, Vector2, Vector3 } from "three";
import { object } from "../document/edits";
import type { Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { selectionUnits } from "../hierarchy/groups";
import { worldMatrix } from "../hierarchy/links";
import { selectedVertices } from "../geometry/mesh/editing";
import { toScreen } from "../viewports/camera";
import { sceneBounds } from "../viewports/extents";
import { facingAlong, gizmoMatrix, gizmoScale, handleShapes, handleVisible, viewDirection, type GizmoHandle, type GizmoState } from "../viewports/gizmo";
import { viewFrame } from "../viewports/views";
import { segmentDistance } from "./picking";
import type { SubContext, ViewportPointer } from "./tools";

/** Pixels between the pointer and a handle's stroke that still count as a hit. */
export const HANDLE_PIXELS = 7;
/** How many pixels a ring seen edge-on gives away, so the ring facing the viewer wins where they cross. */
const EDGE_ON_RING = 3;

/** The handle under the pointer: inside a plane square or the scale triangle, else the nearest stroke in reach. */
export function gizmoHandleAt(state: Pick<GizmoState, "mode" | "center">, pointer: ViewportPointer): GizmoHandle | undefined {
  const frame = viewFrame(pointer.state);
  const center = new Vector3(...state.center);
  const matrix = gizmoMatrix(frame, state.center, gizmoScale(pointer.camera, center, pointer.size.y));
  const project = (point: Vec3) => toScreen(pointer.camera, new Vector3(...point).applyMatrix4(matrix), pointer.size);
  const view = viewDirection(pointer.camera, center);
  let best: { handle: GizmoHandle; distance: number } | undefined;
  for (const shape of handleShapes(state.mode)) {
    if (!handleVisible(shape, frame, view)) continue;
    if (shape.area) {
      const corners = shape.area.map(project);
      if (corners.every((corner): corner is Vector2 => corner !== undefined) && inside(pointer.point, corners)) return shape.handle;
    }
    const penalty = shape.facing?.kind === "ring" ? EDGE_ON_RING * (1 - facingAlong(shape, frame, view)) : 0;
    for (let at = 0; at + 1 < shape.lines.length; at += 2) {
      const a = project(shape.lines[at]!), b = project(shape.lines[at + 1]!);
      if (!a || !b) continue;
      const distance = segmentDistance(pointer.point, a, b);
      if (distance <= HANDLE_PIXELS && (!best || distance + penalty < best.distance)) best = { handle: shape.handle, distance: distance + penalty };
    }
  }
  return best?.handle;
}

/** Whether a point lies inside a convex polygon, whichever way round its corners go. */
function inside(point: Vector2, corners: readonly Vector2[]): boolean {
  let sign = 0;
  for (let index = 0; index < corners.length; index += 1) {
    const a = corners[index]!, b = corners[(index + 1) % corners.length]!;
    const cross = (b.x - a.x) * (point.y - a.y) - (b.y - a.y) * (point.x - a.x);
    if (cross === 0) continue;
    if (sign === 0) sign = Math.sign(cross);
    else if (Math.sign(cross) !== sign) return false;
  }
  return sign !== 0;
}

/**
 * Where a transform works about: the selected sub-objects' middle, one object's pivot (a closed group counts as
 * one object), or the middle of the selected objects' extent; undefined when nothing is selected.
 */
export function transformCenter(scene: Scene, selection: readonly string[], sub?: SubContext): Vec3 | undefined {
  if (sub) {
    const vertices = selectedVertices(sub.node.mesh, sub.level, sub.items);
    if (vertices.length === 0) return undefined;
    const matrix: Matrix4 = sub.matrix;
    const sum = new Vector3(), point = new Vector3();
    for (const vertex of vertices) sum.add(point.fromArray(sub.node.mesh.positions, vertex * 3).applyMatrix4(matrix));
    sum.divideScalar(vertices.length);
    return [sum.x, sum.y, sum.z];
  }
  const units = selectionUnits(scene, selection);
  if (units.length === 1) {
    if (!object(scene, units[0])) return undefined;
    const pivot = new Vector3().setFromMatrixPosition(worldMatrix(scene, units[0]!));
    return [pivot.x, pivot.y, pivot.z];
  }
  if (units.length === 0) return undefined;
  const bounds = sceneBounds(scene, new Set(selection));
  return bounds && [(bounds.min[0] + bounds.max[0]) / 2, (bounds.min[1] + bounds.max[1]) / 2, (bounds.min[2] + bounds.max[2]) / 2];
}
