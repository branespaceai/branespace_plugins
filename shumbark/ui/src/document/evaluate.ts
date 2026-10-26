/**
 * What a node looks like: its primitive or editable mesh, then each switched-on modifier from the bottom up.
 * Each node's latest evaluation is kept, so changing one modifier re-evaluates only it and those above it.
 */
import { BOX_MAPPING, mapMesh } from "../geometry/mesh/mapping";
import type { PolyMesh } from "../geometry/mesh/polymesh";
import { MODIFIERS } from "../geometry/modifiers/registry";
import { naturalMapping, primitiveMesh } from "../geometry/objects/primitives";
import type { GeometryNode, StackEntry } from "./nodes";

export interface Evaluation {
  readonly mesh: PolyMesh;
  /** What the panel should say about a modifier, by modifier id. */
  readonly notes: ReadonlyMap<string, string>;
}

interface Chain {
  /** What the stack starts from: the primitive's parameters or the editable mesh, by identity. */
  readonly base: object;
  readonly entries: readonly StackEntry[];
  /** The mesh after each entry, and each entry's note. */
  readonly meshes: readonly PolyMesh[];
  readonly notes: readonly (string | undefined)[];
  readonly bytes: number;
}

/** Evaluations by node id, oldest first, within a memory budget. */
const chains = new Map<string, Chain>();
const CHAIN_BYTES = 256 * 1024 * 1024;
let chainBytes = 0;
const NO_NOTES: ReadonlyMap<string, string> = new Map();
export const UNKNOWN_MODIFIER_NOTE = "A modifier from a newer release; it is kept in the file but not applied.";

/** The mesh a node's stack starts from. */
export const baseMesh = (node: GeometryNode): PolyMesh => (node.type === "mesh" ? node.mesh : primitiveMesh(node.kind, node.params));

const mapped = new WeakMap<PolyMesh, PolyMesh>();
/** A mesh with mapping coordinates: the base's natural ones (box mapping for editable meshes), kept per mesh. */
function withMapping(mesh: PolyMesh, node?: GeometryNode): PolyMesh {
  let out = mapped.get(mesh);
  if (!out) {
    out = mapMesh(mesh, node && node.type === "primitive" ? naturalMapping(node.kind) : BOX_MAPPING);
    mapped.set(mesh, out);
  }
  return out;
}

/**
 * Every evaluated mesh has mapping coordinates: the base brings its natural ones, deformers carry them, a UVW
 * Map sets them, and a stack that dropped them (MeshSmooth does) ends with box mapping.
 */
export function evaluateNode(node: GeometryNode): Evaluation {
  const base = withMapping(baseMesh(node), node);
  if (node.modifiers.length === 0) return { mesh: base, notes: NO_NOTES };
  const key = node.type === "mesh" ? node.mesh : node.params;
  const previous = chains.get(node.id);
  // Keep the longest unchanged bottom part of the stack: entries are immutable, so identity means unchanged.
  let reuse = 0;
  if (previous && previous.base === key) {
    while (reuse < node.modifiers.length && reuse < previous.entries.length && previous.entries[reuse] === node.modifiers[reuse]) reuse += 1;
  }
  const meshes = previous ? previous.meshes.slice(0, reuse) : [];
  const notes = previous ? previous.notes.slice(0, reuse) : [];
  let current = reuse > 0 ? meshes[reuse - 1]! : base;
  for (let index = reuse; index < node.modifiers.length; index += 1) {
    const entry = node.modifiers[index]!;
    let note: string | undefined;
    if (entry.type === "foreign") note = UNKNOWN_MODIFIER_NOTE;
    else if (entry.enabled) ({ mesh: current, note } = MODIFIERS[entry.kind].apply(current, entry.params));
    meshes.push(current);
    notes.push(note);
  }
  remember(node.id, { base: key, entries: node.modifiers, meshes, notes, bytes: chainSize(base, meshes) });
  const byId = new Map<string, string>();
  node.modifiers.forEach((entry, index) => { if (notes[index]) byId.set(entry.id, notes[index]!); });
  return { mesh: current.uvs ? current : withMapping(current), notes: byId };
}

export const nodeMesh = (node: GeometryNode): PolyMesh => evaluateNode(node).mesh;

function remember(id: string, chain: Chain): void {
  const old = chains.get(id);
  if (old) { chains.delete(id); chainBytes -= old.bytes; }
  chains.set(id, chain);
  chainBytes += chain.bytes;
  for (const [key, entry] of chains) {
    if (chainBytes <= CHAIN_BYTES || key === id) break;
    chains.delete(key);
    chainBytes -= entry.bytes;
  }
}

/** Bytes the chain adds beyond the cached primitive: new positions always, topology only where it changed. */
function chainSize(base: PolyMesh, meshes: readonly PolyMesh[]): number {
  let bytes = 0;
  let below = base;
  for (const mesh of meshes) {
    if (mesh !== below) {
      if (mesh.positions !== below.positions) bytes += mesh.positions.byteLength;
      if (mesh.faceVertices !== below.faceVertices) bytes += mesh.faceVertices.byteLength + mesh.faceStarts.byteLength + mesh.smoothing.byteLength;
    }
    below = mesh;
  }
  return bytes;
}
