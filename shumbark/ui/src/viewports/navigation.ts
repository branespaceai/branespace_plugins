/** Pure viewport navigation: zoom about the cursor, pan, and orbit (arc rotate) for Perspective. */
import { cameraFrame, MAX_PITCH, pixelsPerUnit, type Vec3, type ViewState } from "./views";

const HALF_HEIGHT_RANGE = { min: 1e-4, max: 1e8 } as const;
const DISTANCE_RANGE = { min: 1e-3, max: 1e9 } as const;
/** Radians of arc rotation per pixel dragged. */
export const ORBIT_RATE = 0.008;

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));
const add = (a: Vec3, b: Vec3, scale: number): Vec3 => [a[0] + b[0] * scale, a[1] + b[1] * scale, a[2] + b[2] * scale];

/** What a navigation drag does to the view. */
export type NavigationMode = "pan" | "orbit" | "zoom";

/**
 * The navigation a press starts whatever tool is on, Maya-style: Alt (Option) with the left button orbits, with
 * the middle button pans and with the right button zooms; the middle button alone pans and Ctrl+Alt with it
 * zooms, as in the classic modeller. For a mouse or trackpad without the other buttons, Shift+Alt (or
 * Option-Command) with the left button pans and Ctrl+Alt zooms (Control-click is a right-click on a Mac); Shift
 * alone with the left button stays the transform tools' Shift-copy.
 */
export function gestureFor(press: { button: number; altKey: boolean; ctrlKey: boolean; metaKey: boolean; shiftKey: boolean }): NavigationMode | undefined {
  if (press.button === 1) return press.altKey && press.ctrlKey ? "zoom" : "pan";
  if (!press.altKey) return undefined;
  if (press.button === 2) return "zoom";
  if (press.button !== 0) return undefined;
  return press.shiftKey || press.metaKey ? "pan" : press.ctrlKey ? "zoom" : "orbit";
}

/** Whether Shift keeps a navigation drag to one direction: not where it chose the gesture, Shift+Alt with the left button. */
export function straightens(press: { button: number; altKey: boolean; shiftKey: boolean }): boolean {
  return press.shiftKey && !(press.altKey && press.button === 0);
}

/** A zoom drag's factor (>1 zooms out): dragging right or up zooms in, as both Maya's dolly and the classic Zoom do. */
export function dragZoomFactor(dx: number, dy: number): number {
  return Math.exp(clamp(dy - dx, -400, 400) * 0.006);
}

/** Wheel delta to a zoom factor (>1 zooms out), normalised across pixel, line and page wheel modes. */
export function wheelFactor(deltaY: number, deltaMode: number): number {
  const pixels = deltaMode === 1 ? deltaY * 16 : deltaMode === 2 ? deltaY * 400 : deltaY;
  return Math.exp(clamp(pixels, -400, 400) * 0.0015);
}

/**
 * Zoom by `factor`. Orthographic views keep the world point under the cursor fixed; `ndc` is the
 * cursor in normalised viewport coordinates (-1..1, y up). Perspective views dolly towards the target.
 */
export function zoomView(state: ViewState, factor: number, ndc: { x: number; y: number }, aspect: number): ViewState {
  if (state.kind === "perspective") {
    return { ...state, distance: clamp(state.distance * factor, DISTANCE_RANGE.min, DISTANCE_RANGE.max) };
  }
  const halfHeight = clamp(state.halfHeight * factor, HALF_HEIGHT_RANGE.min, HALF_HEIGHT_RANGE.max);
  const { right, up } = cameraFrame(state);
  const shiftX = ndc.x * aspect * (state.halfHeight - halfHeight);
  const shiftY = ndc.y * (state.halfHeight - halfHeight);
  return { ...state, halfHeight, target: add(add(state.target, right, shiftX), up, shiftY) };
}

/** Pan so the scene follows the pointer: dx and dy are pixels, y growing downwards. */
export function panView(state: ViewState, dx: number, dy: number, viewportHeight: number): ViewState {
  const perPixel = 1 / pixelsPerUnit(state, Math.max(1, viewportHeight));
  const { right, up } = cameraFrame(state);
  return { ...state, target: add(add(state.target, right, -dx * perPixel), up, dy * perPixel) } as ViewState;
}

/** Arc rotate around the target. Orthographic views are left unchanged. */
export function orbitView(state: ViewState, dx: number, dy: number): ViewState {
  if (state.kind !== "perspective") return state;
  return { ...state, yaw: state.yaw - dx * ORBIT_RATE, pitch: clamp(state.pitch + dy * ORBIT_RATE, -MAX_PITCH, MAX_PITCH) };
}
