/** Viewport kinds, their camera states and the home views (Z-up world, as in 3ds Max). */
import type { GridSettings } from "../document/scene";

export type Vec3 = readonly [number, number, number];
export type OrthoType = "top" | "bottom" | "front" | "back" | "left" | "right";
export type ViewType = OrthoType | "perspective";

export interface OrthoState { readonly kind: "ortho"; readonly type: OrthoType; readonly target: Vec3; readonly halfHeight: number }
export interface PerspectiveState {
  readonly kind: "perspective";
  readonly target: Vec3;
  readonly distance: number;
  /** Azimuth of the camera around +Z, measured from +X towards +Y, in radians. */
  readonly yaw: number;
  /** Elevation of the camera above the XY plane, in radians. */
  readonly pitch: number;
  /** Vertical field of view, in degrees. */
  readonly fov: number;
  /** Turn about the view direction, in radians; a camera's view keeps the camera's roll. */
  readonly roll?: number;
}
export type ViewState = OrthoState | PerspectiveState;

export const VIEW_LABELS: Record<ViewType, string> = {
  top: "Top", bottom: "Bottom", front: "Front", back: "Back", left: "Left", right: "Right", perspective: "Perspective",
};

/** Screen right and up for each orthographic view; the camera looks along -(right x up). */
export const ORTHO_AXES: Record<OrthoType, { readonly right: Vec3; readonly up: Vec3 }> = {
  top: { right: [1, 0, 0], up: [0, 1, 0] },
  bottom: { right: [1, 0, 0], up: [0, -1, 0] },
  front: { right: [1, 0, 0], up: [0, 0, 1] },
  back: { right: [-1, 0, 0], up: [0, 0, 1] },
  left: { right: [0, -1, 0], up: [0, 0, 1] },
  right: { right: [0, 1, 0], up: [0, 0, 1] },
};

/** "traced" shows the Path Tracer's picture, refining live (see render/liveTrace.ts), one viewport at a time. */
export type ShadedStyle = "smooth" | "facets" | "traced";
export type Shading = ShadedStyle | "wireframe";
export const SHADINGS: readonly Shading[] = ["smooth", "facets", "wireframe", "traced"];
export const SHADING_LABELS: Record<Shading, string> = { smooth: "Smooth + Highlights", facets: "Facets + Highlights", wireframe: "Wireframe", traced: "Path Traced" };
/**
 * How a viewport draws objects. It belongs to the viewport, not its camera, so switching the view keeps it;
 * the shaded style is remembered while the viewport shows wireframes, so F3 toggles back to it.
 */
export interface ViewDisplay { readonly wireframe: boolean; readonly shaded: ShadedStyle; readonly edgedFaces: boolean }

export const shadingOf = (display: ViewDisplay): Shading => (display.wireframe ? "wireframe" : display.shaded);
export const pathTraced = (display: ViewDisplay | undefined): boolean => display?.shaded === "traced" && !display.wireframe;
/** The viewports' displays with one changed; Path Traced in one gives the others smooth shading, as one viewport traces at a time. */
export function withDisplay(displays: readonly ViewDisplay[], slot: number, display: ViewDisplay): ViewDisplay[] {
  return displays.map((item, index) => (index === slot ? display : display.shaded === "traced" && item.shaded === "traced" ? { ...item, shaded: "smooth" } : item));
}
export function withShading(display: ViewDisplay, shading: Shading): ViewDisplay {
  return shading === "wireframe" ? { ...display, wireframe: true } : { ...display, wireframe: false, shaded: shading };
}

/** The default four-viewport arrangement: Top, Front, Left and Perspective. */
export const DEFAULT_SLOTS: readonly ViewType[] = ["top", "front", "left", "perspective"];
export const MAX_PITCH = (89 * Math.PI) / 180;
const DEFAULT_FOV = 45;

/** Orthographic views start as wireframes and Perspective shaded, as in the classic layout. */
export function homeDisplay(type: ViewType): ViewDisplay {
  return { wireframe: type !== "perspective", shaded: "smooth", edgedFaces: false };
}

export function homeView(type: ViewType, grid: GridSettings): ViewState {
  const extent = grid.spacing * 10;
  if (type === "perspective") {
    return { kind: "perspective", target: [0, 0, 0], distance: extent * 3, yaw: -Math.PI / 4, pitch: Math.PI / 6, fov: DEFAULT_FOV };
  }
  return { kind: "ortho", type, target: [0, 0, 0], halfHeight: extent };
}

/** Switch a viewport to another view type, keeping what it looks at and roughly how much it shows. */
export function changeViewType(state: ViewState, type: ViewType): ViewState {
  const visible = state.kind === "ortho" ? state.halfHeight : state.distance * Math.tan(((state.fov / 2) * Math.PI) / 180);
  if (type === "perspective") {
    if (state.kind === "perspective") return state;
    const fov = DEFAULT_FOV;
    return { kind: "perspective", target: state.target, distance: visible / Math.tan(((fov / 2) * Math.PI) / 180), yaw: -Math.PI / 4, pitch: Math.PI / 6, fov };
  }
  return { kind: "ortho", type, target: state.target, halfHeight: visible };
}

/**
 * The frame moves, rotations, creation and the transform gizmo use in a view: the screen's right, up and
 * towards-the-viewer axes in orthographic views, the world's X, Y and Z in Perspective and camera views.
 */
export function viewFrame(state: ViewState): { readonly right: Vec3; readonly up: Vec3; readonly normal: Vec3 } {
  if (state.kind === "perspective") return { right: [1, 0, 0], up: [0, 1, 0], normal: [0, 0, 1] };
  const { right, up } = ORTHO_AXES[state.type];
  return { right, up, normal: cross(right, up) };
}

export function viewType(state: ViewState): ViewType {
  return state.kind === "ortho" ? state.type : "perspective";
}

export function cross(a: Vec3, b: Vec3): Vec3 {
  return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
}

/**
 * Camera placement and screen axes for any view state. Orthographic cameras stand back far enough to see
 * everything within `reach` of the origin, so no object is cut off in front of or behind the grid.
 */
export function cameraFrame(state: ViewState, reach = 0): { position: Vec3; right: Vec3; up: Vec3; forward: Vec3 } {
  if (state.kind === "ortho") {
    const { right, up } = ORTHO_AXES[state.type];
    const back = cross(right, up);
    const distance = Math.max(1e4, state.halfHeight * 100, 2 * (reach + Math.hypot(...state.target)));
    const position: Vec3 = [state.target[0] + back[0] * distance, state.target[1] + back[1] * distance, state.target[2] + back[2] * distance];
    return { position, right, up, forward: [-back[0], -back[1], -back[2]] };
  }
  const c = Math.cos(state.pitch);
  const offset: Vec3 = [c * Math.cos(state.yaw), c * Math.sin(state.yaw), Math.sin(state.pitch)];
  const position: Vec3 = [state.target[0] + offset[0] * state.distance, state.target[1] + offset[1] * state.distance, state.target[2] + offset[2] * state.distance];
  const forward: Vec3 = [-offset[0], -offset[1], -offset[2]];
  // Level whatever the pitch, so a view looking straight down still has a right.
  const level: Vec3 = [-Math.sin(state.yaw), Math.cos(state.yaw), 0];
  const roll = state.roll ?? 0;
  const turned = cross(forward, level);
  const right: Vec3 = roll === 0 ? level : [0, 1, 2].map((axis) => level[axis]! * Math.cos(roll) + turned[axis]! * Math.sin(roll)) as unknown as Vec3;
  return { position, right, up: cross(right, forward), forward };
}

/** Screen pixels per world unit at the view's target. */
export function pixelsPerUnit(state: ViewState, viewportHeight: number): number {
  const halfHeight = state.kind === "ortho" ? state.halfHeight : state.distance * Math.tan(((state.fov / 2) * Math.PI) / 180);
  return viewportHeight / (2 * halfHeight);
}
