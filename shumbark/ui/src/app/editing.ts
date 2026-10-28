/**
 * Editing state around the viewports: the main tool, axis constraint, grid and angle snap, what transforms
 * change (the objects, or only their pivots or geometry), the selection rectangle and the Create panel's values,
 * with the commands that act on the selection: linking, grouping, pivots and editable splines among them.
 */
import { createMemo, createSignal } from "solid-js";
import { cloneNodes, removeNodes, setFlag } from "../document/edits";
import { collapseNodes } from "../document/editmesh";
import { isPlaceKind, placeLabel, placeSpecs, type PlaceKind } from "../document/lights";
import { isObject } from "../document/nodes";
import type { DocumentSession } from "../document/session";
import { closeGroups, detachNodes, explodeNodes, groupNodes, isGroupHead, openGroups, selectionUnits, ungroupNodes } from "../hierarchy/groups";
import { linkNodes } from "../hierarchy/linking";
import { nodeById, parentOf } from "../hierarchy/links";
import { alignObjects, alignPivots, centerObjects, centerPivots, resetPivots } from "../hierarchy/pivots";
import { ATTACH_PROMPT, attachTool, LINK_PROMPT, linkTool } from "../interaction/linking";
import { defaults, type ParamSpec, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { isShapeKind, LINE_KIND, LINE_PARAMS, SHAPES, type ShapeKind } from "../geometry/shapes/parametric";
import { AXIS_LABELS, CONSTRAINT_LABELS, nextPlane, ROTATION_AXIS } from "../interaction/constraints";
import { gizmoHandleAt, transformCenter } from "../interaction/gizmo";
import type { Region } from "../interaction/picking";
import { LINE_PROMPT, lineTool } from "../interaction/lines";
import { placePrompt, placeTool } from "../interaction/placing";
import {
  ANGLE_SNAP, createTool, PIVOT_PROMPTS, SELECT_PROMPT, selectTool, TRANSFORM_PROMPTS, transformTool,
  type Constraint, type PivotMode, type PointerTool, type ToolContext, type TransformMode, type ViewportPointer,
} from "../interaction/tools";
import type { GizmoHandle, GizmoState } from "../viewports/gizmo";
import { ATTACH_SHAPE_PROMPT, createSplineEditing, REFINE_PROMPT } from "./splines";
import { createSubObjects } from "./subobjects";

/** What the Create panel makes: geometry and shapes by dragging, lines knot by knot, lights and cameras by clicking. */
export type CreateKind = PrimitiveKind | ShapeKind | typeof LINE_KIND | PlaceKind;
export const createSpecs = (kind: CreateKind): readonly ParamSpec[] =>
  (isPlaceKind(kind) ? placeSpecs(kind) : kind === LINE_KIND ? LINE_PARAMS : isShapeKind(kind) ? SHAPES[kind].params : PRIMITIVES[kind].params);
export const createLabel = (kind: CreateKind): string =>
  (isPlaceKind(kind) ? placeLabel(kind) : kind === LINE_KIND ? "Line" : isShapeKind(kind) ? SHAPES[kind].label : PRIMITIVES[kind].label);

/** Refine and Attach wait for clicks on an editable spline's segments, or on the shapes to join it. */
export type MainTool = { readonly kind: "select" | "link" | "attach" | "refine" | "attach_shape" | TransformMode } | { readonly kind: "create"; readonly object: CreateKind };

export function toolPrompt(tool: MainTool, pivots: PivotMode = "objects"): string {
  if (tool.kind === "create") {
    if (isPlaceKind(tool.object)) return placePrompt(tool.object);
    return tool.object === LINE_KIND ? LINE_PROMPT : `Drag in a viewport to create a ${createLabel(tool.object)}.`;
  }
  if (tool.kind === "link") return LINK_PROMPT;
  if (tool.kind === "attach") return ATTACH_PROMPT;
  if (tool.kind === "refine") return REFINE_PROMPT;
  if (tool.kind === "attach_shape") return ATTACH_SHAPE_PROMPT;
  if (tool.kind === "select") return SELECT_PROMPT;
  return pivots === "objects" ? TRANSFORM_PROMPTS[tool.kind] : PIVOT_PROMPTS[pivots][tool.kind];
}

/** What the status line says when Adjust Pivot changes what transforms change. */
const PIVOT_MODE_PROMPTS: Readonly<Record<PivotMode, string>> = {
  objects: "Transforms move, turn and scale the selected objects again.",
  pivot: "Affect Pivot Only: Move and Rotate change the selection's pivots; the objects stay.",
  geometry: "Affect Object Only: Move, Rotate and Scale change the selection's geometry; the pivots stay.",
};

export { CONSTRAINT_LABELS };

/** What the status line says a constraint does. */
export function constraintPrompt(constraint: Constraint): string {
  const turn = AXIS_LABELS[ROTATION_AXIS[constraint]];
  return constraint.length === 2
    ? `Moves follow the ${CONSTRAINT_LABELS[constraint]} plane; rotations turn about ${turn}.`
    : `Moves and rotations follow the ${CONSTRAINT_LABELS[constraint]} axis.`;
}

export function createEditing(session: DocumentSession, prompt: (text: string) => void) {
  const [mainTool, setMainTool] = createSignal<MainTool>({ kind: "select" });
  const [snapping, setSnapping] = createSignal(false);
  const [angleSnapping, setAngleSnapping] = createSignal(false);
  const [constraint, setConstraint] = createSignal<Constraint>("xy");
  const [pivotMode, setPivotMode] = createSignal<PivotMode>("objects");
  const [region, setRegion] = createSignal<{ slot: number; region: Region; line?: boolean }>();
  const [params, setAllParams] = createSignal<Partial<Record<CreateKind, ParamValues>>>({});
  const [lastCreated, setLastCreated] = createSignal<string>();
  const paramsFor = (kind: CreateKind) => params()[kind] ?? defaults(createSpecs(kind));
  /** Drops what the tool has in progress (a creation, a transform, a region); true when there was something. */
  const interrupt = () => pointerTool().cancel();
  const subs = createSubObjects(session, prompt, interrupt);
  const splines = createSplineEditing(session, prompt, interrupt);
  /** Sub-object editing in progress: of an editable mesh, or of an editable spline. */
  const subContext = () => subs.context() ?? splines.context();
  const [gizmoHover, setGizmoHover] = createSignal<GizmoHandle>();
  /** The transform gizmo, while Move, Rotate or Scale is on and something is selected. */
  const gizmo = createMemo((): GizmoState | undefined => {
    const tool = mainTool();
    if (tool.kind !== "move" && tool.kind !== "rotate" && tool.kind !== "scale") return undefined;
    const center = transformCenter(session.scene(), session.selection(), subContext());
    return center && { mode: tool.kind, center, constraint: constraint(), hovered: gizmoHover() };
  });
  const context: ToolContext = {
    session, snapping, angleSnapping, constraint, grid: () => session.scene().grid, creationParams: paramsFor, prompt,
    region: setRegion, created: setLastCreated, subObject: subContext, gizmo, setConstraint, pivotMode,
  };
  const [pointerTool, setPointerTool] = createSignal<PointerTool>(selectTool(context));

  const choose = (next: MainTool) => {
    interrupt();
    // Creating objects ends sub-object editing, as in the classic modeller.
    if (next.kind === "create" && subs.level()) subs.setLevel(undefined);
    if (next.kind === "create" && splines.level()) splines.setLevel(undefined);
    setMainTool(next);
    const tool = next.kind === "select" ? selectTool(context) : next.kind === "link" ? linkTool(context)
      : next.kind === "attach" ? attachTool(context, () => choose({ kind: "select" }))
      : next.kind === "refine" ? splines.refineTool() : next.kind === "attach_shape" ? splines.attachTool()
      : next.kind !== "create" ? transformTool(context, next.kind)
      : isPlaceKind(next.object) ? placeTool(context, next.object) : next.object === LINE_KIND ? lineTool(context) : createTool(context, next.object);
    setPointerTool(tool);
    prompt(toolPrompt(next, pivotMode()));
  };
  const creating = () => {
    const tool = mainTool();
    return tool.kind === "create" ? tool.object : undefined;
  };
  /** How undo steps name objects: a closed group counts as one, by its name. */
  const describe = (ids: readonly string[]) => {
    const units = selectionUnits(session.scene(), ids);
    return units.length === 1 ? nodeById(session.scene(), units[0]!)?.name ?? "Object" : `${units.length} Objects`;
  };
  /** A command on the selection; while something is in progress it only drops that. */
  const onSelection = (run: (ids: readonly string[]) => void) => () => {
    if (interrupt()) return;
    const ids = session.selection();
    if (ids.length > 0) run(ids);
  };
  const deleteObjects = onSelection((ids) => { session.apply(`Delete ${describe(ids)}`, (scene) => removeNodes(scene, new Set(ids)), []); });
  const flagged = (flag: "hidden" | "frozen") => session.scene().nodes.filter((node) => isObject(node) && node[flag]).map((node) => node.id);

  /** The selected units (a closed group counts as one) that are group heads. */
  const selectedHeads = () => selectionUnits(session.scene(), session.selection()).filter((id) => isGroupHead(nodeById(session.scene(), id)));
  /** A pivot command on the selection; pivots hold at every frame, so these never key. */
  const onPivots = (label: string, edit: typeof centerPivots) => onSelection((ids) => {
    const units = selectionUnits(session.scene(), ids);
    if (!session.apply(`${label} ${describe(ids)}`, (scene) => edit(scene, units), undefined, { autoKey: false })) prompt(`${label}: nothing to change.`);
  });

  return {
    mainTool, choose, creating, pointerTool, interrupt, region, lastCreated, paramsFor, subs, splines, subContext,
    /** Whether Esc or a right-click with nothing in progress should end the main tool: creating, Attach and Refine wait for clicks. */
    waiting: () => { const kind = mainTool().kind; return kind === "create" || kind === "attach" || kind === "refine" || kind === "attach_shape"; },
    snapping, angleSnapping, constraint, gizmo, pivotMode,
    /** Affect Pivot Only or Affect Object Only, or neither (the objects themselves). */
    setPivotMode: (next: PivotMode) => {
      interrupt();
      setPivotMode(next);
      const tool = mainTool();
      prompt(tool.kind === "move" || tool.kind === "rotate" || tool.kind === "scale" ? toolPrompt(tool, next) : PIVOT_MODE_PROMPTS[next]);
    },
    centerPivots: onPivots("Center Pivot of", centerPivots),
    alignPivotsToObject: onPivots("Align Pivot of", (scene, ids) => alignPivots(scene, ids, "object")),
    alignPivotsToWorld: onPivots("Align Pivot of", (scene, ids) => alignPivots(scene, ids, "world")),
    resetPivots: onPivots("Reset Pivot of", resetPivots),
    centerObjects: onPivots("Center", centerObjects),
    alignObjectsToPivot: onPivots("Align", (scene, ids) => alignObjects(scene, ids, "pivot")),
    alignObjectsToWorld: onPivots("Align", (scene, ids) => alignObjects(scene, ids, "world")),
    /** Unlink Selection: the selected objects hang from nothing, where they stand. */
    unlinkSelection: onSelection((ids) => {
      const scene = session.scene();
      const linked = selectionUnits(scene, ids).filter((id) => { const node = nodeById(scene, id); return node !== undefined && parentOf(node) !== undefined; });
      if (linked.length === 0) return prompt("Nothing selected hangs from another object.");
      session.apply(`Unlink ${describe(linked)}`, (current) => linkNodes(current, linked, undefined).scene);
      prompt(`Unlinked ${describe(linked)}.`);
    }),
    /** Group > Group…: a new closed group of the selection, named `name`. */
    groupSelection: (name: string) => {
      interrupt();
      const ids = session.selection();
      const id = groupNodes(session.scene(), ids, name).id;
      if (id) session.apply(`Group ${name}`, (scene) => groupNodes(scene, ids, name).scene, [id]);
    },
    ungroupSelection: onSelection((ids) => { session.apply(`Ungroup ${describe(ids)}`, (scene) => ungroupNodes(scene, ids)); }),
    explodeSelection: onSelection((ids) => { session.apply(`Explode ${describe(ids)}`, (scene) => explodeNodes(scene, ids)); }),
    openSelection: onSelection((ids) => {
      const heads = selectedHeads();
      // An open group's head stays selected; its members are picked one by one now.
      session.apply(`Open ${describe(ids)}`, (scene) => openGroups(scene, ids), heads);
    }),
    closeSelection: onSelection((ids) => { session.apply(`Close ${describe(ids)}`, (scene) => closeGroups(scene, ids)); }),
    detachSelection: onSelection((ids) => { session.apply(`Detach ${describe(ids)}`, (scene) => detachNodes(scene, ids)); }),
    /** Group > Attach: waits for a click on the group the selection should join. */
    attachSelection: onSelection(() => choose({ kind: "attach" })),
    /** The pointer over a viewport with no button held: what sub-object or gizmo handle a press would take. */
    hover: (pointer: ViewportPointer | undefined) => {
      subs.hover(pointer);
      splines.hover(pointer);
      const shown = gizmo();
      const handle = shown && pointer ? gizmoHandleAt(shown, pointer) : undefined;
      if (handle !== gizmoHover()) setGizmoHover(handle);
    },
    toggleSnap: () => {
      setSnapping(!snapping());
      prompt(snapping() ? "Snap to grid points is on." : "Snap to grid points is off.");
    },
    toggleAngleSnap: () => {
      setAngleSnapping(!angleSnapping());
      prompt(angleSnapping() ? `Angle snap is on: rotations go in ${ANGLE_SNAP}° steps.` : "Angle snap is off.");
    },
    constrain: (next: Constraint) => {
      setConstraint(next);
      prompt(constraintPrompt(next));
    },
    /** F8 goes round the XY, YZ and ZX planes. */
    cyclePlane: () => {
      const next = nextPlane(constraint());
      setConstraint(next);
      prompt(constraintPrompt(next));
    },
    setParams: (kind: CreateKind, values: ParamValues) => setAllParams({ ...params(), [kind]: values }),
    /** Delete takes the selected sub-objects while a sub-object level is chosen, otherwise the selected objects. */
    deleteSelection: () => (subs.context() ? subs.deleteItems() : splines.context() ? splines.deleteItems() : deleteObjects()),
    convertToMesh: onSelection((ids) => { session.apply(`Convert ${describe(ids)} to Editable Mesh`, (scene) => collapseNodes(scene, ids, true)); }),
    convertToSpline: () => splines.convert(),
    collapseStack: (id: string) => {
      interrupt();
      session.apply(`Collapse ${describe([id])}`, (scene) => collapseNodes(scene, [id]));
    },
    /** Copies in place, selected instead of the originals, as Edit > Clone does in the classic modeller. */
    cloneSelection: onSelection((ids) => {
      const copies = cloneNodes(session.scene(), ids).ids;
      session.apply(`Clone ${describe(ids)}`, (scene) => cloneNodes(scene, ids).scene, copies);
    }),
    hideSelection: onSelection((ids) => { session.apply(`Hide ${describe(ids)}`, (scene) => setFlag(scene, ids, "hidden", true)); }),
    hideUnselected: () => {
      interrupt();
      const selected = new Set(session.selection());
      const others = session.scene().nodes.filter((node) => isObject(node) && !node.hidden && !selected.has(node.id)).map((node) => node.id);
      if (others.length > 0) session.apply("Hide Unselected", (scene) => setFlag(scene, others, "hidden", true));
    },
    unhideAll: () => {
      interrupt();
      const hidden = flagged("hidden");
      if (hidden.length > 0) session.apply("Unhide All", (scene) => setFlag(scene, hidden, "hidden", false));
    },
    freezeSelection: onSelection((ids) => { session.apply(`Freeze ${describe(ids)}`, (scene) => setFlag(scene, ids, "frozen", true)); }),
    unfreezeAll: () => {
      interrupt();
      const frozen = flagged("frozen");
      if (frozen.length > 0) session.apply("Unfreeze All", (scene) => setFlag(scene, frozen, "frozen", false));
    },
    selectAll: () => { interrupt(); if (subs.context()) subs.selectAll(); else if (splines.context()) splines.selectAll(); else session.select(session.scene().nodes.map((node) => node.id)); },
    selectNone: () => { interrupt(); if (subs.context()) subs.selectNone(); else if (splines.context()) splines.selectNone(); else session.select([]); },
    selectInvert: () => {
      interrupt();
      if (subs.context()) return subs.selectInvert();
      if (splines.context()) return splines.selectInvert();
      const current = new Set(session.selection());
      session.select(session.scene().nodes.filter((node) => !current.has(node.id)).map((node) => node.id));
    },
  };
}

export type Editing = ReturnType<typeof createEditing>;
