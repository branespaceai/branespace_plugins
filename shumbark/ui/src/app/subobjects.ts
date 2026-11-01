/**
 * Sub-object editing of the one selected editable mesh: the chosen level (vertex, edge, polygon or element),
 * its selection, and the commands on it. Selecting sub-objects is not an undo step; their indices are checked
 * against the mesh whenever they are read, so an undo that changes the topology never leaves a stale selection.
 */
import { createEffect, createSignal } from "solid-js";
import { geometry } from "../document/edits";
import { geometryMatrix } from "../hierarchy/links";
import { collapseNodes, detachFaces, editMesh } from "../document/editmesh";
import type { MeshNode } from "../document/nodes";
import type { DocumentSession } from "./session";
import {
  collapseVertices, edgeKey, flipFaces, removeFaces, selectedFaces, selectedVertices, weldVertices, type SubLevel,
} from "../geometry/mesh/editing";
import { faceCount, uniqueEdges, vertexCount, type PolyMesh } from "../geometry/mesh/polymesh";
import { pickSubObjects } from "../interaction/subobjects";
import { subObjects, type MeshSubContext, type ViewportPointer } from "../interaction/tools";
import type { Overlay } from "../viewports/overlay";

const NONE: ReadonlySet<number> = new Set();

export const SUB_LEVELS: readonly SubLevel[] = ["vertex", "edge", "polygon", "element"];
export const SUB_LABELS: Readonly<Record<SubLevel, string>> = { vertex: "Vertex", edge: "Edge", polygon: "Polygon", element: "Element" };

const edgeSets = new WeakMap<PolyMesh, Set<number>>();
function edgesOf(mesh: PolyMesh): Set<number> {
  let keys = edgeSets.get(mesh);
  if (!keys) {
    const pairs = uniqueEdges(mesh);
    keys = new Set();
    for (let index = 0; index < pairs.length; index += 2) keys.add(edgeKey(pairs[index]!, pairs[index + 1]!));
    edgeSets.set(mesh, keys);
  }
  return keys;
}

/** Every sub-object of a level, for Select All and Select Invert. */
export function allSubObjects(mesh: PolyMesh, level: SubLevel): number[] {
  if (level === "vertex") return Array.from({ length: vertexCount(mesh) }, (_, index) => index);
  if (level === "edge") return [...edgesOf(mesh)];
  return Array.from({ length: faceCount(mesh) }, (_, index) => index);
}

/** The items that still exist in the mesh; the same set when all do. */
function valid(mesh: PolyMesh, level: SubLevel, items: ReadonlySet<number>): ReadonlySet<number> {
  const limit = level === "vertex" ? vertexCount(mesh) : faceCount(mesh);
  const keep = level === "edge" ? (item: number) => edgesOf(mesh).has(item) : (item: number) => item < limit;
  for (const item of items) if (!keep(item)) return new Set([...items].filter(keep));
  return items;
}

export function createSubObjects(session: DocumentSession, prompt: (text: string) => void, interrupt: () => boolean) {
  const [state, setState] = createSignal<{ readonly node: string; readonly level: SubLevel; readonly items: ReadonlySet<number> }>();
  /** The editable mesh sub-object editing works on: the one selected object, when it is an editable mesh. */
  const target = (): MeshNode | undefined => {
    const ids = session.selection();
    const node = ids.length === 1 ? geometry(session.scene(), ids[0]) : undefined;
    return node?.type === "mesh" ? node : undefined;
  };
  const context = (): MeshSubContext | undefined => {
    const current = state(), node = target();
    if (!current || !node || current.node !== node.id) return undefined;
    return {
      node, matrix: geometryMatrix(session.scene(), node.id), level: current.level, items: valid(node.mesh, current.level, current.items),
      select: (items) => setState({ node: node.id, level: current.level, items: new Set(items) }),
    };
  };
  // Editing ends once its object is no longer the one selected editable mesh, as after another selection or an
  // undone conversion; it does not come back by itself when the object becomes a mesh again.
  createEffect(() => {
    const current = state();
    if (current && current.node !== target()?.id) setState(undefined);
  });
  const level = () => context()?.level;
  const [hovered, setHovered] = createSignal<ReadonlySet<number>>(NONE);
  /** What a click at the pointer would pick, for the overlay to highlight; nothing without a pointer. */
  const hover = (pointer: ViewportPointer | undefined) => {
    const sub = context();
    const hits = sub && pointer ? pickSubObjects(sub.node, sub.level, { ...pointer, ortho: pointer.state.kind === "ortho" }, sub.matrix) : [];
    const current = hovered();
    if (hits.length !== current.size || !hits.every((hit) => current.has(hit))) setHovered(hits.length ? new Set(hits) : NONE);
  };
  const setLevel = (next: SubLevel | undefined) => {
    interrupt();
    setHovered(NONE);
    const node = target();
    setState(next && node ? { node: node.id, level: next, items: new Set<number>() } : undefined);
    prompt(next && node ? `Editing ${SUB_LABELS[next].toLowerCase()} sub-objects of ${node.name}; choose the level again to stop.` : "Editing whole objects.");
  };
  /** A command on the selected sub-objects; while something is in progress it only drops that. */
  const onItems = (run: (sub: MeshSubContext) => void) => () => {
    if (interrupt()) return;
    const sub = context();
    if (sub && sub.items.size > 0) run(sub);
  };
  const clear = (sub: MeshSubContext) => sub.select([]);

  /**
   * The level keys (1, 2, 4, 5) and level buttons: choose a level, or stop when it is already chosen. A
   * parametric object becomes an editable mesh first, as one undo step, so its parts can be edited at once; a
   * particle system does not, as Convert to Editable Mesh leaves it as it is.
   */
  const editLevel = (next: SubLevel) => {
    const ids = session.selection();
    const node = ids.length === 1 ? geometry(session.scene(), ids[0]) : undefined;
    if (!node) return prompt("Select one object to edit its vertices, edges, polygons or elements.");
    if (node.type === "particles") return prompt("A particle system has no parts to edit; Tools > Snapshot with Mesh keeps its particles as a mesh.");
    if (node.type === "mesh") return setLevel(level() === next ? undefined : next);
    interrupt();
    session.apply(`Convert ${node.name} to Editable Mesh`, (scene) => collapseNodes(scene, [node.id]));
    setLevel(next);
    prompt(`Converted ${node.name} to an editable mesh to edit its ${SUB_LABELS[next].toLowerCase()} sub-objects; Undo brings its parameters back.`);
  };

  return {
    context, level, setLevel, editLevel, hover, hovered,
    /** What the viewports draw over the mesh being edited. */
    overlay: (): Overlay | undefined => {
      const sub = context();
      return sub && { node: sub.node, matrix: sub.matrix, level: sub.level, items: sub.items, hovered: hovered() };
    },
    toggleLevel: editLevel,
    /** Ends the level without a word, as when an FFD's control points take over. */
    stop: () => setState(undefined),
    selectAll: () => { const sub = context(); if (sub) sub.select(allSubObjects(sub.node.mesh, sub.level)); },
    selectNone: () => context()?.select([]),
    selectInvert: () => {
      const sub = context();
      if (sub) sub.select(allSubObjects(sub.node.mesh, sub.level).filter((item) => !sub.items.has(item)));
    },
    /** Delete removes the selected polygons, or those that use the selected vertices or edges. */
    deleteItems: onItems((sub) => {
      const faces = selectedFaces(sub.node.mesh, sub.level, sub.items);
      session.apply(`Delete ${subObjects(sub.level, sub.items.size)}`, (scene) => editMesh(scene, sub.node.id, (mesh) => removeFaces(mesh, faces)));
      clear(sub);
    }),
    detach: onItems((sub) => {
      const faces = selectedFaces(sub.node.mesh, sub.level, sub.items);
      const result = detachFaces(session.scene(), sub.node.id, faces);
      if (!result.id) return;
      session.apply(`Detach ${subObjects("polygon", faces.size)}`, (scene) => detachFaces(scene, sub.node.id, faces).scene);
      clear(sub);
      prompt(`Detached the polygons as ${session.scene().nodes.find((node) => node.id === result.id)?.name ?? "a new object"}.`);
    }),
    weld: (threshold: number) => {
      if (interrupt()) return;
      const sub = context();
      if (!sub || sub.items.size === 0) return;
      const vertices = selectedVertices(sub.node.mesh, sub.level, sub.items);
      const changed = session.apply(`Weld ${subObjects("vertex", vertices.length)}`, (scene) => editMesh(scene, sub.node.id, (mesh) => weldVertices(mesh, vertices, threshold)));
      if (changed) clear(sub);
      prompt(changed ? "Welded the vertices that were close enough." : "No selected vertices were close enough to weld.");
    },
    collapse: onItems((sub) => {
      const vertices = selectedVertices(sub.node.mesh, sub.level, sub.items);
      if (session.apply(`Collapse ${subObjects("vertex", vertices.length)}`, (scene) => editMesh(scene, sub.node.id, (mesh) => collapseVertices(mesh, vertices)))) clear(sub);
    }),
    flip: onItems((sub) => {
      const faces = selectedFaces(sub.node.mesh, sub.level, sub.items);
      session.apply(`Flip ${subObjects("polygon", faces.size)}`, (scene) => editMesh(scene, sub.node.id, (mesh) => flipFaces(mesh, faces)));
    }),
    /** The polygons the selection names, for the extrusions the panel drives. */
    faces: () => { const sub = context(); return sub ? selectedFaces(sub.node.mesh, sub.level, sub.items) : new Set<number>(); },
  };
}

export type SubObjects = ReturnType<typeof createSubObjects>;
