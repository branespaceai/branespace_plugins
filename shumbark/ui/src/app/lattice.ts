/**
 * Editing an FFD's control points: the one selected object's current stack entry, while that is an FFD with its
 * Control Points level chosen. The points are picked and moved like an editable mesh's vertices, as a mesh of
 * points standing where the lattice puts them; selecting them is not an undo step, moving them is. The level
 * ends when the object or its current stack entry changes.
 */
import { createEffect, createMemo, createSignal } from "solid-js";
import { geometry } from "../document/edits";
import { stackPoints } from "../document/evaluate";
import type { MeshNode } from "../document/nodes";
import { moveLatticePoints } from "../document/stack";
import { latticeBox, latticeEdges, latticePoints } from "../geometry/modifiers/ffd";
import { FFD_SIDES } from "../geometry/modifiers/registry";
import { geometryMatrix } from "../hierarchy/links";
import { pickSubObjects } from "../interaction/subobjects";
import type { LatticeSubContext, ViewportPointer } from "../interaction/tools";
import type { Overlay } from "../viewports/overlay";
import type { StackEntries } from "./editing";
import type { DocumentSession } from "./session";

const NONE: ReadonlySet<number> = new Set();

export function createLatticeEditing(session: DocumentSession, stack: StackEntries, prompt: (text: string) => void, interrupt: () => boolean) {
  const [state, setState] = createSignal<{ readonly node: string; readonly modifier: string; readonly items: ReadonlySet<number> }>();
  /** The selected object's current stack entry, when that is an FFD. */
  const target = createMemo(() => {
    const ids = session.selection();
    const node = ids.length === 1 ? geometry(session.scene(), ids[0]) : undefined;
    const entry = node?.modifiers.find((item) => item.id === stack.current(node));
    const sides = entry?.type === "modifier" ? FFD_SIDES[entry.kind] : undefined;
    return node && entry?.type === "modifier" && sides ? { node, modifier: entry, sides } : undefined;
  });
  const context = createMemo((): LatticeSubContext | undefined => {
    const current = state(), found = target();
    if (!current || !found || current.node !== found.node.id || current.modifier !== found.modifier.id) return undefined;
    const { node, modifier, sides } = found;
    const positions = latticePoints(latticeBox(stackPoints(node, modifier.id)), sides, modifier.lattice);
    return {
      kind: "lattice", level: "point", items: current.items, matrix: geometryMatrix(session.scene(), node.id),
      node: { ...node, mesh: { positions, faceStarts: new Uint32Array(1), faceVertices: new Uint32Array(0), smoothing: new Uint32Array(0) } } as unknown as MeshNode,
      select: (items) => setState({ ...current, items: new Set(items) }),
      transform: (scene, indices, local) => moveLatticePoints(scene, node.id, modifier.id, indices, local),
    };
  });
  createEffect(() => { if (state() && !context()) setState(undefined); });
  const [hovered, setHovered] = createSignal<ReadonlySet<number>>(NONE);
  const all = () => Array.from({ length: (target()?.sides ?? 0) ** 3 }, (_, index) => index);

  return {
    context,
    /** Whether the current stack entry is an FFD, so the level can be chosen. */
    available: () => target() !== undefined,
    on: () => context() !== undefined,
    /** Choose the Control Points level, or stop when it is chosen. */
    toggle: () => {
      interrupt();
      setHovered(NONE);
      const found = target();
      if (state() || !found) { setState(undefined); prompt("Editing whole objects."); return; }
      setState({ node: found.node.id, modifier: found.modifier.id, items: NONE });
      prompt(`Editing the control points of ${found.node.name}'s ${found.sides}x${found.sides}x${found.sides} lattice; choose Control Points again to stop.`);
    },
    stop: () => setState(undefined),
    hover: (pointer: ViewportPointer | undefined) => {
      const sub = context();
      const hits = sub && pointer ? pickSubObjects(sub.node, "vertex", { ...pointer, ortho: pointer.state.kind === "ortho" }, sub.matrix) : [];
      const current = hovered();
      if (hits.length !== current.size || !hits.every((hit) => current.has(hit))) setHovered(hits.length ? new Set(hits) : NONE);
    },
    overlay: (): Overlay | undefined => {
      const sub = context(), found = target();
      return sub && found && { node: sub.node, matrix: sub.matrix, level: "vertex", items: sub.items, hovered: hovered(), wires: latticeEdges(found.sides) };
    },
    selectAll: () => context()?.select(all()),
    selectNone: () => context()?.select([]),
    selectInvert: () => { const sub = context(); sub?.select(all().filter((item) => !sub.items.has(item))); },
  };
}

export type LatticeEditing = ReturnType<typeof createLatticeEditing>;
