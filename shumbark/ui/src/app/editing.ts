/**
 * Editing state around the viewports: the main tool, axis constraint, grid and angle snap, the selection
 * rectangle and the Create panel's values, with the commands that act on the selection.
 */
import { createMemo, createSignal } from "solid-js";
import { cloneNodes, removeNodes, setFlag } from "../document/edits";
import { collapseNodes } from "../document/editmesh";
import { isPlaceKind, placeLabel, placeSpecs, type PlaceKind } from "../document/lights";
import { isObject } from "../document/nodes";
import type { DocumentSession } from "../document/session";
import { defaults, type ParamSpec, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { AXIS_LABELS, CONSTRAINT_LABELS, nextPlane, ROTATION_AXIS } from "../interaction/constraints";
import { gizmoHandleAt, transformCenter } from "../interaction/gizmo";
import type { Region } from "../interaction/picking";
import { placePrompt, placeTool } from "../interaction/placing";
import {
  ANGLE_SNAP, createTool, SELECT_PROMPT, selectTool, TRANSFORM_PROMPTS, transformTool,
  type Constraint, type PointerTool, type ToolContext, type TransformMode, type ViewportPointer,
} from "../interaction/tools";
import type { GizmoHandle, GizmoState } from "../viewports/gizmo";
import { createSubObjects } from "./subobjects";

/** What the Create panel makes: geometry by dragging, lights and cameras by clicking. */
export type CreateKind = PrimitiveKind | PlaceKind;
export const createSpecs = (kind: CreateKind): readonly ParamSpec[] => (isPlaceKind(kind) ? placeSpecs(kind) : PRIMITIVES[kind].params);
export const createLabel = (kind: CreateKind): string => (isPlaceKind(kind) ? placeLabel(kind) : PRIMITIVES[kind].label);

export type MainTool = { readonly kind: "select" | TransformMode } | { readonly kind: "create"; readonly object: CreateKind };

export function toolPrompt(tool: MainTool): string {
  if (tool.kind === "create") return isPlaceKind(tool.object) ? placePrompt(tool.object) : `Drag in a viewport to create a ${PRIMITIVES[tool.object].label}.`;
  return tool.kind === "select" ? SELECT_PROMPT : TRANSFORM_PROMPTS[tool.kind];
}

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
  const [region, setRegion] = createSignal<{ slot: number; region: Region }>();
  const [params, setAllParams] = createSignal<Partial<Record<CreateKind, ParamValues>>>({});
  const [lastCreated, setLastCreated] = createSignal<string>();
  const paramsFor = (kind: CreateKind) => params()[kind] ?? defaults(createSpecs(kind));
  /** Drops what the tool has in progress (a creation, a transform, a region); true when there was something. */
  const interrupt = () => pointerTool().cancel();
  const subs = createSubObjects(session, prompt, interrupt);
  const [gizmoHover, setGizmoHover] = createSignal<GizmoHandle>();
  /** The transform gizmo, while Move, Rotate or Scale is on and something is selected. */
  const gizmo = createMemo((): GizmoState | undefined => {
    const tool = mainTool();
    if (tool.kind !== "move" && tool.kind !== "rotate" && tool.kind !== "scale") return undefined;
    const center = transformCenter(session.scene(), session.selection(), subs.context());
    return center && { mode: tool.kind, center, constraint: constraint(), hovered: gizmoHover() };
  });
  const context: ToolContext = {
    session, snapping, angleSnapping, constraint, grid: () => session.scene().grid, creationParams: paramsFor, prompt,
    region: setRegion, created: setLastCreated, subObject: subs.context, gizmo, setConstraint,
  };
  const [pointerTool, setPointerTool] = createSignal<PointerTool>(selectTool(context));

  const choose = (next: MainTool) => {
    interrupt();
    // Creating objects ends sub-object editing, as in the classic modeller.
    if (next.kind === "create" && subs.level()) subs.setLevel(undefined);
    setMainTool(next);
    const tool = next.kind === "select" ? selectTool(context) : next.kind !== "create" ? transformTool(context, next.kind)
      : isPlaceKind(next.object) ? placeTool(context, next.object) : createTool(context, next.object);
    setPointerTool(tool);
    prompt(toolPrompt(next));
  };
  const creating = () => {
    const tool = mainTool();
    return tool.kind === "create" ? tool.object : undefined;
  };
  const describe = (ids: readonly string[]) =>
    ids.length === 1 ? session.scene().nodes.find((node) => node.id === ids[0])?.name ?? "Object" : `${ids.length} Objects`;
  /** A command on the selection; while something is in progress it only drops that. */
  const onSelection = (run: (ids: readonly string[]) => void) => () => {
    if (interrupt()) return;
    const ids = session.selection();
    if (ids.length > 0) run(ids);
  };
  const deleteObjects = onSelection((ids) => { session.apply(`Delete ${describe(ids)}`, (scene) => removeNodes(scene, new Set(ids)), []); });
  const flagged = (flag: "hidden" | "frozen") => session.scene().nodes.filter((node) => isObject(node) && node[flag]).map((node) => node.id);

  return {
    mainTool, choose, creating, pointerTool, interrupt, region, lastCreated, paramsFor, subs,
    snapping, angleSnapping, constraint, gizmo,
    /** The pointer over a viewport with no button held: what sub-object or gizmo handle a press would take. */
    hover: (pointer: ViewportPointer | undefined) => {
      subs.hover(pointer);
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
    deleteSelection: () => (subs.context() ? subs.deleteItems() : deleteObjects()),
    convertToMesh: onSelection((ids) => { session.apply(`Convert ${describe(ids)} to Editable Mesh`, (scene) => collapseNodes(scene, ids)); }),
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
    selectAll: () => { interrupt(); if (subs.context()) subs.selectAll(); else session.select(session.scene().nodes.map((node) => node.id)); },
    selectNone: () => { interrupt(); if (subs.context()) subs.selectNone(); else session.select([]); },
    selectInvert: () => {
      interrupt();
      if (subs.context()) return subs.selectInvert();
      const current = new Set(session.selection());
      session.select(session.scene().nodes.filter((node) => !current.has(node.id)).map((node) => node.id));
    },
  };
}

export type Editing = ReturnType<typeof createEditing>;
