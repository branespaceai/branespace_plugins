/**
 * What an object shows once the rest of the scene acts on it: a particle system's particles for the frame the
 * scene stands at, then the bend of its skin, then the Ripples and Waves it is bound to, each where it stands now.
 * Viewports, renders, exports and picking all show this. Bindings to warps that are gone, or that act on other
 * kinds of object, are kept but do nothing.
 */
import { Matrix4, Vector3 } from "three";
import { isGeometry, MAX_BINDINGS, type GeometryNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import { EMPTY_MESH, renderMesh } from "../document/evaluate";
import { faceCount, type PolyMesh } from "../geometry/mesh/polymesh";
import { particleMesh } from "../geometry/particles/systems";
import { displacement, WARP_ACTS_ON, WARP_TYPES, type PlacedWarp } from "../geometry/particles/warps";
import { dependsOn, geometryMatrix, nodeById, worldMatrix } from "./links";
import { skinMesh } from "./skin";

/** The warps bound to `node` that act on its kind of object, as they stand in the world. */
export function boundWarps(scene: Scene, node: GeometryNode): PlacedWarp[] {
  const acts = node.type === "particles" ? "particles" : "geometry";
  return (node.warps ?? []).flatMap((id) => {
    const warp = nodeById(scene, id);
    return warp?.type === "warp" && WARP_ACTS_ON[warp.kind] === acts ? [{ kind: warp.kind, params: warp.params, matrix: worldMatrix(scene, id).elements }] : [];
  });
}

/** Whether the scene changes what `node` shows: particles, a skin or bound warps. */
export const actedOn = (node: GeometryNode): boolean => node.type === "particles" || node.skin !== undefined || (node.warps?.length ?? 0) > 0;

const same = (a: readonly unknown[], b: readonly unknown[]) => a.length === b.length && a.every((item, index) => item === b[index]);
const inputsOf = (warps: readonly PlacedWarp[]) => warps.flatMap((warp) => [warp.params, ...Array.from(warp.matrix)]);

/** What was made for each node from a shared object (copies share their parameters and meshes, standing apart). */
type PerNode = WeakMap<object, Map<string, { inputs: readonly unknown[]; mesh: PolyMesh }>>;
const remembered = (cache: PerNode, key: object, id: string, inputs: readonly unknown[]) => {
  const known = cache.get(key)?.get(id);
  return known && same(known.inputs, inputs) ? known.mesh : undefined;
};
const remember = (cache: PerNode, key: object, id: string, inputs: readonly unknown[], mesh: PolyMesh) => {
  let byNode = cache.get(key);
  if (!byNode) { byNode = new Map(); cache.set(key, byNode); }
  byNode.set(id, { inputs, mesh });
  return mesh;
};

const sprayed: PerNode = new WeakMap();
/** A particle system's particles at the frame the scene stands at, in its own space (the same mesh while nothing changed). */
function particlesOf(scene: Scene, node: Extract<GeometryNode, { type: "particles" }>): PolyMesh {
  const matrix = geometryMatrix(scene, node.id), warps = boundWarps(scene, node);
  const inputs = [node.kind, scene.now ?? 0, ...matrix.elements, ...inputsOf(warps)];
  return remembered(sprayed, node.params, node.id, inputs)
    ?? remember(sprayed, node.params, node.id, inputs, particleMesh(node.kind, node.params, scene.now ?? 0, matrix, warps));
}

const rippled: PerNode = new WeakMap();
/** `mesh` with each vertex moved along each bound Ripple's or Wave's Z by how far the warp lifts it there. */
function deformed(scene: Scene, node: GeometryNode, mesh: PolyMesh): PolyMesh {
  const warps = boundWarps(scene, node);
  if (warps.length === 0 || mesh.positions.length === 0) return mesh;
  const matrix = geometryMatrix(scene, node.id);
  const inputs = [...matrix.elements, ...inputsOf(warps)];
  const known = remembered(rippled, mesh, node.id, inputs);
  if (known) return known;
  const back = matrix.clone().invert();
  const placed = warps.map((warp) => {
    const world = new Matrix4().fromArray(Array.from(warp.matrix));
    return { warp, world, inverse: world.clone().invert() };
  });
  const positions = new Float32Array(mesh.positions.length);
  const point = new Vector3();
  for (let index = 0; index < positions.length; index += 3) {
    point.fromArray(mesh.positions, index).applyMatrix4(matrix);
    for (const { warp, world, inverse } of placed) {
      point.applyMatrix4(inverse);
      point.z += displacement(warp.kind, warp.params, point.x, point.y);
      point.applyMatrix4(world);
    }
    point.applyMatrix4(back).toArray(positions, index);
  }
  return remember(rippled, mesh, node.id, inputs, { ...mesh, positions });
}

/** What `node` shows, from `own` (what its stack makes): see the module comment. Itself when nothing acts on it. */
export function worldMesh(scene: Scene, node: GeometryNode, own: PolyMesh): PolyMesh {
  if (!actedOn(node)) return own;
  const base = node.type === "particles" ? particlesOf(scene, node) : own;
  return deformed(scene, node, skinMesh(scene, node, base));
}

/**
 * What renders and exports show of `node`: what they show of its stack (a particle system's is empty, its
 * particles coming after it), as the scene acts on it; undefined when that has no faces.
 */
export function shownMesh(scene: Scene, node: GeometryNode): PolyMesh | undefined {
  const mesh = worldMesh(scene, node, renderMesh(node) ?? EMPTY_MESH);
  return faceCount(mesh) > 0 ? mesh : undefined;
}

/** Why `node` cannot be bound to `warp`, or undefined when it can. */
export function bindingRefusal(scene: Scene, nodeId: string, warpId: string): string | undefined {
  const node = nodeById(scene, nodeId), warp = nodeById(scene, warpId);
  if (!node || !isGeometry(node)) return "Only objects with geometry are bound to space warps.";
  if (warp?.type !== "warp") return "Click a space warp.";
  const acts = WARP_ACTS_ON[warp.kind];
  if (acts === "particles" && node.type !== "particles") return `${WARP_TYPES[warp.kind].label} acts on particle systems only.`;
  if (acts === "geometry" && node.type === "particles") return `${WARP_TYPES[warp.kind].label} acts on surfaces, not on particle systems.`;
  if (node.warps?.includes(warpId)) return `${node.name} is bound to ${warp.name} already.`;
  if ((node.warps?.length ?? 0) >= MAX_BINDINGS) return `${node.name} is bound to ${MAX_BINDINGS} space warps already.`;
  if (dependsOn(scene, warpId, nodeId)) return `${warp.name} hangs from ${node.name}.`;
  return undefined;
}

const rebind = (scene: Scene, id: string, change: (warps: readonly string[]) => readonly string[]): Scene => ({
  ...scene, nodes: scene.nodes.map((node) => {
    if (node.id !== id || !isGeometry(node)) return node;
    const warps = change(node.warps ?? []);
    if (warps.length) return { ...node, warps };
    const { warps: _, ...rest } = node;
    return rest as GeometryNode;
  }),
});

/** Bind to Space Warp: `id` follows `warp` from now on; the scene as it was when that is refused. */
export const bindWarp = (scene: Scene, id: string, warp: string): Scene =>
  (bindingRefusal(scene, id, warp) ? scene : rebind(scene, id, (warps) => [...warps, warp]));

export const unbindWarp = (scene: Scene, id: string, warp: string): Scene => rebind(scene, id, (warps) => warps.filter((item) => item !== warp));
