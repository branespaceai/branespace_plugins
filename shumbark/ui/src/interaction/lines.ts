/**
 * Line, as in the classic Create panel: a click places a knot of the Initial Type, a drag one of the Drag Type with
 * its handles pulled out along the drag, and the next segment trails the pointer. A click on the first knot closes
 * the spline; right-click or Esc ends it open. Each line is one undo step, an editable spline whose pivot is its
 * first knot.
 */
import { Vector3 } from "three";
import { addNode } from "../document/edits";
import { fileCoordinate, nextNodeId, nextNodeName, tidy, WIRE_COLORS, type SplineNode, type Vec3 } from "../document/nodes";
import type { Gesture } from "../document/session";
import { fitParam, text } from "../geometry/objects/params";
import { LINE_KIND, SHAPE_PARAMS } from "../geometry/shapes/parametric";
import { makeKnot, type Knot, type KnotType } from "../geometry/shapes/spline";
import { toScreen, viewRay } from "../viewports/camera";
import { constructionPlane, planePoint, planeRotation, snap, type ConstructionPlane, type Vec2 } from "./creation";
import { DRAG_PIXELS, isOrtho, ndc, type PointerTool, type ToolContext, type ViewportPointer } from "./tools";

export const LINE_PROMPT = "Click to place knots, drag to pull out curves; click the first knot to close, right-click or Esc to end.";
/** Pixels from the first knot within which a click closes the line. */
const CLOSE_PIXELS = 6;

interface Drawing {
  readonly gesture: Gesture;
  readonly plane: ConstructionPlane;
  /** The first knot, where the pivot stands, in plane coordinates. */
  readonly origin: Vec2;
  readonly id: string;
  readonly name: string;
  readonly color: number;
  readonly knots: Knot[];
  /** The knot being placed while the button is down, and whether the press has become a drag. */
  press?: { readonly at: Vec2; readonly start: ViewportPointer; dragging: boolean };
  /** Where the pointer is, for the segment that trails it. */
  trail?: Vec2;
}

export function lineTool(context: ToolContext): PointerTool {
  let active: Drawing | undefined;
  const settings = () => context.creationParams(LINE_KIND);
  const pointOn = (pointer: ViewportPointer, plane: ConstructionPlane): Vec2 | undefined => {
    const point = planePoint(viewRay(pointer.camera, ndc(pointer)), plane, isOrtho(pointer));
    if (!point || !context.snapping()) return point;
    const spacing = context.grid().spacing;
    return [snap(point[0], spacing), snap(point[1], spacing)];
  };
  const local = (state: Drawing, point: Vec2): Vec3 => [tidy(point[0] - state.origin[0]), tidy(point[1] - state.origin[1]), 0];
  const world = (state: Drawing, point: Vec2) => new Vector3(...state.plane.right).multiplyScalar(point[0]).addScaledVector(new Vector3(...state.plane.up), point[1]);

  const show = (state: Drawing, closed = false) => {
    const knots = state.trail && !closed ? [...state.knots, makeKnot("corner", local(state, state.trail))] : state.knots;
    const at = world(state, state.origin);
    const values = settings();
    const node: SplineNode = {
      type: "spline", id: state.id, name: state.name, color: state.color, hidden: false, frozen: false, modifiers: [], extraParams: {}, extra: {},
      // A single knot shows nothing yet.
      shape: { splines: knots.length >= 2 ? [{ closed, knots: [...knots] }] : [] },
      params: Object.fromEntries(SHAPE_PARAMS.map((spec) => [spec.key, fitParam(spec, values[spec.key])])),
      transform: { position: [fileCoordinate(at.x), fileCoordinate(at.y), fileCoordinate(at.z)], rotation: planeRotation(state.plane), scale: [1, 1, 1] },
    };
    state.gesture.update((base) => addNode(base, node));
  };
  const finish = (closed: boolean) => {
    const state = active!;
    active = undefined;
    state.trail = undefined;
    if (state.knots.length < 2) {
      state.gesture.cancel();
      context.prompt(LINE_PROMPT);
      return;
    }
    show(state, closed);
    state.gesture.commit();
    context.created?.(state.id);
    context.prompt(`Created ${state.name}. Click to start another line.`);
  };
  const place = (state: Drawing, point: Vec2, pointer: ViewportPointer) => {
    state.knots.push(makeKnot(text(settings(), "initial") === "smooth" ? "smooth" : "corner", local(state, point)));
    state.press = { at: point, start: pointer, dragging: false };
    state.trail = undefined;
    show(state);
  };

  return {
    down(pointer) {
      const plane = active?.plane ?? constructionPlane(pointer.state);
      const point = pointOn(pointer, plane);
      if (!point) return false;
      if (active) {
        // A click on the first knot closes the spline.
        const first = toScreen(pointer.camera, world(active, active.origin), pointer.size);
        if (active.knots.length >= 2 && first && first.distanceTo(pointer.point) <= CLOSE_PIXELS) {
          finish(true);
          return false;
        }
        place(active, point, pointer);
        return true;
      }
      const scene = context.session.scene();
      const id = nextNodeId(scene.nodes);
      const name = nextNodeName(scene.nodes, "Line");
      active = {
        gesture: context.session.gesture(`Create ${name}`, [id]), plane, origin: point, id, name,
        color: WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!, knots: [],
      };
      place(active, point, pointer);
      context.prompt(LINE_PROMPT);
      return true;
    },
    move(pointer) {
      const state = active;
      if (!state) return;
      const point = pointOn(pointer, state.plane);
      if (!point) return;
      const press = state.press;
      if (!press) {
        state.trail = point;
        return show(state);
      }
      if (!press.dragging && press.start.point.distanceTo(pointer.point) < DRAG_PIXELS) return;
      press.dragging = true;
      // The drag pulls the knot's out handle along it, the in handle opposite.
      const type = text(settings(), "drag") as KnotType;
      const knot = state.knots.at(-1)!;
      const pull = local(state, point), from = local(state, press.at);
      const handle: Vec3 = [tidy(pull[0] - from[0]), tidy(pull[1] - from[1]), 0];
      state.knots[state.knots.length - 1] = makeKnot(type === "bezier" || type === "smooth" ? type : "corner", knot.point, [-handle[0], -handle[1], 0], handle);
      show(state);
    },
    up() {
      if (active) active.press = undefined;
    },
    cancel() {
      if (!active) return false;
      finish(false);
      return true;
    },
    engaged: () => active !== undefined,
  };
}
