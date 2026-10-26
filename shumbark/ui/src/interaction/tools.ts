/**
 * Pointer tools for the viewports: Select (click or region), Select and Move, Rotate or Scale, and creating
 * objects. A tool works in world terms on a viewport pointer and changes the document only through the session.
 */
import { Matrix4, Vector3, type Vector2 } from "three";
import { addNode, cloneNodes, translateNodes } from "../document/edits";
import { editMesh } from "../document/editmesh";
import { nextNodeId, nextNodeName, tidy, WIRE_COLORS, type MeshNode, type PrimitiveNode, type Vec3 } from "../document/nodes";
import type { GridSettings, Scene } from "../document/scene";
import type { DocumentSession, Gesture } from "../document/session";
import { rotateNodes, scaleNodes, transformMatrix } from "../document/transforms";
import { selectedVertices, transformVertices, type SubLevel } from "../geometry/mesh/editing";
import type { PlaceKind } from "../document/lights";
import type { ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { viewRay, type ViewCamera } from "../viewports/camera";
import { sceneBounds } from "../viewports/extents";
import { pixelsPerUnit, type ViewDisplay, type ViewState } from "../viewports/views";
import {
  beginCreation, constructionPlane, creationResult, currentStep, isDegenerate, measure, nextStep, planePoint, rayHeight,
  snap, STEP_PROMPTS, type ConstructionPlane, type Creation, type Vec2,
} from "./creation";
import { pickables, pickIcon, pickRegion, pickSurfaceHit, pickWire, type Region } from "./picking";
import { pickSubObjects, regionSubObjects } from "./subobjects";

/** Pixels the pointer may wander before a press counts as a drag. */
export const DRAG_PIXELS = 3;
export const SELECT_PROMPT = "Click or drag to select objects.";

export type TransformMode = "move" | "rotate" | "scale";
/** Which view axes a move or a rotation follows: X, Y or Z alone, or the view's XY plane. */
export type Constraint = "x" | "y" | "z" | "xy";
export const TRANSFORM_PROMPTS: Readonly<Record<TransformMode, string>> = {
  move: "Drag an object to move the selection; Shift-drag moves a copy.",
  rotate: "Drag an object up or down to rotate the selection; Shift-drag rotates a copy.",
  scale: "Drag an object up or down to scale the selection; Shift-drag scales a copy.",
};
/** Degrees per pixel dragged when rotating, the angle snap step, and the scale rate per pixel. */
const ROTATE_RATE = 0.5;
export const ANGLE_SNAP = 5;
const SCALE_RATE = 0.01;
const VERBS: Readonly<Record<TransformMode, string>> = { move: "Move", rotate: "Rotate", scale: "Scale" };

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
  /** Transform a copy instead of the selection (Shift). */
  readonly clone: boolean;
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
  readonly angleSnapping: () => boolean;
  readonly constraint: () => Constraint;
  readonly grid: () => GridSettings;
  /** The Create panel's parameters for new objects of a kind. */
  readonly creationParams: (kind: PrimitiveKind | PlaceKind) => ParamValues;
  readonly prompt: (text: string) => void;
  /** Show or clear the selection rectangle. */
  readonly region: (region: { slot: number; region: Region } | undefined) => void;
  /** Told about each object the creation tool completes. */
  readonly created?: (id: string) => void;
  /** Sub-object editing of an editable mesh, while a level is chosen: tools then pick and transform its parts. */
  readonly subObject?: () => SubContext | undefined;
}

export interface SubContext {
  readonly node: MeshNode;
  readonly level: SubLevel;
  readonly items: ReadonlySet<number>;
  select(items: Iterable<number>): void;
}

const SUB_NOUNS: Readonly<Record<SubLevel, readonly [string, string]>> = {
  vertex: ["Vertex", "Vertices"], edge: ["Edge", "Edges"], polygon: ["Polygon", "Polygons"], element: ["Polygon", "Polygons"],
};
/** "Vertex" or "4 Vertices": how undo steps and prompts name sub-objects. */
export const subObjects = (level: SubLevel, count: number) => (count === 1 ? SUB_NOUNS[level][0] : `${count} ${SUB_NOUNS[level][1]}`);

export const ndc = (pointer: ViewportPointer) => ({ x: (pointer.point.x / pointer.size.x) * 2 - 1, y: 1 - (pointer.point.y / pointer.size.y) * 2 });
export const isOrtho = (pointer: ViewportPointer) => pointer.state.kind === "ortho";

/**
 * The object under the pointer: the first surface in shaded viewports, the nearest wire in wireframe ones.
 * Light and camera icons are lines everywhere; in a shaded viewport one wins when it lies in front of the surface.
 */
export function pickAt(session: DocumentSession, pointer: ViewportPointer): string | undefined {
  const items = pickables(session.scene());
  if (pointer.display.wireframe) return pickWire(items, pointer.camera, pointer.size, pointer.point);
  const ray = viewRay(pointer.camera, ndc(pointer));
  const icon = pickIcon(items, pointer.camera, pointer.size, pointer.point, ray);
  const surface = pickSurfaceHit(items, ray, isOrtho(pointer));
  return icon && (!surface || icon.t < surface.t) ? icon.id : surface?.id;
}

/** The selection after a click or region: replace it, add to it (a click toggles), or take away from it. */
export function combine<T>(current: readonly T[], hits: readonly T[], pointer: Pick<ViewportPointer, "add" | "subtract">, click: boolean): T[] {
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
      const sub = context.subObject?.();
      if (sub) {
        const hits = start.dragging
          ? regionSubObjects(sub.node, sub.level, pointer.camera, pointer.size, regionOf(start.pointer.point, pointer.point))
          : pickSubObjects(sub.node, sub.level, { ...start.pointer, ortho: isOrtho(start.pointer) });
        sub.select(combine([...sub.items], hits, start.pointer, !start.dragging));
        return;
      }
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

/**
 * Select and Move, Rotate or Scale: press on an object (the selection follows it) and drag. A move follows
 * the view's plane or one of its axes; a rotation turns about a view axis and scaling is uniform, both about
 * the object's pivot, or the selection's centre when several objects take part. Shift copies them first.
 */
export function transformTool(context: ToolContext, mode: TransformMode): PointerTool {
  const select = selectTool(context);
  let selecting = false;
  let drag: {
    readonly start: ViewportPointer;
    readonly plane: ConstructionPlane;
    readonly from: Vec2 | undefined;
    readonly fromHeight: number;
    /** The objects pressed on, and the ones that change: the same, or their copies. */
    readonly sources: readonly string[];
    readonly ids: readonly string[];
    readonly clone: boolean;
    readonly center: Vec3 | undefined;
    readonly gesture: Gesture;
    /** Sub-object editing: the mesh node, the vertices that move, and its matrix and inverse. */
    readonly sub?: { readonly id: string; readonly vertices: Uint32Array; readonly matrix: Matrix4; readonly inverse: Matrix4 };
    moving: boolean;
  } | undefined;

  const planeAt = (pointer: ViewportPointer, plane: ConstructionPlane) => {
    const point = planePoint(viewRay(pointer.camera, ndc(pointer)), plane, isOrtho(pointer));
    if (!point || !context.snapping()) return point;
    const spacing = context.grid().spacing;
    return [snap(point[0], spacing), snap(point[1], spacing)] as const;
  };
  // Looking straight along the normal, a height follows the pointer up the screen instead.
  const heightAt = (pointer: ViewportPointer, plane: ConstructionPlane, origin: Vec2, start: ViewportPointer) =>
    rayHeight(viewRay(pointer.camera, ndc(pointer)), plane, origin) ?? (start.point.y - pointer.point.y) / pixelsPerUnit(pointer.state, pointer.size.y);
  const moveOffset = (pointer: ViewportPointer): Vec3 | undefined => {
    const { plane, from, start, fromHeight } = drag!;
    if (!from) return undefined;
    const constraint = context.constraint();
    if (constraint === "z") {
      let height = heightAt(pointer, plane, from, start) - fromHeight;
      if (context.snapping()) height = snap(height, context.grid().spacing);
      return [plane.normal[0] * height, plane.normal[1] * height, plane.normal[2] * height];
    }
    const to = planeAt(pointer, plane);
    if (!to) return undefined;
    const du = constraint === "y" ? 0 : to[0] - from[0];
    const dv = constraint === "x" ? 0 : to[1] - from[1];
    return [plane.right[0] * du + plane.up[0] * dv, plane.right[1] * du + plane.up[1] * dv, plane.right[2] * du + plane.up[2] * dv];
  };

  /** Press on a sub-object: it joins (or becomes) the selection, and the selection's vertices follow the drag. */
  const downOnSub = (pointer: ViewportPointer, sub: SubContext): boolean => {
    const hits = pickSubObjects(sub.node, sub.level, { ...pointer, ortho: isOrtho(pointer) });
    if (hits.length === 0) {
      selecting = true;
      return select.down(pointer);
    }
    let items = sub.items;
    if (!hits.every((hit) => items.has(hit))) {
      items = new Set(pointer.add ? [...items, ...hits] : hits);
      sub.select(items);
    }
    const vertices = selectedVertices(sub.node.mesh, sub.level, items);
    if (vertices.length === 0) return false;
    const plane = constructionPlane(pointer.state);
    const from = planeAt(pointer, plane);
    if (mode === "move" && !from) return false;
    const matrix = transformMatrix(sub.node.transform);
    const sum = new Vector3();
    const point = new Vector3();
    for (const vertex of vertices) sum.add(point.fromArray(sub.node.mesh.positions, vertex * 3).applyMatrix4(matrix));
    const center = sum.divideScalar(vertices.length).toArray() as unknown as Vec3;
    drag = {
      start: pointer, plane, from, fromHeight: from ? heightAt(pointer, plane, from, pointer) : 0, sources: [], ids: [], clone: false, center,
      gesture: context.session.gesture(`${VERBS[mode]} ${subObjects(sub.level, sub.level === "vertex" ? vertices.length : items.size)}`),
      sub: { id: sub.node.id, vertices, matrix, inverse: matrix.clone().invert() }, moving: false,
    };
    return true;
  };

  return {
    down(pointer) {
      const { session } = context;
      const sub = context.subObject?.();
      if (sub) return downOnSub(pointer, sub);
      const hit = pickAt(session, pointer);
      if (!hit) {
        selecting = true;
        return select.down(pointer);
      }
      if (session.selection().includes(hit)) {
        // Ctrl-clicking a selected object takes it out of the selection instead of transforming it.
        if (pointer.add) { session.select(session.selection().filter((id) => id !== hit)); return false; }
      } else {
        session.select(pointer.add ? [...session.selection(), hit] : [hit]);
      }
      const plane = constructionPlane(pointer.state);
      const from = planeAt(pointer, plane);
      if (mode === "move" && !from) return false;
      const scene = session.scene();
      const sources = session.selection();
      const ids = pointer.clone ? cloneNodes(scene, sources).ids : sources;
      const bounds = sources.length > 1 ? sceneBounds(scene, new Set(sources)) : undefined;
      const center: Vec3 | undefined = bounds && [(bounds.min[0] + bounds.max[0]) / 2, (bounds.min[1] + bounds.max[1]) / 2, (bounds.min[2] + bounds.max[2]) / 2];
      const what = sources.length === 1 ? nameOf(session, sources[0]!) : `${sources.length} Objects`;
      drag = {
        start: pointer, plane, from, fromHeight: from ? heightAt(pointer, plane, from, pointer) : 0, sources, ids, clone: pointer.clone, center,
        gesture: session.gesture(`${pointer.clone ? "Clone" : VERBS[mode]} ${what}`, pointer.clone ? ids : undefined), moving: false,
      };
      return true;
    },
    move(pointer) {
      if (selecting) return select.move(pointer);
      if (!drag) return;
      // A press that hardly moves changes nothing, so Shift-clicking never leaves a stray copy.
      if (!drag.moving && drag.start.point.distanceTo(pointer.point) < DRAG_PIXELS) return;
      drag.moving = true;
      const { plane, sources, ids, clone, center, start, gesture, sub } = drag;
      const prepare = (base: Scene) => (clone ? cloneNodes(base, sources).scene : base);
      // Sub-objects take the same world-space change, carried into the object's own space.
      const onVertices = (world: Matrix4) => {
        const local = sub!.inverse.clone().multiply(world).multiply(sub!.matrix);
        return (base: Scene) => editMesh(base, sub!.id, (mesh) => transformVertices(mesh, sub!.vertices, local));
      };
      const aroundCenter = (change: Matrix4) => {
        const [x, y, z] = center ?? [0, 0, 0];
        return new Matrix4().makeTranslation(x, y, z).multiply(change).multiply(new Matrix4().makeTranslation(-x, -y, -z));
      };
      if (mode === "move") {
        const offset = moveOffset(pointer);
        if (!offset) return;
        gesture.update(sub ? onVertices(new Matrix4().makeTranslation(...offset)) : (base) => translateNodes(prepare(base), ids, offset));
        context.prompt(`Move X ${readout(offset[0])}  Y ${readout(offset[1])}  Z ${readout(offset[2])}`);
      } else if (mode === "rotate") {
        let degrees = (start.point.y - pointer.point.y) * ROTATE_RATE;
        if (context.angleSnapping()) degrees = Math.round(degrees / ANGLE_SNAP) * ANGLE_SNAP;
        const constraint = context.constraint();
        const axis = constraint === "x" ? plane.right : constraint === "y" ? plane.up : plane.normal;
        gesture.update(sub
          ? onVertices(aroundCenter(new Matrix4().makeRotationAxis(new Vector3(...axis), (degrees * Math.PI) / 180)))
          : (base) => rotateNodes(prepare(base), ids, axis, degrees, center));
        context.prompt(`Rotate ${readout(degrees)}° about ${constraint === "x" ? "X" : constraint === "y" ? "Y" : "Z"}`);
      } else {
        const factor = Math.exp((start.point.y - pointer.point.y) * SCALE_RATE);
        gesture.update(sub ? onVertices(aroundCenter(new Matrix4().makeScale(factor, factor, factor))) : (base) => scaleNodes(prepare(base), ids, factor, center));
        context.prompt(`Scale ${readout(factor * 100)}%`);
      }
    },
    up(pointer) {
      if (selecting) {
        selecting = false;
        return select.up(pointer);
      }
      if (!drag) return;
      drag.gesture.commit();
      drag = undefined;
      context.prompt(TRANSFORM_PROMPTS[mode]);
    },
    cancel() {
      if (selecting) {
        selecting = false;
        return select.cancel();
      }
      if (!drag) return false;
      drag.gesture.cancel();
      drag = undefined;
      context.prompt(TRANSFORM_PROMPTS[mode]);
      return true;
    },
    engaged: () => selecting || drag !== undefined,
  };
}

const readout = (value: number) => String(Number(tidy(value).toPrecision(6)));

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
        node: { type: "primitive", id, name, kind, color, hidden: false, frozen: false, modifiers: [], extraParams: {}, extra: {} },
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
