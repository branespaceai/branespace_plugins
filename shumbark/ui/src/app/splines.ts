/**
 * Sub-object editing of the one selected editable spline: the chosen level (vertex, segment or spline), its
 * selection, and the commands on it, with Refine and Attach waiting for clicks in the viewports. As for meshes,
 * selecting is not an undo step, and the selection is checked against the shape whenever it is read.
 */
import { createEffect, createSignal } from "solid-js";
import { geometry, removeNodes } from "../document/edits";
import { collapseNodes, editSpline } from "../document/editmesh";
import { baseShape, evaluateNode } from "../document/evaluate";
import type { NodeAnimation } from "../document/animation";
import { isShapeNode, nextNodeId, nextNodeName, WIRE_COLORS, type SplineNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import type { DocumentSession } from "./session";
import {
  allItems, attachShape, breakKnots, closeSplines, deleteItems, detachSplines, divideSegments, makeFirst, outlineSplines, refineSegment,
  reverseSplines, selectedKnots, setKnotType, validItems, weldKnots, type SplineLevel,
} from "../geometry/shapes/editing";
import { SHAPE_PARAMS } from "../geometry/shapes/parametric";
import { locateKnot, type KnotType, type Shape } from "../geometry/shapes/spline";
import { geometryMatrix } from "../hierarchy/links";
import { pickSplineItems, segmentParameterAt } from "../interaction/splines";
import { isOrtho, pickAt, subObjects, type PointerTool, type SplineSubContext, type ViewportPointer } from "../interaction/tools";
import type { Overlay } from "../viewports/overlay";

const NONE: ReadonlySet<number> = new Set();
export const SPLINE_LEVELS: readonly SplineLevel[] = ["vertex", "segment", "spline"];
export const SPLINE_LABELS: Readonly<Record<SplineLevel, string>> = { vertex: "Vertex", segment: "Segment", spline: "Spline" };
export const REFINE_PROMPT = "Refine: click a segment to add a vertex there; right-click or Esc stops.";
export const ATTACH_SHAPE_PROMPT = "Attach: click a shape to join its splines to this one; right-click or Esc stops.";

/**
 * A parametric shape turned into an editable spline where it stands, its modifiers kept above, as choosing a
 * sub-object level does; its own parameters' keys go with its parameters.
 */
export function shapeToSpline(scene: Scene, id: string): Scene {
  const node = geometry(scene, id);
  if (node?.type !== "shape") return scene;
  const { kind: _, params, extraParams: __, animation, ...rest } = node;
  const shared = new Set(SHAPE_PARAMS.map((spec) => spec.key));
  let kept: NodeAnimation | undefined = animation;
  if (animation?.params) {
    const { params: tracks, ...others } = animation;
    const left = Object.fromEntries(Object.entries(tracks).filter(([key]) => shared.has(key)));
    kept = Object.keys(left).length ? { ...others, params: left } : others;
  }
  const spline: SplineNode = {
    ...rest, type: "spline", shape: baseShape(node).shape, params: Object.fromEntries(SHAPE_PARAMS.map((spec) => [spec.key, params[spec.key] ?? spec.default])), extraParams: {},
    ...(kept && Object.keys(kept).length ? { animation: kept } : {}),
  };
  return { ...scene, nodes: scene.nodes.map((item) => (item.id === id ? spline : item)) };
}

export function createSplineEditing(session: DocumentSession, prompt: (text: string) => void, interrupt: () => boolean) {
  const [state, setState] = createSignal<{ readonly node: string; readonly level: SplineLevel; readonly items: ReadonlySet<number> }>();
  /** The editable spline being edited: the one selected object, when it is one. */
  const target = (): SplineNode | undefined => {
    const ids = session.selection();
    const node = ids.length === 1 ? geometry(session.scene(), ids[0]) : undefined;
    return node?.type === "spline" ? node : undefined;
  };
  const context = (): SplineSubContext | undefined => {
    const current = state(), node = target();
    if (!current || !node || current.node !== node.id) return undefined;
    return {
      kind: "spline", node, matrix: geometryMatrix(session.scene(), node.id), level: current.level, items: validItems(node.shape, current.level, current.items),
      select: (items) => setState({ node: node.id, level: current.level, items: new Set(items) }),
    };
  };
  createEffect(() => {
    const current = state();
    if (current && current.node !== target()?.id) setState(undefined);
  });
  const level = () => context()?.level;
  const [hovered, setHovered] = createSignal<ReadonlySet<number>>(NONE);
  const hover = (pointer: ViewportPointer | undefined) => {
    const sub = context();
    const hits = sub && pointer ? pickSplineItems(sub.node, sub.level, { ...pointer, ortho: isOrtho(pointer) }, sub.matrix) : [];
    const current = hovered();
    if (hits.length !== current.size || !hits.every((hit) => current.has(hit))) setHovered(hits.length ? new Set(hits) : NONE);
  };
  const setLevel = (next: SplineLevel | undefined) => {
    interrupt();
    setHovered(NONE);
    const node = target();
    setState(next && node ? { node: node.id, level: next, items: new Set<number>() } : undefined);
    prompt(next && node ? `Editing ${SPLINE_LABELS[next].toLowerCase()} sub-objects of ${node.name}; choose the level again to stop.` : "Editing whole objects.");
  };
  /** Choose a level, or stop when it is chosen; a parametric shape becomes an editable spline first, in one undo step. */
  const editLevel = (next: SplineLevel) => {
    const ids = session.selection();
    const node = ids.length === 1 ? geometry(session.scene(), ids[0]) : undefined;
    if (!node || !isShapeNode(node)) return prompt("Select one shape to edit its vertices, segments or splines.");
    if (node.type === "spline") return setLevel(level() === next ? undefined : next);
    interrupt();
    session.apply(`Convert ${node.name} to Editable Spline`, (scene) => shapeToSpline(scene, node.id));
    setLevel(next);
    prompt(`Converted ${node.name} to an editable spline to edit its ${SPLINE_LABELS[next].toLowerCase()} sub-objects; Undo brings its parameters back.`);
  };
  /** A command on the selected sub-objects; while something is in progress it only drops that. */
  const onItems = (run: (sub: SplineSubContext) => void) => () => {
    if (interrupt()) return;
    const sub = context();
    if (sub && sub.items.size > 0) run(sub);
  };
  const change = (sub: SplineSubContext, label: string, edit: (shape: Shape) => Shape, keep = false) => {
    const changed = session.apply(label, (scene) => editSpline(scene, sub.node.id, edit));
    // Edits that add or take knots renumber them, so the selection starts afresh.
    if (changed && !keep) sub.select([]);
    return changed;
  };
  const knotsOf = (sub: SplineSubContext) => selectedKnots(sub.node.shape, sub.level, sub.items);

  /** Refine: each click on a segment adds a vertex there, keeping the curve. */
  const refineTool = (): PointerTool => ({
    down(pointer) {
      const sub = context();
      if (!sub) return false;
      const at = { ...pointer, ortho: isOrtho(pointer) };
      const segment = pickSplineItems(sub.node, "segment", at, sub.matrix)[0];
      const t = segment === undefined ? undefined : segmentParameterAt(sub.node, segment, at, sub.matrix);
      if (segment === undefined || t === undefined) { prompt(REFINE_PROMPT); return false; }
      change(sub, "Refine Segment", (shape) => refineSegment(shape, segment, t));
      prompt("Added a vertex; click another segment, or right-click to stop refining.");
      return false;
    },
    move() {}, up() {}, cancel: () => false, engaged: () => false,
  });

  /** Attach: each click on another shape joins its splines to this one, where they stand; that shape goes. */
  const attachTool = (): PointerTool => ({
    down(pointer) {
      const node = target();
      if (!node) return false;
      const scene = session.scene();
      const id = pickAt(session, pointer);
      const other = id === undefined || id === node.id ? undefined : geometry(scene, id);
      const shape = other && isShapeNode(other) ? evaluateNode(other).shape : undefined;
      if (!other || !shape) { prompt(other ? `${other.name} is not a shape, or its modifiers made a mesh of it.` : ATTACH_SHAPE_PROMPT); return false; }
      const toLocal = geometryMatrix(scene, node.id).clone().invert().multiply(geometryMatrix(scene, other.id));
      session.apply(`Attach ${other.name}`, (current) => removeNodes(editSpline(current, node.id, (own) => attachShape(own, shape.shape, toLocal)), new Set([other.id])), [node.id]);
      const current = state();
      if (current) setState({ ...current, items: new Set<number>() });
      prompt(`Attached ${other.name}; click another shape, or right-click to stop.`);
      return false;
    },
    move() {}, up() {}, cancel: () => false, engaged: () => false,
  });

  return {
    context, level, setLevel, editLevel, hover, hovered, target, refineTool, attachTool,
    overlay: (): Overlay | undefined => {
      const sub = context();
      return sub && { kind: "spline", node: sub.node, matrix: sub.matrix, level: sub.level, items: sub.items, hovered: hovered() };
    },
    toggleLevel: editLevel,
    /** Ends the level without a word, as when an FFD's control points take over. */
    stop: () => setState(undefined),
    selectAll: () => { const sub = context(); if (sub) sub.select(allItems(sub.node.shape, sub.level)); },
    selectNone: () => context()?.select([]),
    selectInvert: () => { const sub = context(); if (sub) sub.select(allItems(sub.node.shape, sub.level).filter((item) => !sub.items.has(item))); },
    deleteItems: onItems((sub) => { change(sub, `Delete ${subObjects(sub.level, sub.items.size)}`, (shape) => deleteItems(shape, sub.level, sub.items)); }),
    /** The selected vertices' type: Corner, Smooth, Bezier or Bezier Corner. */
    setType: (type: KnotType) => onItems((sub) => {
      if (sub.level !== "vertex") return;
      change(sub, `Make ${subObjects("vertex", sub.items.size)} ${type === "bezier_corner" ? "Bezier Corner" : type[0]!.toUpperCase() + type.slice(1)}`, (shape) => setKnotType(shape, sub.items, type), true);
    })(),
    weld: (threshold: number) => onItems((sub) => {
      const welded = change(sub, `Weld ${subObjects("vertex", sub.items.size)}`, (shape) => weldKnots(shape, knotsOf(sub), threshold));
      prompt(welded ? "Welded the vertices that were close enough." : "No selected vertices were close enough to weld.");
    })(),
    breakVertices: onItems((sub) => { if (sub.level === "vertex") change(sub, `Break ${subObjects("vertex", sub.items.size)}`, (shape) => breakKnots(shape, sub.items)); }),
    makeFirst: onItems((sub) => {
      if (sub.level !== "vertex") return;
      const firsts = new Map<number, number>();
      for (const knot of [...sub.items].sort((a, b) => a - b)) { const at = locateKnot(sub.node.shape, knot); if (at && !firsts.has(at.spline)) firsts.set(at.spline, knot); }
      if (!change(sub, "Make First", (shape) => [...firsts.values()].sort((a, b) => b - a).reduce(makeFirst, shape))) prompt("Make First takes a vertex of a closed spline, or the last vertex of an open one.");
    }),
    divide: (count: number) => onItems((sub) => { if (sub.level === "segment") change(sub, `Divide ${subObjects("segment", sub.items.size)}`, (shape) => divideSegments(shape, sub.items, count)); })(),
    close: onItems((sub) => { if (sub.level === "spline" && !change(sub, `Close ${subObjects("spline", sub.items.size)}`, (shape) => closeSplines(shape, sub.items), true)) prompt("The selected splines are closed already."); }),
    reverse: onItems((sub) => { if (sub.level === "spline") change(sub, `Reverse ${subObjects("spline", sub.items.size)}`, (shape) => reverseSplines(shape, sub.items), true); }),
    outline: (width: number, center: boolean) => onItems((sub) => {
      if (sub.level === "spline") change(sub, `Outline ${subObjects("spline", sub.items.size)}`, (shape) => outlineSplines(shape, sub.items, width, center));
    })(),
    detach: onItems((sub) => {
      if (sub.level !== "spline") return;
      const { rest, part } = detachSplines(sub.node.shape, sub.items);
      const id = nextNodeId(session.scene().nodes);
      const name = nextNodeName(session.scene().nodes, "Shape");
      const detached: SplineNode = { ...sub.node, id, name, shape: part, modifiers: [], extra: {}, color: WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]! };
      session.apply(`Detach ${subObjects("spline", sub.items.size)}`, (scene) => {
        const edited = editSpline(scene, sub.node.id, () => rest);
        return { ...edited, nodes: [...edited.nodes, detached] };
      });
      sub.select([]);
      prompt(`Detached the splines as ${name}.`);
    }),
    /** Convert to Editable Spline: the selected shapes' stacks baked into editable splines where they end in shapes. */
    convert: () => {
      if (interrupt()) return;
      const ids = session.selection().filter((id) => { const node = geometry(session.scene(), id); return node !== undefined && isShapeNode(node) && evaluateNode(node).shape !== undefined; });
      if (ids.length === 0) return prompt("Convert to Editable Spline takes shapes whose modifiers have not made meshes of them.");
      const names = ids.length === 1 ? geometry(session.scene(), ids[0])!.name : `${ids.length} Objects`;
      session.apply(`Convert ${names} to Editable Spline`, (scene) => collapseNodes(scene, ids));
    },
  };
}

export type SplineEditing = ReturnType<typeof createSplineEditing>;
