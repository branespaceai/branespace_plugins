/**
 * Skin: a mesh that bends with bones. When skinned, the mesh and each bone keep where they stood (their bind
 * matrices); each vertex then follows the bones whose envelopes reach it from there to where they stand now,
 * weighted fully within Inner of a bone's segment (its pivot to its end), fading to nothing at Outer, and
 * following the nearest bone alone when none reaches it. This is the classic linear blend of envelopes, so a
 * sharply bent joint pinches a little. Any object can serve as a bone; a missing one stays where it was bound. A
 * skin imported from a file keeps the file's own weights, four bones a vertex, in place of the envelopes; a vertex
 * whose bones all went (its four shares nothing) is weighed by the envelopes.
 */
import { Matrix4, Vector3 } from "three";
import { isGeometry, type BoneNode, type GeometryNode, type Skin, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import type { PolyMesh } from "../geometry/mesh/polymesh";
import { num } from "../geometry/objects/params";
import { childrenOf, geometryMatrix, nodeById, worldMatrix } from "./links";

const ends = new WeakMap<object, Vec3>();
/** Where a bone's fin ends in its own space: at its first child bone, or Length along its X (the same array while Length stays). */
export function boneEnd(scene: Pick<Scene, "nodes">, node: BoneNode): Vec3 {
  const child = childrenOf(scene, node.id).map((id) => nodeById(scene, id)).find((item) => item?.type === "bone") as BoneNode | undefined;
  if (child) return child.transform.position;
  let end = ends.get(node.params);
  if (!end) { end = [num(node.params, "length"), 0, 0]; ends.set(node.params, end); }
  return end;
}

export const DEFAULT_ENVELOPE = { inner: 10, outer: 30 } as const;
export const MAX_SKIN_BONES = 256;

const matrix = (elements: readonly number[]) => new Matrix4().fromArray(elements as number[]);

/** Each bone's segment where it was bound, in the world: from its pivot to its end (a point for objects that are no bone). */
function segments(scene: Scene, skin: Skin): { from: Vector3; to: Vector3 }[] {
  return skin.bones.map((bone) => {
    const bind = matrix(bone.bind);
    const node = nodeById(scene, bone.node);
    const end = node?.type === "bone" ? boneEnd(scene, node) : [0, 0, 0] as const;
    return { from: new Vector3().applyMatrix4(bind), to: new Vector3(...end).applyMatrix4(bind) };
  });
}

const distanceToSegment = (point: Vector3, from: Vector3, to: Vector3) => {
  const along = to.clone().sub(from);
  const length = along.lengthSq();
  const t = length > 0 ? Math.min(1, Math.max(0, point.clone().sub(from).dot(along) / length)) : 0;
  return point.distanceTo(from.clone().addScaledVector(along, t));
};

const weighed = new WeakMap<PolyMesh, { skin: Skin; key: string; weights: Float32Array }>();

/** Whether a file's four shares of a vertex are all nothing, so the envelopes weigh it. */
const orphan = (amounts: Float32Array, vertex: number) => amounts[vertex * 4]! + amounts[vertex * 4 + 1]! + amounts[vertex * 4 + 2]! + amounts[vertex * 4 + 3]! <= 0;

/**
 * Per vertex, per bone (vertex-major), the share each bone moves it by; each vertex's shares add up to 1. Weights
 * from a file go first while they are as many as the mesh's vertices; the envelopes give them otherwise, and to
 * any vertex the file's weights leave without a bone.
 */
export function skinWeights(scene: Scene, mesh: PolyMesh, skin: Skin): Float32Array {
  const count = mesh.positions.length / 3, bones = skin.bones.length;
  const own = skin.weights?.amounts.length === count * 4 ? skin.weights : undefined;
  const orphans = own ? Array.from({ length: count }, (_, vertex) => vertex).filter((vertex) => orphan(own.amounts, vertex)) : undefined;
  const placed = own && orphans!.length === 0 ? [] : segments(scene, skin);
  const key = `${own ? "file;" : ""}${placed.map(({ to }) => to.toArray().join(",")).join(";")}`;
  const known = weighed.get(mesh);
  if (known?.skin === skin && known.key === key) return known.weights;
  const weights = new Float32Array(count * bones);
  if (own) for (let at = 0; at < count * 4; at += 1) weights[Math.floor(at / 4) * bones + own.bones[at]!]! += own.amounts[at]!;
  const bind = matrix(skin.bind);
  const point = new Vector3();
  const falloff = Math.max(1e-9, skin.outer - skin.inner);
  for (const vertex of orphans ?? Array.from({ length: count }, (_, at) => at)) {
    point.fromArray(mesh.positions, vertex * 3).applyMatrix4(bind);
    let total = 0, nearest = 0, best = Infinity;
    for (let bone = 0; bone < bones; bone += 1) {
      const distance = distanceToSegment(point, placed[bone]!.from, placed[bone]!.to);
      if (distance < best) { best = distance; nearest = bone; }
      const x = Math.min(1, Math.max(0, (skin.outer - distance) / falloff));
      const weight = distance <= skin.inner ? 1 : x * x * (3 - 2 * x);
      weights[vertex * bones + bone] = weight;
      total += weight;
    }
    if (total <= 0) { weights[vertex * bones + nearest] = 1; total = 1; }
    for (let bone = 0; bone < bones; bone += 1) weights[vertex * bones + bone]! /= total;
  }
  weighed.set(mesh, { skin, key, weights });
  return weights;
}

// By mesh, then node: copies of a skinned object share its mesh but have bones of their own.
const bent = new WeakMap<PolyMesh, Map<string, { inputs: readonly unknown[]; mesh: PolyMesh }>>();

/** `mesh` (what `node`'s stack makes) bent by its skin as the bones stand in `scene`; itself without a skin or bones. */
export function skinMesh(scene: Scene, node: GeometryNode, mesh: PolyMesh): PolyMesh {
  const skin = node.skin;
  if (!skin || skin.bones.length === 0 || mesh.positions.length === 0) return mesh;
  const now = geometryMatrix(scene, node.id);
  const worlds = skin.bones.map((bone) => (nodeById(scene, bone.node) ? worldMatrix(scene, bone.node) : undefined));
  // Where a bone ends (its Length, or its first child bone) sets how far its pull reaches (see skinWeights).
  const ends = skin.bones.map((bone) => { const owner = nodeById(scene, bone.node); return owner?.type === "bone" ? boneEnd(scene, owner) : undefined; });
  const inputs = [skin, now, ...worlds, ...ends];
  const known = bent.get(mesh)?.get(node.id);
  if (known && known.inputs.length === inputs.length && known.inputs.every((input, index) => input === inputs[index])) return known.mesh;
  const weights = skinWeights(scene, mesh, skin);
  // Each bone carries a vertex from where the mesh was bound, through its own move, back into the mesh's space now.
  const back = now.clone().invert(), bind = matrix(skin.bind);
  const moves = skin.bones.map((bone, index) => {
    const world = worlds[index];
    const turn = world ? world.clone().multiply(matrix(bone.bind).invert()) : new Matrix4();
    return back.clone().multiply(turn).multiply(bind).elements;
  });
  const positions = new Float32Array(mesh.positions.length);
  const bones = moves.length;
  for (let vertex = 0; vertex < positions.length / 3; vertex += 1) {
    const x = mesh.positions[vertex * 3]!, y = mesh.positions[vertex * 3 + 1]!, z = mesh.positions[vertex * 3 + 2]!;
    let px = 0, py = 0, pz = 0;
    for (let bone = 0; bone < bones; bone += 1) {
      const weight = weights[vertex * bones + bone]!;
      if (weight === 0) continue;
      const e = moves[bone]!;
      px += weight * (e[0]! * x + e[4]! * y + e[8]! * z + e[12]!);
      py += weight * (e[1]! * x + e[5]! * y + e[9]! * z + e[13]!);
      pz += weight * (e[2]! * x + e[6]! * y + e[10]! * z + e[14]!);
    }
    positions[vertex * 3] = px; positions[vertex * 3 + 1] = py; positions[vertex * 3 + 2] = pz;
  }
  const result: PolyMesh = { ...mesh, positions };
  if (!bent.has(mesh)) bent.set(mesh, new Map());
  bent.get(mesh)!.set(node.id, { inputs, mesh: result });
  return result;
}

const update = (scene: Scene, id: string, change: (node: GeometryNode) => GeometryNode): Scene => ({
  ...scene, nodes: scene.nodes.map((node) => (node.id === id && isGeometry(node) ? change(node) : node)),
});

/** Skin added: the mesh bound where it stands, with no bones yet. */
export const addSkin = (scene: Scene, id: string): Scene =>
  update(scene, id, (node) => (node.skin ? node : { ...node, skin: { bones: [], bind: [...geometryMatrix(scene, id).elements], ...DEFAULT_ENVELOPE } }));

/** A bone added to the skin, bound where it stands now. */
export const addSkinBone = (scene: Scene, id: string, bone: string): Scene => update(scene, id, (node) => {
  if (!node.skin || node.skin.bones.some((item) => item.node === bone) || node.skin.bones.length >= MAX_SKIN_BONES || !nodeById(scene, bone)) return node;
  return { ...node, skin: { ...node.skin, bones: [...node.skin.bones, { node: bone, bind: [...worldMatrix(scene, bone).elements] }] } };
});

/**
 * The skin without the bones `keep` turns down. A file's weights on them go to each vertex's other bones in
 * proportion; a vertex left with none keeps four shares of nothing, so the envelopes weigh it.
 */
export function skinWithout(skin: Skin, keep: (bone: Skin["bones"][number]) => boolean): Skin {
  const kept = skin.bones.map(keep);
  if (kept.every(Boolean)) return skin;
  const bones = skin.bones.filter((_, index) => kept[index]);
  const { weights, ...rest } = skin;
  // With no bone left the weights would name bones that are not there.
  if (!weights || bones.length === 0) return { ...rest, bones };
  let next = 0;
  const renumber = kept.map((on) => (on ? next++ : -1));
  const from = weights.bones, to = new Uint16Array(from.length), amounts = new Float32Array(from.length);
  for (let vertex = 0; vertex < from.length / 4; vertex += 1) {
    let sum = 0;
    for (let slot = vertex * 4; slot < vertex * 4 + 4; slot += 1) {
      const bone = renumber[from[slot]!] ?? -1;
      if (bone >= 0) { to[slot] = bone; amounts[slot] = weights.amounts[slot]!; sum += amounts[slot]!; }
    }
    if (sum > 0) for (let slot = vertex * 4; slot < vertex * 4 + 4; slot += 1) amounts[slot]! /= sum;
  }
  return { ...rest, bones, weights: { bones: to, amounts } };
}

export const removeSkinBone = (scene: Scene, id: string, bone: string): Scene =>
  update(scene, id, (node) => (node.skin ? { ...node, skin: skinWithout(node.skin, (item) => item.node !== bone) } : node));

/** The file's weights dropped: the envelopes weigh the vertices from now on. */
export const useEnvelopes = (scene: Scene, id: string): Scene => update(scene, id, (node) => {
  if (!node.skin?.weights) return node;
  const { weights: _, ...skin } = node.skin;
  return { ...node, skin };
});

/** The envelopes' reach changed; Outer never comes inside Inner. */
export const setEnvelope = (scene: Scene, id: string, inner: number, outer: number): Scene =>
  update(scene, id, (node) => (node.skin ? { ...node, skin: { ...node.skin, inner: Math.max(0, inner), outer: Math.max(Math.max(0, inner), outer) } } : node));

export const removeSkin = (scene: Scene, id: string): Scene => update(scene, id, (node) => {
  if (!node.skin) return node;
  const { skin: _, ...rest } = node;
  return rest as GeometryNode;
});
