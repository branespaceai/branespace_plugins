/**
 * The transform gizmo, drawn at the transform centre in every viewport at a steady size on screen and turned
 * to each view's frame: for Move, an arrow along each axis and a square for each of the XY, YZ and ZX planes;
 * for Rotate, a ring about each axis; for Scale, the axes and a triangle that scales uniformly. The chosen
 * constraint shows yellow and the handle under the pointer white. Picking uses the very shapes drawn here.
 */
import {
  BufferAttribute, BufferGeometry, DoubleSide, Group, LineBasicMaterial, LineSegments, Matrix4, Mesh, MeshBasicMaterial,
  OrthographicCamera, Vector3, type PerspectiveCamera,
} from "three";
import type { Vec3 } from "../document/nodes";
import { CONSTRAINT_AXES, ROTATION_AXIS, type Constraint } from "../interaction/constraints";
import type { ViewCamera } from "./camera";

export type GizmoMode = "move" | "rotate" | "scale";
/** What a press on the gizmo grabs: an axis, a plane, or uniform scaling. */
export type GizmoHandle = Constraint | "uniform";

export interface GizmoState {
  readonly mode: GizmoMode;
  readonly center: Vec3;
  readonly constraint: Constraint;
  readonly hovered?: GizmoHandle | undefined;
}

export const GIZMO_LAYER = 11;
/** The length of an axis on screen, in CSS pixels. */
export const GIZMO_PIXELS = 84;
const AXIS_COLORS = [0xff3b30, 0x34c759, 0x3d7dff] as const;
const ACTIVE = 0xffd400;
const HOVER = 0xffffff;
const PLANE_LOW = 0.2, PLANE_HIGH = 0.42, ARROW = 0.16, RING_SIDES = 48, TRIANGLE = 0.38;

/** A handle's shape in gizmo units: segments picked within a few pixels, or a polygon picked inside. */
export interface HandleShape {
  readonly handle: GizmoHandle;
  readonly color: number;
  readonly lines: readonly Vec3[];
  readonly area?: readonly Vec3[];
  /**
   * An arrow's axis, a square's normal or a ring's axis, in gizmo units: arrows seen end-on and squares seen
   * edge-on are neither drawn nor picked, and rings seen edge-on give way to the ring that faces the viewer.
   */
  readonly facing?: { readonly kind: "axis" | "plane" | "ring"; readonly direction: Vec3 };
}

const unit = (axis: 0 | 1 | 2, length: number): Vec3 => [axis === 0 ? length : 0, axis === 1 ? length : 0, axis === 2 ? length : 0];
const add = (a: Vec3, b: Vec3): Vec3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];

/** Every handle of a mode, in the order picking prefers them. */
export function handleShapes(mode: GizmoMode): HandleShape[] {
  if (mode === "rotate") {
    return ([0, 1, 2] as const).map((axis) => {
      const [a, b] = [(axis + 1) % 3, (axis + 2) % 3] as [0 | 1 | 2, 0 | 1 | 2];
      const lines: Vec3[] = [];
      for (let side = 0; side < RING_SIDES; side += 1) {
        for (const step of [side, side + 1]) {
          const angle = (step / RING_SIDES) * Math.PI * 2;
          lines.push(add(unit(a, Math.cos(angle)), unit(b, Math.sin(angle))));
        }
      }
      return { handle: (["x", "y", "z"] as const)[axis], color: AXIS_COLORS[axis], lines, facing: { kind: "ring" as const, direction: unit(axis, 1) } };
    });
  }
  const axes: HandleShape[] = ([0, 1, 2] as const).map((axis) => {
    const tip = unit(axis, 1);
    const lines: Vec3[] = [unit(axis, mode === "move" ? 0.12 : 0), tip];
    if (mode === "move") {
      // An arrow head of four strokes back from the tip.
      const [a, b] = [(axis + 1) % 3, (axis + 2) % 3] as [0 | 1 | 2, 0 | 1 | 2];
      for (const [da, db] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) lines.push(tip, add(unit(axis, 1 - ARROW), add(unit(a, da * ARROW * 0.35), unit(b, db * ARROW * 0.35))));
    }
    return { handle: (["x", "y", "z"] as const)[axis], color: AXIS_COLORS[axis], lines, ...(mode === "move" ? { facing: { kind: "axis" as const, direction: unit(axis, 1) } } : {}) };
  });
  if (mode === "scale") {
    const corners: Vec3[] = [unit(0, TRIANGLE), unit(1, TRIANGLE), unit(2, TRIANGLE)];
    // Only uniform scaling exists, so the axes are drawn but not picked.
    return [{ handle: "uniform", color: ACTIVE, lines: [corners[0]!, corners[1]!, corners[1]!, corners[2]!, corners[2]!, corners[0]!], area: corners }, ...axes.map((shape) => ({ ...shape, handle: "uniform" as const }))];
  }
  const planes: HandleShape[] = (["xy", "yz", "zx"] as const).map((plane) => {
    const [a, b] = CONSTRAINT_AXES[plane] as [0 | 1 | 2, 0 | 1 | 2];
    const area: Vec3[] = [add(unit(a, PLANE_LOW), unit(b, PLANE_LOW)), add(unit(a, PLANE_HIGH), unit(b, PLANE_LOW)), add(unit(a, PLANE_HIGH), unit(b, PLANE_HIGH)), add(unit(a, PLANE_LOW), unit(b, PLANE_HIGH))];
    const normal = unit(([0, 1, 2] as const).find((axis) => axis !== a && axis !== b)!, 1);
    return { handle: plane, color: 0xd0d0d0, lines: area.flatMap((corner, index) => [corner, area[(index + 1) % 4]!]), area, facing: { kind: "plane" as const, direction: normal } };
  });
  // Planes first: their squares sit between the axes and would otherwise lose to an arrow's shaft.
  return [...planes, ...axes];
}

/** The direction the eye looks in at the centre. */
export function viewDirection(camera: ViewCamera, center: Vector3): Vector3 {
  if (camera instanceof OrthographicCamera) return new Vector3(0, 0, -1).transformDirection(camera.matrixWorld);
  return center.clone().sub(camera.position).normalize();
}

/** Whether a handle shows from where the eye looks: not an arrow pointing at it, not a square seen edge-on. */
export function handleVisible(shape: HandleShape, frame: { right: Vec3; up: Vec3; normal: Vec3 }, view: Vector3): boolean {
  if (!shape.facing || shape.facing.kind === "ring") return true;
  const [x, y, z] = shape.facing.direction;
  const world = new Vector3(...frame.right).multiplyScalar(x).addScaledVector(new Vector3(...frame.up), y).addScaledVector(new Vector3(...frame.normal), z);
  const along = Math.abs(world.normalize().dot(view));
  return shape.facing.kind === "axis" ? along < 0.97 : along > 0.25;
}

/** How squarely a handle's direction faces along the view, from 0 (across it) to 1 (along it). */
export function facingAlong(shape: HandleShape, frame: { right: Vec3; up: Vec3; normal: Vec3 }, view: Vector3): number {
  if (!shape.facing) return 0;
  const [x, y, z] = shape.facing.direction;
  const world = new Vector3(...frame.right).multiplyScalar(x).addScaledVector(new Vector3(...frame.up), y).addScaledVector(new Vector3(...frame.normal), z);
  return Math.abs(world.normalize().dot(view));
}

/** World units per gizmo unit at the centre, so the gizmo keeps its size on screen. */
export function gizmoScale(camera: ViewCamera, center: Vector3, viewportHeight: number): number {
  const height = Math.max(1, viewportHeight);
  if (camera instanceof OrthographicCamera) return ((camera.top - camera.bottom) / height) * GIZMO_PIXELS;
  const lens = camera as PerspectiveCamera;
  const forward = new Vector3(0, 0, -1).transformDirection(lens.matrixWorld);
  const depth = Math.max(lens.near, center.clone().sub(lens.position).dot(forward));
  return ((2 * depth * Math.tan(((lens.fov / 2) * Math.PI) / 180)) / height) * GIZMO_PIXELS;
}

/** The gizmo's matrix in a view: at the centre, turned to the view's frame, sized for its viewport. */
export function gizmoMatrix(frame: { right: Vec3; up: Vec3; normal: Vec3 }, center: Vec3, scale: number, target = new Matrix4()): Matrix4 {
  target.makeBasis(new Vector3(...frame.right), new Vector3(...frame.up), new Vector3(...frame.normal));
  target.scale(new Vector3(scale, scale, scale));
  return target.setPosition(center[0], center[1], center[2]);
}

/** Whether a handle shows the chosen constraint: its axis or plane (and a plane's axes), the ring a rotation turns on, or the scale triangle. */
function isActive(shape: HandleShape, state: GizmoState): boolean {
  if (state.mode === "scale") return shape.area !== undefined;
  if (state.mode === "rotate") return shape.handle === (["x", "y", "z"] as const)[ROTATION_AXIS[state.constraint]];
  return shape.handle === state.constraint || (shape.handle.length === 1 && state.constraint.includes(shape.handle));
}

/** The drawn gizmo; one per renderer, placed anew for each viewport before it draws. */
export class TransformGizmo {
  readonly root = new Group();
  #state: GizmoState | undefined;
  readonly #parts: { shape: HandleShape; line: LineSegments<BufferGeometry, LineBasicMaterial>; fill?: Mesh<BufferGeometry, MeshBasicMaterial> }[] = [];

  constructor() {
    this.root.matrixAutoUpdate = false;
    this.root.visible = false;
  }

  get state(): GizmoState | undefined { return this.#state; }

  /** Shows the gizmo for `state`, or hides it; says whether the picture changed. */
  sync(state: GizmoState | undefined): boolean {
    const shown = this.#state;
    if (shown === state || (shown && state && shown.mode === state.mode && shown.constraint === state.constraint && shown.hovered === state.hovered
      && shown.center.every((value, index) => value === state.center[index]))) return false;
    if (shown?.mode !== state?.mode) this.#build(state?.mode);
    this.#state = state;
    this.root.visible = state !== undefined;
    if (state) {
      for (const part of this.#parts) {
        const color = part.shape.handle === state.hovered ? HOVER : isActive(part.shape, state) ? ACTIVE : part.shape.color;
        part.line.material.color.setHex(color);
        if (part.fill) {
          part.fill.material.color.setHex(color);
          part.fill.material.opacity = part.shape.handle === state.hovered || isActive(part.shape, state) ? 0.4 : 0.15;
        }
      }
    }
    return true;
  }

  /** Places the gizmo for one viewport, showing only the handles that viewport can use. */
  place(frame: { right: Vec3; up: Vec3; normal: Vec3 }, camera: ViewCamera, viewportHeight: number): void {
    const state = this.#state;
    if (!state) return;
    const center = new Vector3(...state.center);
    const view = viewDirection(camera, center);
    for (const part of this.#parts) {
      const visible = handleVisible(part.shape, frame, view);
      part.line.visible = visible;
      if (part.fill) part.fill.visible = visible;
    }
    gizmoMatrix(frame, state.center, gizmoScale(camera, center, viewportHeight), this.root.matrix);
    this.root.matrixWorldNeedsUpdate = true;
    this.root.updateMatrixWorld(true);
  }

  dispose(): void { this.#build(undefined); }

  #build(mode: GizmoMode | undefined): void {
    for (const part of this.#parts.splice(0)) {
      this.root.remove(part.line);
      part.line.geometry.dispose();
      part.line.material.dispose();
      if (part.fill) { this.root.remove(part.fill); part.fill.geometry.dispose(); part.fill.material.dispose(); }
    }
    if (!mode) return;
    for (const shape of handleShapes(mode)) {
      const geometry = new BufferGeometry();
      geometry.setAttribute("position", new BufferAttribute(new Float32Array(shape.lines.flat()), 3));
      // Always on top, and never hiding anything from the depth test.
      const line = new LineSegments(geometry, new LineBasicMaterial({ color: shape.color, depthTest: false, depthWrite: false, transparent: true }));
      line.layers.set(GIZMO_LAYER);
      line.renderOrder = 10;
      line.frustumCulled = false;
      this.root.add(line);
      let fill: Mesh<BufferGeometry, MeshBasicMaterial> | undefined;
      if (shape.area) {
        const area = new BufferGeometry();
        area.setAttribute("position", new BufferAttribute(new Float32Array(shape.area.flat()), 3));
        area.setIndex(shape.area.length === 4 ? [0, 1, 2, 0, 2, 3] : [0, 1, 2]);
        fill = new Mesh(area, new MeshBasicMaterial({ color: shape.color, transparent: true, opacity: 0.15, side: DoubleSide, depthTest: false, depthWrite: false }));
        fill.layers.set(GIZMO_LAYER);
        fill.renderOrder = 9;
        fill.frustumCulled = false;
        this.root.add(fill);
      }
      this.#parts.push({ shape, line, ...(fill ? { fill } : {}) });
    }
  }
}
