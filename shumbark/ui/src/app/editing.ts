/**
 * Editing state around the viewports: the main tool, axis constraint, grid and angle snap, what transforms
 * change (the objects, or only their pivots or geometry), the selection rectangle and the Create panel's values,
 * with the commands that act on the selection: linking, grouping, pivots and editable splines among them.
 */
import { createEffect, createMemo, createSignal, on } from "solid-js";
import { addLoftShape, booleanDepth, createBoolean, createLoft, setLoftPath, shapeOf, type BooleanMode, type LoftMode } from "../document/compound";
import { cloneNodes, geometry, removeNodes, setFlag, type CloneMode } from "../document/edits";
import type { MotionSlot } from "../document/animation";
import { collapseNodes } from "../document/editmesh";
import { BONE_KIND, BONE_PARAMS, isAimedKind, isPlaceKind, placeLabel, placeSpecs, type PlaceKind } from "../document/lights";
import { evaluateNode, stackInput } from "../document/evaluate";
import { BOOLEAN_KIND, isGeometry, isObject, isShapeNode, LOFT_KIND, MAX_BOOLEAN_DEPTH, type GeometryNode } from "../document/nodes";
import { addModifierAbove, currentEntry, offeredModifiers, setMorphChannel } from "../document/stack";
import { BOOLEAN_PARAMS } from "../geometry/mesh/csg";
import { freeSlot, MORPH_CHANNELS } from "../geometry/modifiers/morph";
import { MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import type { DocumentSession } from "./session";
import { closeGroups, detachNodes, explodeNodes, groupNodes, isGroupHead, openGroups, selectionUnits, ungroupNodes } from "../hierarchy/groups";
import { controllerRefusal, setController } from "../hierarchy/controllers";
import { linkNodes } from "../hierarchy/linking";
import { pathOf } from "../hierarchy/motion";
import { ikChain, setIk } from "../hierarchy/ik";
import { addSkinBone } from "../hierarchy/skin";
import { bindingRefusal, bindWarp } from "../hierarchy/world";
import { dependsOn, nodeById, parentOf } from "../hierarchy/links";
import { alignObjects, alignPivots, centerObjects, centerPivots, resetPivots } from "../hierarchy/pivots";
import { ATTACH_PROMPT, attachTool, LINK_PROMPT, linkTool } from "../interaction/linking";
import { defaults, type ParamSpec, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { LOFT_PARAMS } from "../geometry/shapes/loft";
import { isShapeKind, LINE_KIND, LINE_PARAMS, SHAPES, type ShapeKind } from "../geometry/shapes/parametric";
import { AXIS_LABELS, CONSTRAINT_LABELS, nextPlane, ROTATION_AXIS } from "../interaction/constraints";
import { gizmoHandleAt, transformCenter } from "../interaction/gizmo";
import type { Region } from "../interaction/picking";
import { LINE_PROMPT, lineTool } from "../interaction/lines";
import { pickTool, type PickRequest } from "../interaction/picks";
import { aimPrompt, aimTool, BONES_PROMPT, boneTool, placePrompt, placeTool } from "../interaction/placing";
import {
  ANGLE_SNAP, createTool, PIVOT_PROMPTS, SELECT_PROMPT, selectTool, TRANSFORM_PROMPTS, transformTool,
  type CloneRequest, type Constraint, type PivotMode, type PointerTool, type ToolContext, type TransformMode, type ViewportPointer,
} from "../interaction/tools";
import type { GizmoHandle, GizmoState } from "../viewports/gizmo";
import { createLatticeEditing } from "./lattice";
import { ATTACH_SHAPE_PROMPT, createSplineEditing, REFINE_PROMPT } from "./splines";
import { createSubObjects } from "./subobjects";

/** What the Create panel makes: geometry and shapes by dragging, lines knot by knot, lights and cameras by clicking (target ones by dragging), lofts from shapes. */
export type CreateKind = PrimitiveKind | ShapeKind | typeof LINE_KIND | PlaceKind | typeof LOFT_KIND | typeof BOOLEAN_KIND | typeof BONE_KIND;
export const createSpecs = (kind: CreateKind): readonly ParamSpec[] =>
  (isPlaceKind(kind) ? placeSpecs(kind) : kind === LINE_KIND ? LINE_PARAMS : kind === LOFT_KIND ? LOFT_PARAMS : kind === BOOLEAN_KIND ? BOOLEAN_PARAMS : kind === BONE_KIND ? BONE_PARAMS
    : isShapeKind(kind) ? SHAPES[kind].params : PRIMITIVES[kind].params);
export const createLabel = (kind: CreateKind): string =>
  (isPlaceKind(kind) ? placeLabel(kind) : kind === LINE_KIND ? "Line" : kind === LOFT_KIND ? "Loft" : kind === BOOLEAN_KIND ? "Boolean" : kind === BONE_KIND ? "Bones"
    : isShapeKind(kind) ? SHAPES[kind].label : PRIMITIVES[kind].label);
export const BOOLEAN_PROMPT = "Select operand A, then Pick Operand B and click the other object.";
export const LOFT_PROMPT = "Select the path (or a shape), then Get Shape (or Get Path) and click the other one.";

/**
 * Refine and Attach wait for clicks on an editable spline's segments, or on the shapes to join it; a pick waits for
 * a click on an object a command needs (its `purpose`, such as get_shape), then goes back to the tool before it.
 */
export type MainTool = { readonly kind: "select" | "link" | "attach" | "refine" | "attach_shape" | TransformMode } | { readonly kind: "create"; readonly object: CreateKind }
  | { readonly kind: "pick"; readonly purpose: string; readonly request: PickRequest; readonly then: MainTool };

export function toolPrompt(tool: MainTool, pivots: PivotMode = "objects"): string {
  if (tool.kind === "create") {
    if (isAimedKind(tool.object)) return aimPrompt(tool.object);
    if (isPlaceKind(tool.object)) return placePrompt(tool.object);
    if (tool.object === LOFT_KIND) return LOFT_PROMPT;
    if (tool.object === BOOLEAN_KIND) return BOOLEAN_PROMPT;
    if (tool.object === BONE_KIND) return BONES_PROMPT;
    return tool.object === LINE_KIND ? LINE_PROMPT : `Drag in a viewport to create a ${createLabel(tool.object)}.`;
  }
  if (tool.kind === "pick") return tool.request.prompt;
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

/** Each object's current stack entry in the Modify panel, shared with the shelf's modifier buttons. */
export interface StackEntries {
  current(node: GeometryNode): string;
  choose(node: GeometryNode, id: string): void;
  /** Adds a modifier just above the current entry and makes it current, when it fits there. */
  add(node: GeometryNode, kind: ModifierKind): boolean;
  /** Back to the top of every stack, for a new or opened document, whose objects get the same ids again. */
  reset(): void;
}

/** The entries start at the top of each stack; the one chosen stays current while it is there. */
export function createStackEntries(session: DocumentSession): StackEntries {
  const [entries, setEntries] = createSignal<ReadonlyMap<string, string>>(new Map());
  const choose = (node: GeometryNode, id: string) => setEntries(new Map(entries()).set(node.id, id));
  return {
    current: (node) => currentEntry(node, entries().get(node.id)),
    choose,
    reset: () => setEntries(new Map()),
    add: (node, kind) => {
      const current = currentEntry(node, entries().get(node.id));
      if (!offeredModifiers(node, current).includes(kind)) return false;
      const { modifierId } = addModifierAbove(session.scene(), node, kind, current);
      if (!modifierId) return false;
      session.apply(`Add ${MODIFIERS[kind].label}`, (scene) => addModifierAbove(scene, node, kind, current).scene);
      choose(node, modifierId);
      return true;
    },
  };
}

export function createEditing(session: DocumentSession, prompt: (text: string) => void, hooks: { cloneOptions?: (request: CloneRequest) => void } = {}) {
  const [mainTool, setMainTool] = createSignal<MainTool>({ kind: "select" });
  const [snapping, setSnapping] = createSignal(false);
  const [ikMode, setIkMode] = createSignal(false);
  const [angleSnapping, setAngleSnapping] = createSignal(false);
  const [constraint, setConstraint] = createSignal<Constraint>("xy");
  const [pivotMode, setPivotMode] = createSignal<PivotMode>("objects");
  const [region, setRegion] = createSignal<{ slot: number; region: Region; line?: boolean }>();
  const stack = createStackEntries(session);
  const [params, setAllParams] = createSignal<Partial<Record<CreateKind, ParamValues>>>({});
  const [lastCreated, setLastCreated] = createSignal<string>();
  const paramsFor = (kind: CreateKind) => params()[kind] ?? defaults(createSpecs(kind));
  /** Drops what the tool has in progress (a creation, a transform, a region); true when there was something. */
  const interrupt = () => pointerTool().cancel();
  const subs = createSubObjects(session, prompt, interrupt);
  const splines = createSplineEditing(session, prompt, interrupt);
  const lattice = createLatticeEditing(session, stack, prompt, interrupt);
  // One sub-object level at a time: the control points end an editable mesh's or spline's own level, and
  // choosing one of those ends the control points.
  createEffect(on(lattice.on, (now) => { if (now) { subs.stop(); splines.stop(); } }, { defer: true }));
  createEffect(on(() => subs.level() ?? splines.level(), (level) => { if (level) lattice.stop(); }, { defer: true }));
  /** Sub-object editing in progress: of an FFD's control points, an editable mesh or an editable spline. */
  const subContext = () => lattice.context() ?? subs.context() ?? splines.context();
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
    region: setRegion, created: setLastCreated, subObject: subContext, gizmo, setConstraint, pivotMode, cloneOptions: hooks.cloneOptions, ik: ikMode,
  };
  const [pointerTool, setPointerTool] = createSignal<PointerTool>(selectTool(context));

  const choose = (next: MainTool) => {
    interrupt();
    // Creating objects ends sub-object editing, as in the classic modeller.
    if (next.kind === "create" && subs.level()) subs.setLevel(undefined);
    if (next.kind === "create" && splines.level()) splines.setLevel(undefined);
    if (next.kind === "create") lattice.stop();
    setMainTool(next);
    const tool = next.kind === "select" ? selectTool(context) : next.kind === "link" ? linkTool(context)
      : next.kind === "attach" ? attachTool(context, () => choose({ kind: "select" }))
      : next.kind === "refine" ? splines.refineTool() : next.kind === "attach_shape" ? splines.attachTool()
      : next.kind === "pick" ? pickTool(context, next.request, () => choose(next.then))
      : next.kind !== "create" ? transformTool(context, next.kind)
      : isAimedKind(next.object) ? aimTool(context, next.object) : isPlaceKind(next.object) ? placeTool(context, next.object) : next.object === LINE_KIND ? lineTool(context)
      // A loft comes of shapes already there: the panel's Get Path and Get Shape pick them, and clicks meanwhile select.
      : next.object === LOFT_KIND || next.object === BOOLEAN_KIND ? selectTool(context) : next.object === BONE_KIND ? boneTool(context) : createTool(context, next.object);
    setPointerTool(tool);
    prompt(toolPrompt(next, pivotMode()));
  };
  /** What the Create panel is making; a pick made for it (Get Shape) keeps it so. */
  const creating = () => {
    const current = mainTool();
    const tool = current.kind === "pick" ? current.then : current;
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

  const [loftMode, setLoftMode] = createSignal<LoftMode>("instance");
  const [loftAt, setLoftAt] = createSignal(0);
  /**
   * Get Shape or Get Path: waits for clicks on shapes. With a shape selected, the first click makes a loft of the
   * two; with a loft selected, each click adds a shape at Path per cent along it, or sets its path.
   */
  const getForLoft = (what: "path" | "shape") => {
    interrupt();
    const current = mainTool();
    if (current.kind === "pick" && current.purpose === `get_${what}`) return choose(current.then);
    const chosen = () => { const ids = session.selection(); return ids.length === 1 ? geometry(session.scene(), ids[0]) : undefined; };
    const start = chosen();
    if (!start || (!isShapeNode(start) && start.type !== "loft")) return prompt("Select the path or a shape (or a loft) first.");
    const label = what === "shape" ? "Get Shape" : "Get Path";
    choose({ kind: "pick", purpose: `get_${what}`, then: current.kind === "pick" ? current.then : current, request: {
      prompt: what === "shape" ? "Get Shape: click a shape to stand at Path per cent along the path; right-click or Esc stops."
        : "Get Path: click the shape the loft should run along; right-click or Esc stops.",
      take: (id) => {
        const scene = session.scene(), selected = chosen(), picked = geometry(scene, id);
        if (!selected || !picked) return { done: true };
        if (picked.id === selected.id) return { done: false, problem: "Click another shape than the one selected." };
        if (!shapeOf(picked)) return { done: false, problem: `${picked.name} is not a shape, or its modifiers have made a mesh of it.` };
        if (selected.type === "loft") {
          session.apply(`${label} ${picked.name}`, (edited) => (what === "shape" ? addLoftShape(edited, selected.id, id, loftAt(), loftMode()) : setLoftPath(edited, selected.id, id, loftMode())), [selected.id]);
          return { done: what === "path", problem: `${what === "shape" ? "Added" : "Took"} ${picked.name} ${what === "shape" ? `at ${loftAt()}%` : "as the path"}.` };
        }
        const made = what === "shape" ? createLoft(scene, selected.id, id, loftAt(), loftMode(), paramsFor(LOFT_KIND)) : createLoft(scene, id, selected.id, loftAt(), loftMode(), paramsFor(LOFT_KIND));
        if (!made) return { done: false, problem: "That makes no loft: both need to be shapes." };
        session.apply(`Create ${made.scene.nodes.find((node) => node.id === made.id)!.name}`, () => made.scene, [made.id]);
        setLastCreated(made.id);
        return { done: what === "path", problem: "Created the loft; click more shapes to add them at Path per cent, or right-click to stop." };
      },
    } });
  };

  const [booleanMode, setBooleanMode] = createSignal<BooleanMode>("move");
  /** Pick Operand B: waits for a click on the object to combine the selected one with; the selected one becomes the boolean. */
  const pickOperand = () => {
    interrupt();
    const current = mainTool();
    if (current.kind === "pick" && current.purpose === "pick_operand") return choose(current.then);
    const units = selectionUnits(session.scene(), session.selection());
    const a = units.length === 1 ? geometry(session.scene(), units[0]) : undefined;
    if (!a || isShapeNode(a) || a.type === "particles") return prompt("Select one object with a surface (operand A) first.");
    choose({ kind: "pick", purpose: "pick_operand", then: current.kind === "pick" ? current.then : current, request: {
      prompt: `Pick Operand B: click the object to combine ${a.name} with; right-click or Esc stops.`,
      take: (id) => {
        const scene = session.scene(), picked = geometry(scene, id), own = geometry(scene, a.id);
        if (!own || !picked || id === a.id || isShapeNode(picked) || picked.type === "particles") return { done: false, problem: "Click another object with a surface." };
        if (dependsOn(scene, id, a.id) || dependsOn(scene, a.id, id)) return { done: false, problem: "Click an object not linked to or from operand A." };
        if (Math.max(booleanDepth(own), booleanDepth(picked)) + 1 > MAX_BOOLEAN_DEPTH) return { done: false, problem: `Booleans nest at most ${MAX_BOOLEAN_DEPTH} deep.` };
        const made = createBoolean(scene, a.id, id, booleanMode(), paramsFor(BOOLEAN_KIND));
        if (!made) return { done: false, problem: "That makes no boolean." };
        session.apply(`Boolean ${a.name} and ${picked.name}`, () => made, [a.id], { autoKey: false });
        setLastCreated(a.id);
        return { done: true, problem: `${a.name} is now a boolean of itself and ${picked.name}.` };
      },
    } });
  };

  /** Pick Path and Pick Target: waits for a click on what the selected object should follow or look at; again stops. */
  const pickSource = (slot: MotionSlot) => {
    interrupt();
    const current = mainTool();
    const purpose = `pick_${slot}`;
    if (current.kind === "pick" && current.purpose === purpose) return choose(current.then);
    const units = selectionUnits(session.scene(), session.selection());
    const owner = units.length === 1 ? nodeById(session.scene(), units[0]!) : undefined;
    if (!owner) return prompt("Select one object first.");
    const verb = slot === "position" ? "follow" : "look at";
    choose({ kind: "pick", purpose, then: current.kind === "pick" ? current.then : current, request: {
      prompt: slot === "position" ? `Pick Path: click the shape for ${owner.name} to follow; right-click or Esc stops.`
        : `Pick Target: click the object for ${owner.name} to look at; right-click or Esc stops.`,
      take: (id) => {
        const scene = session.scene();
        const refusal = controllerRefusal(scene, owner.id, slot, id);
        if (refusal) return { done: false, problem: refusal };
        const source = nodeById(scene, id)!.name;
        session.apply(`${slot === "position" ? "Pick Path" : "Pick Target"} ${source}`, (edited) => setController(edited, owner.id, slot, id), [owner.id]);
        return { done: true, problem: `${owner.name} now ${verb}s ${source}.` };
      },
    } });
  };

  return {
    mainTool, choose, creating, pointerTool, interrupt, region, lastCreated, paramsFor, subs, splines, lattice, subContext, stack,
    /** Pick Path and Pick Target, and which of them waits for a click. */
    motion: {
      pick: pickSource,
      picking: (): MotionSlot | undefined => { const current = mainTool(); return current.kind === "pick" && current.purpose.startsWith("pick_") ? current.purpose.slice(5) as MotionSlot : undefined; },
    },
    /** Get Path and Get Shape, how they take shapes, and where along the path the next shape goes. */
    loft: { mode: loftMode, setMode: setLoftMode, at: loftAt, setAt: setLoftAt, getPath: () => getForLoft("path"), getShape: () => getForLoft("shape") },
    /** Pick Operand B, how it takes B, and whether it waits for a click. */
    booleans: {
      mode: booleanMode, setMode: setBooleanMode, pickOperand,
      picking: () => { const current = mainTool(); return current.kind === "pick" && current.purpose === "pick_operand"; },
    },
    /** Whether Esc or a right-click with nothing in progress should end the main tool: creating, Attach and Refine wait for clicks. */
    waiting: () => { const kind = mainTool().kind; return kind === "create" || kind === "attach" || kind === "refine" || kind === "attach_shape" || kind === "pick"; },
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
      lattice.hover(pointer);
      const shown = gizmo();
      const handle = shown && pointer ? gizmoHandleAt(shown, pointer) : undefined;
      if (handle !== gizmoHover()) setGizmoHover(handle);
    },
    /** Interactive IK on or off: with it on, Move drags the end of a chain and its joints turn after it. */
    ikMode,
    toggleIk: () => {
      interrupt();
      setIkMode(!ikMode());
      prompt(ikMode() ? "IK is on: moving the end of a chain turns its joints after it." : "IK is off.");
    },
    /** Add Bone: waits for clicks on the objects the selected skinned mesh should bend with, one bone per click. */
    pickSkinBone: () => {
      interrupt();
      const current = mainTool();
      if (current.kind === "pick" && current.purpose === "pick_bone") return choose(current.then);
      const units = selectionUnits(session.scene(), session.selection());
      const owner = units.length === 1 ? geometry(session.scene(), units[0]) : undefined;
      if (!owner?.skin) return prompt("Select one skinned object first.");
      choose({ kind: "pick", purpose: "pick_bone", then: current.kind === "pick" ? current.then : current, request: {
        prompt: `Add Bone: click the bones (or other objects) for ${owner.name} to bend with; right-click or Esc stops.`,
        take: (id) => {
          const scene = session.scene();
          const picked = nodeById(scene, id), skin = geometry(scene, owner.id)?.skin;
          if (!picked || !skin || id === owner.id || dependsOn(scene, id, owner.id)) return { done: false, problem: "Click an object that does not hang from the skinned one." };
          if (skin.bones.some((bone) => bone.node === id)) return { done: false, problem: `${picked.name} is in the skin already.` };
          session.apply(`Add ${picked.name} to ${owner.name}`, (edited) => addSkinBone(edited, owner.id, id), [owner.id], { autoKey: false });
          return { done: false, problem: `Added ${picked.name}; click more bones, or right-click to stop.` };
        },
      } });
    },
    /**
     * Pick Object: waits for a click on the object a new channel of the selected object's Morph blends towards. The
     * channel keeps how far it moves each vertex, each mesh in its object's own space, so it needs as many vertices.
     */
    pickMorphTarget: (modifierId: string) => {
      interrupt();
      const current = mainTool();
      if (current.kind === "pick" && current.purpose === "pick_morph") return choose(current.then);
      const units = selectionUnits(session.scene(), session.selection());
      const owner = units.length === 1 ? geometry(session.scene(), units[0]) : undefined;
      if (!owner?.modifiers.some((entry) => entry.id === modifierId && entry.type === "modifier" && entry.kind === "morph")) return prompt("Select the object with the Morph first.");
      choose({ kind: "pick", purpose: "pick_morph", then: current.kind === "pick" ? current.then : current, request: {
        prompt: `Pick Object: click the object for ${owner.name} to morph towards, one with as many vertices; right-click or Esc stops.`,
        take: (id) => {
          const scene = session.scene();
          const self = geometry(scene, owner.id), picked = nodeById(scene, id);
          const entry = self?.modifiers.find((item) => item.id === modifierId);
          if (!self || entry?.type !== "modifier") return { done: true, problem: "The Morph is gone." };
          if (!picked || !isGeometry(picked) || id === owner.id) return { done: false, problem: "Click another object with a mesh." };
          const base = stackInput(self, modifierId).positions, target = evaluateNode(picked).mesh.positions;
          if (target.length !== base.length) return { done: false, problem: `${picked.name} has ${target.length / 3} vertices; ${owner.name} has ${base.length / 3} where its Morph takes them.` };
          const slot = freeSlot(entry.channels);
          if (slot === undefined) return { done: true, problem: `The Morph has all ${MORPH_CHANNELS} channels in use.` };
          const deltas = Float32Array.from(target, (value, at) => value - base[at]!);
          session.apply(`Pick ${picked.name} for ${owner.name}`, (edited) => setMorphChannel(edited, owner.id, modifierId, { slot, name: picked.name, deltas }), [owner.id], { autoKey: false });
          return { done: true, problem: `Channel ${slot} blends ${owner.name} towards ${picked.name}: set how much of it in the Morph rollout.` };
        },
      } });
    },
    /** Bind to Space Warp: waits for a click on the warp the selected object should follow. */
    pickWarp: () => {
      interrupt();
      const current = mainTool();
      if (current.kind === "pick" && current.purpose === "pick_warp") return choose(current.then);
      const units = selectionUnits(session.scene(), session.selection());
      const owner = units.length === 1 ? geometry(session.scene(), units[0]) : undefined;
      if (!owner) return prompt("Select one object first.");
      choose({ kind: "pick", purpose: "pick_warp", then: current.kind === "pick" ? current.then : current, request: {
        prompt: `Bind to Space Warp: click the space warp for ${owner.name} to follow; right-click or Esc stops.`,
        take: (id) => {
          const scene = session.scene();
          const refusal = bindingRefusal(scene, owner.id, id);
          if (refusal) return { done: false, problem: refusal };
          const warp = nodeById(scene, id)!.name;
          session.apply(`Bind ${owner.name} to ${warp}`, (edited) => bindWarp(edited, owner.id, id), [owner.id], { autoKey: false });
          return { done: true, problem: `${owner.name} is bound to ${warp}.` };
        },
      } });
    },
    /** Bind Position: waits for a click on the object the selected chain end should follow when IK is applied. */
    pickFollow: () => {
      interrupt();
      const current = mainTool();
      if (current.kind === "pick" && current.purpose === "pick_follow") return choose(current.then);
      const units = selectionUnits(session.scene(), session.selection());
      const owner = units.length === 1 ? nodeById(session.scene(), units[0]!) : undefined;
      if (!owner) return prompt("Select one object first.");
      choose({ kind: "pick", purpose: "pick_follow", then: current.kind === "pick" ? current.then : current, request: {
        prompt: `Bind Position: click the object for ${owner.name} to follow when IK is applied; right-click or Esc stops.`,
        take: (id) => {
          const scene = session.scene();
          const picked = nodeById(scene, id);
          if (!picked || id === owner.id || ikChain(scene, owner.id).includes(id) || dependsOn(scene, id, owner.id)) {
            return { done: false, problem: "Click an object that is not in the chain and does not hang from it." };
          }
          session.apply(`Bind ${owner.name} to ${picked.name}`, (edited) => setIk(edited, owner.id, (ik) => ({ ...ik, follow: id })), [owner.id]);
          return { done: true, problem: `${owner.name} follows ${picked.name} when IK is applied.` };
        },
      } });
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
    deleteSelection: () => (subs.context() ? subs.deleteItems() : splines.context() ? splines.deleteItems()
      : lattice.context() ? prompt("An FFD's control points stay; Reset puts them back where the lattice puts them.") : deleteObjects()),
    // A particle system's particles come and go with the frames; Snapshot (Mesh) keeps them as they stand.
    convertToMesh: onSelection((ids) => {
      const kept = ids.filter((id) => session.scene().nodes.find((node) => node.id === id)?.type !== "particles");
      if (kept.length < ids.length) prompt("Particle systems are not converted; Tools > Snapshot with Mesh keeps their particles as a mesh.");
      if (kept.length) session.apply(`Convert ${describe(kept)} to Editable Mesh`, (scene) => collapseNodes(scene, kept, true));
    }),
    convertToSpline: () => splines.convert(),
    collapseStack: (id: string) => {
      interrupt();
      session.apply(`Collapse ${describe([id])}`, (scene) => collapseNodes(scene, [id]));
    },
    /** Clones in place (copies, instances or references), selected instead of the originals, as Edit > Clone does in the classic modeller. */
    cloneSelection: (mode: CloneMode = "copy") => onSelection((ids) => {
      const copies = cloneNodes(session.scene(), ids, mode).ids;
      session.apply(`Clone ${describe(ids)}`, (scene) => cloneNodes(scene, ids, mode).scene, copies);
    })(),
    /** Align and the Spacing Tool: waits for a click on the target (any object but the selected) or on the path. */
    pickForTool: (purpose: "align" | "spacing", then: (id: string) => void) => {
      interrupt();
      const ids = session.selection();
      if (ids.length === 0) return prompt("Select the objects first.");
      const current = mainTool();
      choose({ kind: "pick", purpose, then: current.kind === "pick" ? current.then : current, request: {
        prompt: purpose === "align" ? "Align: click the object to line the selection up with; right-click or Esc stops."
          : "Spacing Tool: click the path for the copies to stand along; right-click or Esc stops.",
        take: (id) => {
          const picked = nodeById(session.scene(), id);
          if (!picked || ids.includes(id)) return { done: false, problem: "Click an object that is not selected." };
          if (purpose === "spacing" && !pathOf(picked)) return { done: false, problem: `${picked.name} is not a shape, or its modifiers have made a mesh of it.` };
          then(id);
          return { done: true };
        },
      } });
    },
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
    selectAll: () => {
      interrupt();
      if (subs.context()) subs.selectAll(); else if (splines.context()) splines.selectAll(); else if (lattice.context()) lattice.selectAll();
      else session.select(session.scene().nodes.map((node) => node.id));
    },
    selectNone: () => { interrupt(); if (subs.context()) subs.selectNone(); else if (splines.context()) splines.selectNone(); else if (lattice.context()) lattice.selectNone(); else session.select([]); },
    selectInvert: () => {
      interrupt();
      if (subs.context()) return subs.selectInvert();
      if (splines.context()) return splines.selectInvert();
      if (lattice.context()) return lattice.selectInvert();
      const current = new Set(session.selection());
      session.select(session.scene().nodes.filter((node) => !current.has(node.id)).map((node) => node.id));
    },
  };
}

export type Editing = ReturnType<typeof createEditing>;
