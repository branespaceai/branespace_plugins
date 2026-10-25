/** three.js cameras for view states, shared by drawing and picking so both see exactly the same thing. */
import { OrthographicCamera, PerspectiveCamera, Ray, Vector2, Vector3 } from "three";
import { cameraFrame, type Vec3, type ViewState } from "./views";

export type ViewCamera = OrthographicCamera | PerspectiveCamera;
type Frame = ReturnType<typeof cameraFrame>;

/** Point `camera` (the right kind for the state, or a new one) at the view; `reach` is how far the objects extend. */
export function viewCamera(state: ViewState, aspect: number, reach = 0, camera?: ViewCamera): { camera: ViewCamera; frame: Frame } {
  const frame = cameraFrame(state, reach);
  let view: ViewCamera;
  if (state.kind === "ortho") {
    const ortho = camera instanceof OrthographicCamera ? camera : new OrthographicCamera();
    ortho.left = -state.halfHeight * aspect; ortho.right = state.halfHeight * aspect;
    ortho.top = state.halfHeight; ortho.bottom = -state.halfHeight;
    ortho.near = 1; ortho.far = distance(frame.position, state.target) * 2;
    view = ortho;
  } else {
    const perspective = camera instanceof PerspectiveCamera ? camera : new PerspectiveCamera();
    perspective.fov = state.fov; perspective.aspect = aspect;
    perspective.near = Math.max(1e-4, state.distance * 1e-3); perspective.far = state.distance * 1e3;
    view = perspective;
  }
  view.position.set(...frame.position);
  view.up.set(...frame.up);
  view.lookAt(...state.target);
  view.updateProjectionMatrix();
  view.updateMatrixWorld();
  return { camera: view, frame };
}

/** The world ray under a point given in normalised viewport coordinates (-1..1, y up). */
export function viewRay(camera: ViewCamera, ndc: { x: number; y: number }): Ray {
  const ray = new Ray();
  const point = new Vector3(ndc.x, ndc.y, -1).unproject(camera);
  if (camera instanceof OrthographicCamera) {
    ray.origin.copy(point);
    ray.direction.set(0, 0, -1).transformDirection(camera.matrixWorld);
  } else {
    ray.origin.setFromMatrixPosition(camera.matrixWorld);
    ray.direction.copy(point).sub(ray.origin).normalize();
  }
  return ray;
}

/** Where a world point lands in a viewport of `size` CSS pixels (top-left origin), or undefined behind the camera. */
export function toScreen(camera: ViewCamera, point: Vector3, size: Vector2): Vector2 | undefined {
  const projected = point.clone().project(camera);
  if (!Number.isFinite(projected.z) || projected.z < -1 || projected.z > 1) return undefined;
  return new Vector2(((projected.x + 1) / 2) * size.x, ((1 - projected.y) / 2) * size.y);
}

function distance(a: Vec3, b: Vec3): number {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}
