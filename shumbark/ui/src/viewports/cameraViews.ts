/**
 * Camera viewports: what a camera sees as a perspective view of the point at its target distance, and the
 * camera placement a navigated view stands for. Cameras keep a horizontal field of view, as in the classic
 * modeller, so the vertical one follows each viewport's shape; views keep a vertical one.
 */
import { Matrix4, Quaternion, Vector3 } from "three";
import { CAMERA_PARAMS } from "../document/lights";
import { fileCoordinate, type CameraNode, type Transform } from "../document/nodes";
import type { Scene } from "../document/scene";
import { rotationDegrees, rotationQuaternion, transformMatrix } from "../document/transforms";
import { inWorld, localTransform, parentMatrix } from "../hierarchy/links";
import { fitParam, num, type ParamValues } from "../geometry/objects/params";
import { cameraFrame, type PerspectiveState } from "./views";

const DEGREES = Math.PI / 180;
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));
const [FOV, TARGET_DISTANCE] = CAMERA_PARAMS as [typeof CAMERA_PARAMS[number], typeof CAMERA_PARAMS[number]];

/** The vertical field of view, in degrees, of a horizontal one at a width-over-height aspect. */
export const verticalFov = (horizontal: number, aspect: number) => (2 * Math.atan(Math.tan((horizontal * DEGREES) / 2) / aspect)) / DEGREES;
export const horizontalFov = (vertical: number, aspect: number) => (2 * Math.atan(Math.tan((vertical * DEGREES) / 2) * aspect)) / DEGREES;

/** The camera's view in a viewport of `aspect`, its roll included; pass a linked camera as it stands in the world (see `inWorld`). */
export function cameraView(node: CameraNode, aspect: number): PerspectiveState {
  const turn = rotationQuaternion(node.transform.rotation);
  const forward = new Vector3(0, 0, -1).applyQuaternion(turn);
  const right = new Vector3(1, 0, 0).applyQuaternion(turn);
  const distance = num(node.params, "target_distance");
  const [x, y, z] = node.transform.position;
  const pitch = Math.asin(clamp(-forward.z, -1, 1));
  // Looking straight up or down, the heading comes from the camera's right instead of its view.
  const yaw = Math.hypot(forward.x, forward.y) > 1e-9 ? Math.atan2(-forward.y, -forward.x) : Math.atan2(-right.x, right.y);
  const level = new Vector3(-Math.sin(yaw), Math.cos(yaw), 0);
  const roll = Math.atan2(level.clone().cross(right).dot(forward), level.dot(right));
  return {
    kind: "perspective", target: [x + forward.x * distance, y + forward.y * distance, z + forward.z * distance],
    distance, yaw, pitch, fov: verticalFov(num(node.params, "fov"), aspect), ...(Math.abs(roll) > 1e-9 ? { roll } : {}),
  };
}

/** Where a camera stands and how it is turned to see `state`; the scale is the camera's own. */
export function cameraPlacement(state: PerspectiveState, scale: Transform["scale"] = [1, 1, 1]): Transform {
  const { position, right, up, forward } = cameraFrame(state);
  const basis = new Matrix4().makeBasis(new Vector3(...right), new Vector3(...up), new Vector3(-forward[0], -forward[1], -forward[2]));
  return {
    position: [fileCoordinate(position[0]), fileCoordinate(position[1]), fileCoordinate(position[2])],
    rotation: rotationDegrees(new Quaternion().setFromRotationMatrix(basis)), scale,
  };
}

/** The camera moved to see `state`: navigating a camera viewport moves its camera and keeps its field of view. */
export function viewedCamera(node: CameraNode, state: PerspectiveState): CameraNode {
  const params: ParamValues = { ...node.params, target_distance: fitParam(TARGET_DISTANCE, state.distance) };
  return { ...node, transform: cameraPlacement(state, node.transform.scale), params };
}

/** The camera moved to see `state`, wherever it hangs: its transform under its parent puts it there. */
export function viewedCameraIn(scene: Scene, node: CameraNode, state: PerspectiveState): CameraNode {
  const moved = viewedCamera(node, state);
  if (!parentMatrix(scene, node)) return moved;
  return { ...moved, transform: localTransform(scene, node, transformMatrix({ ...moved.transform, scale: inWorld(scene, node).transform.scale })) };
}

/** A new camera's parameters for a view of `aspect`: its field of view made horizontal, its target distance the view's. */
export function cameraParamsFor(state: PerspectiveState, aspect: number): ParamValues {
  return { fov: fitParam(FOV, horizontalFov(state.fov, aspect)), target_distance: fitParam(TARGET_DISTANCE, state.distance) };
}
