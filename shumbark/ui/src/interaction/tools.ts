/**
 * Pointer tools for the viewports: Select (click or region), Select and Move, and creating objects. A tool
 * works in world terms on a viewport pointer and changes the document only through the session.
 */
import type { Vector2 } from "three";
import { addNode, translateNodes } from "../document/edits";
import { nextNodeId, nextNodeName, WIRE_COLORS, type PrimitiveNode } from "../document/nodes";
import type { GridSettings } from "../document/scene";
import type { DocumentSession, Gesture } from "../document/session";
import type { ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { viewRay, type ViewCamera } from "../viewports/camera";
import { pixelsPerUnit, type ViewDisplay, type ViewState } from "../viewports/views";
import {
  beginCreation, constructionPlane, creationResult, currentStep, isDegenerate, measure, nextStep, planePoint, rayHeight,
  snap, STEP_PROMPTS, type ConstructionPlane, type Creation, type Vec2,
} from "./creation";
import { pickables, pickRegion, pickSurface, pickWire, type Region } from "./picking";

/** Pixels the pointer may wander before a press counts as a drag. */
export const DRAG_PIXELS = 3;
export const SELECT_PROMPT = "Click or drag to select objects.";
export const MOVE_PROMPT = "Click and drag to select and move objects.";

export interface ViewportPointer {
  readonly slot: number;
  readonly state: ViewState;
  readonly display: ViewDisplay;
  readonly camera: ViewCamera;
  /** The viewport's size and the pointer inside it, in CSS pixels from its top-left corner. */
  readonly size: Vector2;
  readonly point: Vector2;
  /** Add to the selection (Ctrl, or Command on a Mac); also keeps a base square while creating. */
  readonly add: boolean;
  /** Take away from the selection (Alt). */
  readonly subtract: boolean;
}

export interface PointerTool {
  /** A primary-button press; true when the tool follows this press until the button is released. */
  down(pointer: ViewportPointer): boolean;
  move(pointer: ViewportPointer): void;
  up(pointer: ViewportPointer): void;
  /** Right-click or Escape: drop what is in progress, saying whether anything was. */
  cancel(): boolean;
  /** Whether the tool wants every pointer move in its viewport, also with no button held (later creation steps). */
  engaged(): boolean;
}

export interface ToolContext {
  readonly session: DocumentSession;
  readonly snapping: () => boolean;
  readonly grid: () => GridSettings;
  /** The Create panel's parameters for new objects of a kind. */
  readonly creationParams: (kind: PrimitiveKind) => ParamValues;
  readonly prompt: (text: string) => void;
  /** Show or clear the selection rectangle. */
  readonly region: (region: { slot: number; region: Region } | undefined) => void;
  /** Told about each object the creation tool completes. */
  readonly created?: (id: string) => void;
}

const ndc = (pointer: ViewportPointer) => ({ x: (pointer.point.x / pointer.size.x) * 2 - 1, y: 1 - (pointer.point.y / pointer.size.y) * 2 });
const isOrtho = (pointer: ViewportPointer) => pointer.state.kind === "ortho";

/** The object under the pointer: the first surface in shaded viewports, the nearest wire in wireframe ones. */
export function pickAt(session: DocumentSession, pointer: ViewportPointer): string | undefined {
  const items = pickables(session.scene());
  if (pointer.display.wireframe) return pickWire(items, pointer.camera, pointer.size, pointer.point);
  return pickSurface(items, viewRay(pointer.camera, ndc(pointer)), isOrtho(pointer));
}

/** The selection after a click or region: replace it, add to it (a click toggles), or take away from it. */
export function combine(current: readonly string[], hits: readonly string[], pointer: Pick<ViewportPointer, "add" | "subtract">, click: boolean): string[] {
  if (pointer.subtract) return current.filter((id) => !hits.includes(id));
  if (!pointer.add) return [...hits];
  if (click) return hits.reduce((ids, id) => (ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id]), [...current]);
  return [...current, ...hits.filter((id) => !current.includes(id))];
}

export function selectTool(context: ToolContext): PointerTool {
  let press: { pointer: ViewportPointer; dragging: boolean } | undefined;
  const regionOf = (from: Vector2, to: Vector2): Region => ({ x0: from.x, y0: from.y, x1: to.x, y1: to.y });
  return {
    down(pointer) {
      press = { pointer, dragging: false };
      return true;
    },
    move(pointer) {
      if (!press) return;
      if (!press.dragging && press.pointer.point.distanceTo(pointer.point) < DRAG_PIXELS) return;
      press.dragging = true;
      context.region({ slot: press.pointer.slot, region: regionOf(press.pointer.point, pointer.point) });
    },
    up(pointer) {
      const start = press;
      press = undefined;
      if (!start) return;
      context.region(undefined);
      const { session } = context;
      if (start.dragging) {
        const hits = pickRegion(pickables(session.scene()), pointer.camera, pointer.size, regionOf(start.pointer.point, pointer.point));
        session.select(combine(session.selection(), hits, start.pointer, false));
      } else {
        const hit = pickAt(session, start.pointer);
        session.select(combine(session.selection(), hit ? [hit] : [], start.pointer, true));
      }
    },
    cancel() {
      if (!press) return false;
      press = undefined;
      context.region(undefined);
      return true;
    },
    engaged: () => press !== undefined,
  };
}

/** Select and Move: drag a picked object (and the rest of the selection) on the view's construction plane. */
export function moveTool(context: ToolContext): PointerTool {
  const select = selectTool(context);
  let selecting = false;
  let drag: { plane: ConstructionPlane; from: Vec2; ids: readonly string[]; gesture: Gesture } | undefined;
  const planeAt = (pointer: ViewportPointer, plane: ConstructionPlane) => {
    const point = planePoint(viewRay(pointer.camera, ndc(pointer)), plane, isOrtho(pointer));
    if (!point || !context.snapping()) return point;
    const spacing = context.grid().spacing;
    return [snap(point[0], spacing), snap(point[1], spacing)] as const;
  };
  return {
    down(pointer) {
      const { session } = context;
      const hit = pickAt(session, pointer);
      if (!hit) {
        selecting = true;
        return select.down(pointer);
      }
      if (session.selection().includes(hit)) {
        // Ctrl-clicking a selected object takes it out of the selection instead of moving it.
        if (pointer.add) { session.select(session.selection().filter((id) => id !== hit)); return false; }
      } else {
        session.select(pointer.add ? [...session.selection(), hit] : [hit]);
      }
      const plane = constructionPlane(pointer.state);
      const from = planeAt(pointer, plane);
      if (!from) return false;
      const ids = session.selection();
      drag = { plane, from, ids, gesture: session.gesture(ids.length === 1 ? `Move ${nameOf(session, ids[0]!)}` : `Move ${ids.length} Objects`) };
      context.prompt("Drag to move the selection; right-click to cancel.");
      return true;
    },
    move(pointer) {
      if (selecting) return select.move(pointer);
      if (!drag) return;
      const to = planeAt(pointer, drag.plane);
      if (!to) return;
      const { plane, from, ids } = drag;
      const du = to[0] - from[0], dv = to[1] - from[1];
      const offset = [0, 1, 2].map((axis) => plane.right[axis]! * du + plane.up[axis]! * dv) as [number, number, number];
      drag.gesture.update((base) => translateNodes(base, ids, offset));
    },
    up(pointer) {
      if (selecting) {
        selecting = false;
        return select.up(pointer);
      }
      if (!drag) return;
      drag.gesture.commit();
      drag = undefined;
      context.prompt(MOVE_PROMPT);
    },
    cancel() {
      if (selecting) {
        selecting = false;
        return select.cancel();
      }
      if (!drag) return false;
      drag.gesture.cancel();
      drag = undefined;
      context.prompt(MOVE_PROMPT);
      return true;
    },
    engaged: () => selecting || drag !== undefined,
  };
}

/** Creating objects of one kind: drag the first measurement, then click once per further step. */
export function createTool(context: ToolContext, kind: PrimitiveKind): PointerTool {
  let active: {
    creation: Creation;
    readonly gesture: Gesture;
    readonly node: Omit<PrimitiveNode, "params" | "transform">;
    /** Where the current step began, on the plane and on screen, for measuring heights. */
    from: Vec2;
    fromY: number;
    last: Vec2;
  } | undefined;

  const read = (pointer: ViewportPointer) => {
    const state = active!;
    const { plane } = state.creation;
    const ray = viewRay(pointer.camera, ndc(pointer));
    let point = planePoint(ray, plane, isOrtho(pointer)) ?? state.last;
    // Looking straight along the normal (Top view building on the ground) the height follows the pointer up the screen.
    let height = rayHeight(ray, plane, state.from) ?? (state.fromY - pointer.point.y) / pixelsPerUnit(pointer.state, pointer.size.y);
    if (context.snapping()) {
      const spacing = context.grid().spacing;
      point = [snap(point[0], spacing), snap(point[1], spacing)];
      height = snap(height, spacing);
    }
    state.last = point;
    return { point, height, square: pointer.add };
  };
  const show = () => {
    const state = active!;
    const { params, transform } = creationResult(state.creation, context.creationParams(kind));
    const node: PrimitiveNode = { ...state.node, params, transform };
    state.gesture.update((base) => addNode(base, node));
  };
  const advance = (pointer: ViewportPointer) => {
    const state = active!;
    const next = nextStep(state.creation);
    if (!next) {
      state.gesture.commit();
      active = undefined;
      context.created?.(state.node.id);
      context.prompt(`Created ${state.node.name}. Drag to create another ${PRIMITIVES[kind].label}.`);
      return;
    }
    state.creation = next;
    state.from = state.last;
    state.fromY = pointer.point.y;
    context.prompt(STEP_PROMPTS[currentStep(next)]);
  };

  return {
    down(pointer) {
      if (active) {
        // A click completes a following step.
        active.creation = measure(active.creation, read(pointer));
        show();
        advance(pointer);
        return false;
      }
      const plane = constructionPlane(pointer.state);
      const anchor = planePoint(viewRay(pointer.camera, ndc(pointer)), plane, isOrtho(pointer));
      if (!anchor) return false;
      const spacing = context.grid().spacing;
      const start: Vec2 = context.snapping() ? [snap(anchor[0], spacing), snap(anchor[1], spacing)] : anchor;
      const scene = context.session.scene();
      const id = nextNodeId(scene.nodes);
      const name = nextNodeName(scene.nodes, PRIMITIVES[kind].prefix);
      const color = WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!;
      active = {
        creation: beginCreation(kind, plane, start),
        gesture: context.session.gesture(`Create ${name}`, [id]),
        node: { type: "primitive", id, name, kind, color, hidden: false, frozen: false, extraParams: {}, extra: {} },
        from: start, fromY: pointer.point.y, last: start,
      };
      context.prompt(STEP_PROMPTS[currentStep(active.creation)]);
      return true;
    },
    move(pointer) {
      if (!active) return;
      active.creation = measure(active.creation, read(pointer));
      show();
    },
    up(pointer) {
      // Only the release that ends the first drag matters; later steps end with a click.
      if (!active || active.creation.step !== 0) return;
      active.creation = measure(active.creation, read(pointer));
      if (isDegenerate(active.creation)) {
        active.gesture.cancel();
        active = undefined;
        context.prompt(`Drag to create a ${PRIMITIVES[kind].label}.`);
        return;
      }
      show();
      advance(pointer);
    },
    cancel() {
      if (!active) return false;
      active.gesture.cancel();
      active = undefined;
      context.prompt(`Drag to create a ${PRIMITIVES[kind].label}.`);
      return true;
    },
    engaged: () => active !== undefined,
  };
}

function nameOf(session: DocumentSession, id: string): string {
  return session.scene().nodes.find((node) => node.id === id)?.name ?? "Object";
}
