/**
 * Where controllers put an object. The Path controller stands it % Along Path of its path's first spline, as the
 * path stands in the world (its links, pivot offset and modifiers included): segment by segment, as the classic
 * controller went, or along the length with Constant Velocity; a closed path goes round again past 100 per cent.
 * With Follow, the chosen axis runs along the path and the object stays upright on it, and Bank leans it into the
 * path's turns by Bank Amount, measured over a stretch of the path that Smoothness sets. Look At turns the chosen
 * axis towards the target's pivot (Flip turns the other end of it there), keeping the object upright, then turns
 * it by Roll about that line. Look At outranks Follow; the object's own scale, as its links make it, always stays.
 */
import { Matrix4, Quaternion, Vector3 } from "three";
import { MOTION_SLOTS } from "../document/animation";
import { evaluateNode } from "../document/evaluate";
import { isShapeNode, type ObjectNode, type SceneNode } from "../document/nodes";
import { bool, num, text, type ParamValues } from "../geometry/objects/params";
import { interpolationOf } from "../geometry/shapes/parametric";
import { frameAt, pathLine, pointAt, turnAt, type PathLine } from "../geometry/shapes/paths";
import type { Shape } from "../geometry/shapes/spline";

/** The objects a node's controllers place it by, by id. */
export const motionSources = (node: SceneNode): string[] =>
  (node.type === "foreign" || !node.motion ? [] : MOTION_SLOTS.flatMap((slot) => (node.motion![slot] ? [node.motion![slot]!.node] : [])));

const lines = new WeakMap<Shape, { readonly key: string; readonly line: PathLine | undefined }>();
/** A node's first spline as a path, as its stack leaves it and in its own space; undefined while it is no shape. */
export function pathOf(node: SceneNode | undefined): PathLine | undefined {
  if (!node || !isShapeNode(node)) return undefined;
  const shape = evaluateNode(node).shape?.shape;
  if (!shape) return undefined;
  const interpolation = interpolationOf(node.params);
  const key = `${interpolation.steps}/${interpolation.optimize}/${interpolation.adaptive}`;
  const known = lines.get(shape);
  if (known?.key === key) return known.line;
  const line = pathLine(shape, interpolation);
  lines.set(shape, { key, line });
  return line;
}

/** Where another object stands: its pivot, and its geometry with the pivot offset. */
export interface Standing { readonly world: Matrix4; readonly geometry: Matrix4 }

/** The fraction of the way along a path that a % Along Path stands for. */
export const pathFraction = (line: PathLine, percent: number) =>
  (line.closed ? percent / 100 - Math.floor(percent / 100) : Math.min(1, Math.max(0, percent / 100)));

/**
 * Pivot to world for `node` with its controllers applied to `own`, the matrix its transform and links give.
 * `find` gives another node, `place` where it stands, undefined when it cannot be placed (gone, or in a loop).
 */
export function controlledWorld(node: ObjectNode, own: Matrix4, find: (id: string) => SceneNode | undefined, place: (id: string) => Standing | undefined): Matrix4 {
  const position = new Vector3(), turn = new Quaternion(), scale = new Vector3();
  own.decompose(position, turn, scale);
  const path = node.motion?.position;
  const line = path && pathOf(find(path.node));
  const standing = line && place(path.node);
  if (path && line && standing) {
    const fraction = pathFraction(line, num(path.params, "percent"));
    const even = bool(path.params, "constant_velocity");
    position.set(...pointAt(line, fraction, even)).applyMatrix4(standing.geometry);
    if (bool(path.params, "follow")) {
      const frame = frameAt(line, fraction, even);
      const along = new Vector3(...frame.tangent).transformDirection(standing.geometry);
      aim(turn, along, new Vector3(...frame.binormal).transformDirection(standing.geometry), path.params);
      if (bool(path.params, "bank")) {
        // A full circle's worth of turning leans the object atan(Bank Amount): a turn to the left lowers its left side.
        const reach = Math.max(1e-4, (num(path.params, "smoothness") * line.length) / 20);
        // A mirrored path turns the other way in the world than about its own Z.
        const sense = standing.geometry.determinant() < 0 ? -1 : 1;
        const lean = -Math.atan((sense * num(path.params, "bank_amount") * turnAt(line, fraction, even, reach) * line.length) / (2 * Math.PI));
        turn.premultiply(new Quaternion().setFromAxisAngle(along, lean));
      }
    }
  }
  const look = node.motion?.rotation;
  const target = look && place(look.node);
  if (look && target) {
    const toward = new Vector3().setFromMatrixPosition(target.world).sub(position);
    if (toward.lengthSq() > 1e-18) {
      toward.normalize();
      aim(turn, toward, new Vector3(0, 0, 1), look.params);
      turn.premultiply(new Quaternion().setFromAxisAngle(toward, (num(look.params, "roll") * Math.PI) / 180));
    }
  }
  return new Matrix4().compose(position, turn, scale);
}

/**
 * Turns `turn` so the chosen axis (its other end with Flip) runs along `forward`, and the object stands up towards
 * `up`: its Z does for the X and Y axes, its Y for the Z axis, as a camera looks along -Z with Y up. Looking
 * straight along `up`, it stands up towards world Y instead, so a camera looking down sees what the Top view does.
 */
function aim(turn: Quaternion, forward: Vector3, up: Vector3, params: ParamValues): void {
  const main = forward.clone().multiplyScalar(bool(params, "flip") ? -1 : 1);
  const upright = up.clone().addScaledVector(forward, -up.dot(forward));
  if (upright.lengthSq() < 1e-12) upright.set(0, 1, 0).addScaledVector(forward, -forward.y);
  upright.normalize();
  const x = new Vector3(), y = new Vector3(), z = new Vector3();
  const axis = text(params, "axis");
  if (axis === "z") { z.copy(main); y.copy(upright); x.crossVectors(y, z); }
  else if (axis === "y") { y.copy(main); z.copy(upright); x.crossVectors(y, z); }
  else { x.copy(main); z.copy(upright); y.crossVectors(z, x); }
  turn.setFromRotationMatrix(new Matrix4().makeBasis(x, y, z));
}
