/** World-space extents of objects, lights and cameras, and Zoom Extents for any view. */
import { Box3, Matrix4, Vector3 } from "three";
import type { Scene } from "../document/scene";
import type { Bounds } from "../geometry/mesh/polymesh";
import { nodeBounds } from "../document/evaluate";
import { isGeometry } from "../document/nodes";
import { geometryMatrix, inWorld } from "../hierarchy/links";
import { iconLines, iconMatrix, iconSize, isIcon } from "./icons";
import { boneEnd } from "../hierarchy/skin";
import { cameraFrame, type Vec3, type ViewState } from "./views";

/** Room left around the objects, as a factor of their extent. */
const MARGIN = 1.15;

/** Bounds of the shown objects, or only of `ids`, from each object's transformed box or icon; undefined when none is shown. */
export function sceneBounds(scene: Scene, ids?: ReadonlySet<string>): Bounds | undefined {
  const box = new Box3();
  const matrix = new Matrix4();
  const corner = new Vector3();
  for (const node of scene.nodes) {
    if (node.type === "foreign" || node.hidden || (ids && !ids.has(node.id))) continue;
    if (isIcon(node)) {
      const placed = inWorld(scene, node);
      const lines = iconLines(placed, iconSize(scene.grid.spacing), node.type === "bone" ? boneEnd(scene, node) : undefined);
      iconMatrix(placed, matrix);
      for (let index = 0; index < lines.length; index += 3) box.expandByPoint(corner.fromArray(lines, index).applyMatrix4(matrix));
      continue;
    }
    if (!isGeometry(node)) continue;
    const bounds = nodeBounds(node);
    if (!bounds) continue;
    const { min, max } = bounds;
    matrix.copy(geometryMatrix(scene, node.id));
    for (let index = 0; index < 8; index += 1) {
      box.expandByPoint(corner.set(index & 1 ? max[0] : min[0], index & 2 ? max[1] : min[1], index & 4 ? max[2] : min[2]).applyMatrix4(matrix));
    }
  }
  return box.isEmpty() ? undefined : { min: [box.min.x, box.min.y, box.min.z], max: [box.max.x, box.max.y, box.max.z] };
}

/** Centre the view on `bounds` and zoom so they fill it, keeping the view's direction; empty bounds only centre. */
export function zoomExtents(state: ViewState, bounds: Bounds, aspect: number): ViewState {
  const { min, max } = bounds;
  const target: Vec3 = [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2];
  const ratio = Number.isFinite(aspect) && aspect > 0 ? aspect : 1;
  if (state.kind === "ortho") {
    const { right, up } = cameraFrame(state);
    let width = 0;
    let height = 0;
    for (let index = 0; index < 8; index += 1) {
      const d = [index & 1 ? max[0] - target[0] : min[0] - target[0], index & 2 ? max[1] - target[1] : min[1] - target[1], index & 4 ? max[2] - target[2] : min[2] - target[2]];
      width = Math.max(width, Math.abs(d[0]! * right[0] + d[1]! * right[1] + d[2]! * right[2]));
      height = Math.max(height, Math.abs(d[0]! * up[0] + d[1]! * up[1] + d[2]! * up[2]));
    }
    const half = Math.max(height, width / ratio) * MARGIN;
    return { ...state, target, halfHeight: half > 0 ? half : state.halfHeight };
  }
  const radius = Math.hypot(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2;
  const vertical = ((state.fov / 2) * Math.PI) / 180;
  const fit = Math.min(vertical, Math.atan(Math.tan(vertical) * ratio));
  const distance = (radius * MARGIN) / Math.sin(fit);
  return { ...state, target, distance: distance > 0 ? distance : state.distance };
}
