/**
 * Pointer tools for the viewports: Select (click or region), Select and Move, Rotate or Scale, and creating
 * objects. A tool works in world terms on a viewport pointer and changes the document only through the session.
 */
import { Matrix4, Vector3, type Ray, type Vector2 } from "three";
import { addNode, cloneNodes, type CloneMode } from "../document/edits";
import { editMesh, editSpline } from "../document/editmesh";
import { nextNodeId, nextNodeName, tidy, WIRE_COLORS, type MeshNode, type PrimitiveNode, type ShapeNode, type SplineNode, type Vec3 } from "../document/nodes";
import type { GridSettings, Scene } from "../document/scene";
import type { DocumentSession, Gesture } from "../app/session";
import { selectionUnits, unitOf } from "../hierarchy/groups";
import { ikChain, solveIk } from "../hierarchy/ik";
import { worldMatrix } from "../hierarchy/links";
import { rotateNodes, scaleNodes, translateNodes } from "../hierarchy/moves";
import { moveObjects, movePivots, rotateObjects, rotatePivots, scaleObjects } from "../hierarchy/pivots";
import { selectedVertices, transformVertices, type SubLevel } from "../geometry/mesh/editing";
import type { BONE_KIND, PlaceKind } from "../document/lights";
import type { ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { moveHandle, selectedKnots, transformKnots, type SplineLevel } from "../geometry/shapes/editing";
import { isShapeKind, SHAPES, type LINE_KIND, type ShapeKind } from "../geometry/shapes/parametric";
import { locateKnot } from "../geometry/shapes/spline";
import { viewRay, type ViewCamera } from "../viewports/camera";
import { sceneBounds } from "../viewports/extents";
import type { GizmoState } from "../viewports/gizmo";
import { pixelsPerUnit, type ViewDisplay, type ViewState } from "../viewports/views";
import {
  beginCreation, constructionPlane, creationResult, currentStep, dragLabel, isDegenerate, measure, nextStep, planePoint, rayHeight,
  snap, STEP_PROMPTS, type Creation, type DragKind, type Vec2,
} from "./creation";
import {
  AXIS_LABELS, CONSTRAINT_AXES, constrainedOffset, frameAxis, ROTATION_AXIS, snapOffset, type Constraint, type Frame,
} from "./constraints";
import { gizmoHandleAt } from "./gizmo";
import { pickables, pickIcon, pickRegion, pickSurfaceHit, pickWire, type Region } from "./picking";
import { handleAt, pickSplineItems, regionSplineItems, type HandleHit } from "./splines";
import { pickSubObjects, regionSubObjects } from "./subobjects";

/** Pixels the pointer may wander before a press counts as a drag. */
export const DRAG_PIXELS = 3;
export const SELECT_PROMPT = "Click or drag to select objects.";

export type TransformMode = "move" | "rotate" | "scale";
export type { Constraint } from "./constraints";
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

/**
 * What Move, Rotate and Scale change, as the Hierarchy panel's Adjust Pivot sets it: the objects, only their
 * pivots (geometry and children stay), or only their geometry (pivots and children stay).
 */
export type PivotMode = "objects" | "pivot" | "geometry";
export const PIVOT_PROMPTS: Readonly<Record<Exclude<PivotMode, "objects">, Readonly<Record<TransformMode, string>>>> = {
  pivot: {
    move: "Drag the pivot to move it; the object and what hangs from it stay.",
    rotate: "Drag up or down to turn the pivot; the object and what hangs from it stay.",
    scale: "A pivot cannot be scaled; choose Move or Rotate, or turn Affect Pivot Only off.",
  },
  geometry: {
    move: "Drag to move the object against its pivot; the pivot and what hangs from it stay.",
    rotate: "Drag up or down to turn the object about its pivot; the pivot stays.",
    scale: "Drag up or down to scale the object about its pivot; the pivot stays.",
  },
};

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
  /** Take away from the selection (Ctrl or Command with Shift). */
  readonly subtract: boolean;
  /** Transform a copy instead of the selection (Shift). */
  readonly clone: boolean;
}

/**
 * What the modifier keys of a press do to the selection. Alt belongs to viewport navigation (Alt-drags orbit, pan
 * and zoom, as in Maya), so taking away from the selection is Ctrl (Command) with Shift; Ctrl alone adds, and a
 * Ctrl-click on a selected object takes that one out.
 */
export function selectionKeys(press: { ctrlKey: boolean; metaKey: boolean; shiftKey: boolean }): Pick<ViewportPointer, "add" | "subtract" | "clone"> {
  const command = press.ctrlKey || press.metaKey;
  return { add: command && !press.shiftKey, subtract: command && press.shiftKey, clone: press.shiftKey && !command };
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

/** What a press does while nothing may change: the viewports still navigate. */
export const IDLE_TOOL: PointerTool = { down: () => false, move: () => undefined, up: () => undefined, cancel: () => false, engaged: () => false };

export interface ToolContext {
  readonly session: DocumentSession;
  readonly snapping: () => boolean;
  readonly angleSnapping: () => boolean;
  readonly constraint: () => Constraint;
  readonly grid: () => GridSettings;
  /** The Create panel's parameters for new objects of a kind. */
  readonly creationParams: (kind: PrimitiveKind | PlaceKind | ShapeKind | typeof LINE_KIND | typeof BONE_KIND) => ParamValues;
  readonly prompt: (text: string) => void;
  /** Show or clear the selection rectangle, or with `line` the line Select and Link draws from corner to corner. */
  readonly region: (region: { slot: number; region: Region; line?: boolean } | undefined) => void;
  /** Told about each object the creation tool completes. */
  readonly created?: (id: string) => void;
  /** Sub-object editing of an editable mesh, while a level is chosen: tools then pick and transform its parts. */
  readonly subObject?: () => SubContext | undefined;
  /** The transform gizmo on screen, whose handles a press may grab. */
  readonly gizmo?: () => GizmoState | undefined;
  /** Grabbing a gizmo handle makes its axis or plane the constraint. */
  readonly setConstraint?: (constraint: Constraint) => void;
  /** Whether transforms change the objects, only their pivots, or only their geometry. */
  readonly pivotMode?: () => PivotMode;
  /** Interactive IK: whether Move drags the end of a chain, its joints turning after it, instead of moving the object. */
  readonly ik?: () => boolean;
  /** Asks how a Shift-drag's clones are made, and how many; without it they are copies, one set of them. */
  readonly cloneOptions?: (request: CloneRequest) => void;
}

/** What Clone Options answers: `finish` with how to make the clones (and how many), or `cancel` to drop them. */
export interface CloneRequest {
  /** Whether a number of copies can be asked for: a drag sets each a step further than the one before. */
  readonly copies: boolean;
  finish(mode: CloneMode, count: number): void;
  cancel(): void;
}

export interface MeshSubContext {
  readonly kind?: "mesh";
  readonly node: MeshNode;
  /** Where the mesh stands in the world: its parents and its pivot offset included. */
  readonly matrix: Matrix4;
  readonly level: SubLevel;
  readonly items: ReadonlySet<number>;
  select(items: Iterable<number>): void;
}
/** Sub-object editing of an editable spline: vertices and segments by knot number, splines by index. */
export interface SplineSubContext {
  readonly kind: "spline";
  readonly node: SplineNode;
  readonly matrix: Matrix4;
  readonly level: SplineLevel;
  readonly items: ReadonlySet<number>;
  select(items: Iterable<number>): void;
}
/** An FFD's control points, picked and moved as the vertices of a mesh of points standing where its lattice puts them. */
export interface LatticeSubContext {
  readonly kind: "lattice";
  readonly node: MeshNode;
  readonly matrix: Matrix4;
  readonly level: "point";
  readonly items: ReadonlySet<number>;
  select(items: Iterable<number>): void;
  /** The scene with control points `indices` transformed by `local`, in the object's own space. */
  transform(scene: Scene, indices: readonly number[], local: Matrix4): Scene;
}
export type SubContext = MeshSubContext | SplineSubContext | LatticeSubContext;

const SUB_NOUNS: Readonly<Record<SubLevel | SplineLevel | "point", readonly [string, string]>> = {
  vertex: ["Vertex", "Vertices"], edge: ["Edge", "Edges"], polygon: ["Polygon", "Polygons"], element: ["Polygon", "Polygons"],
  segment: ["Segment", "Segments"], spline: ["Spline", "Splines"], point: ["Control Point", "Control Points"],
};
/** "Vertex" or "4 Vertices": how undo steps and prompts name sub-objects. */
export const subObjects = (level: SubLevel | SplineLevel | "point", count: number) => (count === 1 ? SUB_NOUNS[level][0] : `${count} ${SUB_NOUNS[level][1]}`);

/** What a click at the pointer names among the sub-objects being edited, or what a region takes in. */
export function subObjectHits(sub: SubContext, pointer: ViewportPointer, region?: Region): number[] {
  const ortho = isOrtho(pointer);
  if (sub.kind === "spline") {
    return region ? regionSplineItems(sub.node, sub.level, pointer.camera, pointer.size, region, sub.matrix) : pickSplineItems(sub.node, sub.level, { ...pointer, ortho }, sub.matrix);
  }
  const level = sub.kind === "lattice" ? "vertex" : sub.level;
  return region ? regionSubObjects(sub.node, level, pointer.camera, pointer.size, region, sub.matrix) : pickSubObjects(sub.node, level, { ...pointer, ortho }, sub.matrix);
}

/** The points the selected sub-objects move, in the object's own space: mesh vertices, or spline knots. */
export function subObjectPoints(sub: SubContext, items: ReadonlySet<number> = sub.items): { indices: readonly number[]; points: Vector3[] } {
  if (sub.kind === "spline") {
    const knots = selectedKnots(sub.node.shape, sub.level, items);
    return { indices: knots, points: knots.flatMap((knot) => { const at = locateKnot(sub.node.shape, knot); return at ? [new Vector3(...sub.node.shape.splines[at.spline]!.knots[at.knot]!.point)] : []; }) };
  }
  const vertices = selectedVertices(sub.node.mesh, sub.kind === "lattice" ? "vertex" : sub.level, items);
  return { indices: [...vertices], points: [...vertices].map((vertex) => new Vector3().fromArray(sub.node.mesh.positions, vertex * 3)) };
}

export const ndc = (pointer: ViewportPointer) => ({ x: (pointer.point.x / pointer.size.x) * 2 - 1, y: 1 - (pointer.point.y / pointer.size.y) * 2 });
export const isOrtho = (pointer: ViewportPointer) => pointer.state.kind === "ortho";

/**
 * What a click on the object under the pointer selects: the object, or the closed group it is in. The object is
 * the first surface in shaded viewports, the nearest wire in wireframe ones. Icons and open groups' boxes are
 * lines everywhere; in a shaded viewport one wins when it lies in front of the surface.
 */
export function pickAt(session: DocumentSession, pointer: ViewportPointer): string | undefined {
  const scene = session.scene();
  const items = pickables(scene);
  let hit: string | undefined;
  if (pointer.display.wireframe) hit = pickWire(items, pointer.camera, pointer.size, pointer.point);
  else {
    const ray = viewRay(pointer.camera, ndc(pointer));
    const icon = pickIcon(items, pointer.camera, pointer.size, pointer.point, ray);
    const surface = pickSurfaceHit(items, ray, isOrtho(pointer));
    hit = icon && (!surface || icon.t < surface.t) ? icon.id : surface?.id;
  }
  return hit === undefined ? undefined : unitOf(scene, hit);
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
        const hits = start.dragging ? subObjectHits(sub, pointer, regionOf(start.pointer.point, pointer.point)) : subObjectHits(sub, start.pointer);
        sub.select(combine([...sub.items], hits, start.pointer, !start.dragging));
        return;
      }
      const { session } = context;
      const scene = session.scene();
      // A closed group comes and goes as one, so the selection is combined as the groups and objects it is made of.
      const current = selectionUnits(scene, session.selection());
      if (start.dragging) {
        const hits = selectionUnits(scene, pickRegion(pickables(scene), pointer.camera, pointer.size, regionOf(start.pointer.point, pointer.point)));
        session.select(combine(current, hits, start.pointer, false));
      } else {
        const hit = pickAt(session, start.pointer);
        session.select(combine(current, hit ? [hit] : [], start.pointer, true));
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
 * Select and Move, Rotate or Scale: press on an object (the selection follows it), or on a handle of the
 * transform gizmo, and drag. A move follows one of the view's axes or planes through the transform centre; a
 * rotation turns about a view axis and scaling is uniform, both about the object's pivot, or the selection's
 * centre when several objects take part. A gizmo handle sets the constraint; Shift copies the objects first.
 */
export function transformTool(context: ToolContext, mode: TransformMode): PointerTool {
  const select = selectTool(context);
  let selecting = false;
  let drag: {
    readonly start: ViewportPointer;
    readonly frame: Frame;
    readonly ray: Ray;
    readonly constraint: Constraint;
    /** Where the move's line or plane passes: the pivot, or the middle of what moves. */
    readonly anchor: Vec3;
    /** The objects pressed on, and the ones that change: the same, or their copies. */
    readonly sources: readonly string[];
    readonly ids: readonly string[];
    readonly clone: boolean;
    readonly center: Vec3 | undefined;
    readonly pivots?: PivotMode;
    readonly gesture: Gesture;
    /** Sub-object editing: the node, the vertices, knots or control points that move, and its matrix and inverse. */
    readonly sub?: {
      readonly id: string; readonly spline: boolean; readonly vertices: readonly number[]; readonly matrix: Matrix4; readonly inverse: Matrix4;
      readonly lattice?: LatticeSubContext["transform"];
    };
    /** A spline knot's handle pulled out: where its end began in the world. */
    readonly handle?: HandleHit & { readonly from: Vector3 };
    moving: boolean;
    /** The drag's change to the objects among `ids`, taken `times` over, for each further set of clones. */
    repeat?: (scene: Scene, ids: readonly string[], times: number) => Scene;
    /** Interactive IK: the chain's end being dragged, and where its pivot stood. */
    readonly ik?: { readonly id: string; readonly from: Vec3 };
  } | undefined;

  const moveOffset = (pointer: ViewportPointer): Vec3 => {
    const { frame, ray, constraint, anchor, start } = drag!;
    let offset = constrainedOffset(constraint, frame, anchor, ray, viewRay(pointer.camera, ndc(pointer)), isOrtho(pointer));
    if (!offset) {
      // The one allowed axis points at the viewer: it follows the pointer up the screen instead.
      offset = new Vector3(...frameAxis(frame, CONSTRAINT_AXES[constraint][0]!)).multiplyScalar((start.point.y - pointer.point.y) / pixelsPerUnit(pointer.state, pointer.size.y));
    }
    if (context.snapping()) offset = snapOffset(offset, frame, constraint, context.grid().spacing);
    return [offset.x, offset.y, offset.z];
  };

  /** Starts transforming the selected sub-objects. */
  const startSub = (pointer: ViewportPointer, sub: SubContext, items: ReadonlySet<number>, constraint: Constraint): boolean => {
    const { indices, points } = subObjectPoints(sub, items);
    if (indices.length === 0) return false;
    const matrix = sub.matrix.clone();
    const sum = new Vector3();
    for (const point of points) sum.add(point.applyMatrix4(matrix));
    const center = sum.divideScalar(points.length).toArray() as unknown as Vec3;
    drag = {
      start: pointer, frame: constructionPlane(pointer.state), ray: viewRay(pointer.camera, ndc(pointer)), constraint, anchor: center,
      sources: [], ids: [], clone: false, center,
      gesture: context.session.gesture(`${VERBS[mode]} ${subObjects(sub.level, sub.level === "vertex" ? indices.length : items.size)}`),
      sub: { id: sub.node.id, spline: sub.kind === "spline", vertices: indices, matrix, inverse: matrix.clone().invert(), ...(sub.kind === "lattice" ? { lattice: sub.transform } : {}) },
      moving: false,
    };
    return true;
  };

  /** Starts pulling a spline knot's handle about, in the view's constraint plane. */
  const startHandle = (pointer: ViewportPointer, sub: SplineSubContext, hit: HandleHit): boolean => {
    const at = locateKnot(sub.node.shape, hit.knot);
    if (!at) return false;
    const knot = sub.node.shape.splines[at.spline]!.knots[at.knot]!;
    const from = new Vector3(...knot.point).add(new Vector3(...knot[hit.side])).applyMatrix4(sub.matrix);
    const anchor = from.toArray() as unknown as Vec3;
    drag = {
      start: pointer, frame: constructionPlane(pointer.state), ray: viewRay(pointer.camera, ndc(pointer)), constraint: context.constraint(), anchor,
      sources: [], ids: [], clone: false, center: anchor, gesture: context.session.gesture("Move Vertex Handle"),
      sub: { id: sub.node.id, spline: true, vertices: [], matrix: sub.matrix.clone(), inverse: sub.matrix.clone().invert() },
      handle: { ...hit, from }, moving: false,
    };
    return true;
  };

  /** Starts transforming the selected objects, copies of them, or only their pivots or geometry. */
  const startObjects = (pointer: ViewportPointer, constraint: Constraint): boolean => {
    const { session } = context;
    const scene = session.scene();
    const sources = session.selection();
    if (sources.length === 0) return false;
    const pivots = context.pivotMode?.() ?? "objects";
    if (pivots === "pivot" && mode === "scale") { context.prompt(PIVOT_PROMPTS.pivot.scale); return false; }
    const clone = pointer.clone && pivots === "objects";
    const ids = clone ? cloneNodes(scene, sources).ids : sources;
    const units = selectionUnits(scene, sources);
    // Several objects turn and scale about their middle; one (a closed group counts as one) about its pivot.
    const bounds = units.length > 1 && pivots === "objects" ? sceneBounds(scene, new Set(sources)) : undefined;
    const center: Vec3 | undefined = bounds && [(bounds.min[0] + bounds.max[0]) / 2, (bounds.min[1] + bounds.max[1]) / 2, (bounds.min[2] + bounds.max[2]) / 2];
    const pivot = new Vector3().setFromMatrixPosition(worldMatrix(scene, units[0]!));
    const anchor: Vec3 = center ?? [pivot.x, pivot.y, pivot.z];
    const what = units.length === 1 ? nameOf(session, units[0]!) : `${units.length} Objects`;
    // With IK on, moving one object that ends a chain turns the chain instead.
    const ik = mode === "move" && pivots === "objects" && !clone && context.ik?.() && units.length === 1 && ikChain(scene, units[0]!).length > 0
      ? { id: units[0]!, from: [pivot.x, pivot.y, pivot.z] as Vec3 } : undefined;
    const label = pivots === "pivot" ? `${VERBS[mode]} Pivot of ${what}` : pivots === "geometry" ? `${VERBS[mode]} ${what} (Object Only)` : `${clone ? "Clone" : VERBS[mode]} ${what}`;
    drag = {
      start: pointer, frame: constructionPlane(pointer.state), ray: viewRay(pointer.camera, ndc(pointer)), constraint, anchor,
      sources, ids: pivots === "objects" ? ids : units, clone, center, pivots, ...(ik ? { ik } : {}),
      // A pivot holds at every frame, so moving one never keys.
      gesture: session.gesture(label, clone ? ids : undefined, pivots === "objects" ? undefined : { autoKey: false }), moving: false,
    };
    return true;
  };

  /** Press on a sub-object: it joins (or becomes) the selection, and the selection's vertices follow the drag. */
  const downOnSub = (pointer: ViewportPointer, sub: SubContext): boolean => {
    // A selected Bezier knot's handle takes the press first, when moving.
    const grabbed = sub.kind === "spline" && sub.level === "vertex" && mode === "move" ? handleAt(sub.node, sub.items, { ...pointer, ortho: isOrtho(pointer) }, sub.matrix) : undefined;
    if (grabbed && sub.kind === "spline") return startHandle(pointer, sub, grabbed);
    const hits = subObjectHits(sub, pointer);
    if (hits.length === 0) {
      selecting = true;
      return select.down(pointer);
    }
    let items = sub.items;
    if (pointer.subtract) {
      sub.select(new Set([...items].filter((item) => !hits.includes(item))));
      return false;
    }
    if (!hits.every((hit) => items.has(hit))) {
      items = new Set(pointer.add ? [...items, ...hits] : hits);
      sub.select(items);
    }
    return startSub(pointer, sub, items, context.constraint());
  };

  return {
    down(pointer) {
      const { session } = context;
      const sub = context.subObject?.();
      // A gizmo handle takes the press first, whatever lies under it, and sets the constraint.
      const gizmo = context.gizmo?.();
      const handle = gizmo ? gizmoHandleAt(gizmo, pointer) : undefined;
      if (handle) {
        const constraint = handle === "uniform" ? context.constraint() : handle;
        if (handle !== "uniform") context.setConstraint?.(handle);
        return sub ? startSub(pointer, sub, sub.items, constraint) : startObjects(pointer, constraint);
      }
      if (sub) return downOnSub(pointer, sub);
      const hit = pickAt(session, pointer);
      if (!hit) {
        selecting = true;
        return select.down(pointer);
      }
      if (session.selection().includes(hit)) {
        // Ctrl-clicking a selected object (or group) takes it out of the selection instead of transforming it.
        if (pointer.add || pointer.subtract) { session.select(selectionUnits(session.scene(), session.selection()).filter((id) => id !== hit)); return false; }
      } else {
        // Taking away what is not selected changes nothing.
        if (pointer.subtract) return false;
        session.select(pointer.add ? [...session.selection(), hit] : [hit]);
      }
      return startObjects(pointer, context.constraint());
    },
    move(pointer) {
      if (selecting) return select.move(pointer);
      if (!drag) return;
      // A press that hardly moves changes nothing, so Shift-clicking never leaves a stray copy.
      if (!drag.moving && drag.start.point.distanceTo(pointer.point) < DRAG_PIXELS) return;
      drag.moving = true;
      const { frame, constraint, sources, ids, clone, center, start, gesture, sub, handle } = drag;
      const pivots = drag.pivots ?? "objects";
      const prepare = (base: Scene) => (clone ? cloneNodes(base, sources).scene : base);
      // Sub-objects take the same world-space change, carried into the object's own space.
      const onVertices = (world: Matrix4) => {
        const local = sub!.inverse.clone().multiply(world).multiply(sub!.matrix);
        const { lattice } = sub!;
        if (lattice) return (base: Scene) => lattice(base, sub!.vertices, local);
        return sub!.spline ? (base: Scene) => editSpline(base, sub!.id, (shape) => transformKnots(shape, sub!.vertices, local))
          : (base: Scene) => editMesh(base, sub!.id, (mesh) => transformVertices(mesh, Uint32Array.from(sub!.vertices), local));
      };
      if (handle && sub) {
        const offset = moveOffset(pointer);
        const end = handle.from.clone().add(new Vector3(...offset)).applyMatrix4(sub.inverse);
        gesture.update((base) => editSpline(base, sub.id, (shape) => {
          const at = locateKnot(shape, handle.knot);
          const point = at && shape.splines[at.spline]!.knots[at.knot]!.point;
          return point ? moveHandle(shape, handle.knot, handle.side, [end.x - point[0], end.y - point[1], end.z - point[2]]) : shape;
        }));
        context.prompt(`Handle X ${readout(offset[0])}  Y ${readout(offset[1])}  Z ${readout(offset[2])}`);
        return;
      }
      const aroundCenter = (change: Matrix4) => {
        const [x, y, z] = center ?? [0, 0, 0];
        return new Matrix4().makeTranslation(x, y, z).multiply(change).multiply(new Matrix4().makeTranslation(-x, -y, -z));
      };
      if (mode === "move" && drag.ik) {
        const offset = moveOffset(pointer), { id, from } = drag.ik;
        gesture.update((base) => solveIk(base, id, [from[0] + offset[0], from[1] + offset[1], from[2] + offset[2]]));
        context.prompt(`IK: X ${readout(offset[0])}  Y ${readout(offset[1])}  Z ${readout(offset[2])}`);
      } else if (mode === "move") {
        const offset = moveOffset(pointer);
        const move = pivots === "pivot" ? movePivots : pivots === "geometry" ? moveObjects : translateNodes;
        drag.repeat = (scene, copies, times) => translateNodes(scene, copies, offset.map((value) => value * times) as unknown as Vec3);
        gesture.update(sub ? onVertices(new Matrix4().makeTranslation(...offset)) : (base) => move(prepare(base), ids, offset));
        context.prompt(`Move X ${readout(offset[0])}  Y ${readout(offset[1])}  Z ${readout(offset[2])}`);
      } else if (mode === "rotate") {
        let degrees = (start.point.y - pointer.point.y) * ROTATE_RATE;
        if (context.angleSnapping()) degrees = Math.round(degrees / ANGLE_SNAP) * ANGLE_SNAP;
        const turnAbout = ROTATION_AXIS[constraint];
        const axis = frameAxis(frame, turnAbout);
        drag.repeat = (scene, copies, times) => rotateNodes(scene, copies, axis, degrees * times, center);
        gesture.update(sub ? onVertices(aroundCenter(new Matrix4().makeRotationAxis(new Vector3(...axis), (degrees * Math.PI) / 180)))
          : pivots === "pivot" ? (base) => rotatePivots(base, ids, axis, degrees)
          : pivots === "geometry" ? (base) => rotateObjects(base, ids, axis, degrees)
          : (base) => rotateNodes(prepare(base), ids, axis, degrees, center));
        context.prompt(`Rotate ${readout(degrees)}° about ${AXIS_LABELS[turnAbout]}`);
      } else {
        const factor = Math.exp((start.point.y - pointer.point.y) * SCALE_RATE);
        drag.repeat = (scene, copies, times) => scaleNodes(scene, copies, factor ** times, center);
        gesture.update(sub ? onVertices(aroundCenter(new Matrix4().makeScale(factor, factor, factor)))
          : pivots === "geometry" ? (base) => scaleObjects(base, ids, factor) : (base) => scaleNodes(prepare(base), ids, factor, center));
        context.prompt(`Scale ${readout(factor * 100)}%`);
      }
    },
    up(pointer) {
      if (selecting) {
        selecting = false;
        return select.up(pointer);
      }
      if (!drag) return;
      const finished = drag;
      drag = undefined;
      context.prompt(TRANSFORM_PROMPTS[mode]);
      const { repeat, gesture, sources } = finished;
      if (!finished.clone || !finished.moving || !repeat || !context.cloneOptions) return gesture.commit();
      // Clone Options says how the clones are made and how many, each set a step further; the drag waits for it.
      context.cloneOptions({
        copies: true,
        finish: (cloneMode, count) => {
          let last: string[] = [];
          gesture.update((base) => {
            let scene = base;
            for (let times = 1; times <= count; times += 1) {
              const copies = cloneNodes(scene, sources, cloneMode);
              scene = repeat(copies.scene, copies.ids, times);
              last = copies.ids;
            }
            return scene;
          });
          gesture.commit();
          context.session.select(last);
        },
        cancel: () => gesture.cancel(),
      });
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

/** Creating objects or shapes of one kind: drag the first measurement, then click once per further step. */
export function createTool(context: ToolContext, kind: DragKind): PointerTool {
  const label = dragLabel(kind);
  let active: {
    creation: Creation;
    readonly gesture: Gesture;
    readonly node: Omit<PrimitiveNode, "params" | "transform"> | Omit<ShapeNode, "params" | "transform">;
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
    const node = { ...state.node, params, transform } as PrimitiveNode | ShapeNode;
    state.gesture.update((base) => addNode(base, node));
  };
  const advance = (pointer: ViewportPointer) => {
    const state = active!;
    const next = nextStep(state.creation);
    if (!next) {
      state.gesture.commit();
      active = undefined;
      context.created?.(state.node.id);
      context.prompt(`Created ${state.node.name}. Drag to create another ${label}.`);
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
      const name = nextNodeName(scene.nodes, isShapeKind(kind) ? SHAPES[kind].prefix : PRIMITIVES[kind].prefix);
      const color = WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!;
      active = {
        creation: beginCreation(kind, plane, start),
        gesture: context.session.gesture(`Create ${name}`, [id]),
        node: isShapeKind(kind) ? { type: "shape", id, name, kind, color, hidden: false, frozen: false, modifiers: [], extraParams: {}, extra: {} }
          : { type: "primitive", id, name, kind, color, hidden: false, frozen: false, modifiers: [], extraParams: {}, extra: {} },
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
        context.prompt(`Drag to create a ${label}.`);
        return;
      }
      show();
      advance(pointer);
    },
    cancel() {
      if (!active) return false;
      active.gesture.cancel();
      active = undefined;
      context.prompt(`Drag to create a ${label}.`);
      return true;
    },
    engaged: () => active !== undefined,
  };
}

function nameOf(session: DocumentSession, id: string): string {
  return session.scene().nodes.find((node) => node.id === id)?.name ?? "Object";
}
