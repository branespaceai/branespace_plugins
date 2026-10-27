/**
 * Groups, as the classic Group menu made them. A group is a head that its members hang from. While a group is
 * closed it acts as one object: a click on any member selects the head with every member, and transforms move
 * the head, which the members follow. Open, its members are picked one by one and the head shows as a box.
 */
import { Matrix4, Vector3 } from "three";
import { addNode, removeNodes } from "../document/edits";
import { isObject, nextNodeId, type GroupNode, type SceneNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import { matrixTransform } from "../document/transforms";
import { linkNodes, relink } from "./linking";
import { ancestorsOf, descendantsOf, isWithin, nodeById, parentMatrix, parentOf, topLevel, worldMatrix } from "./links";
import { geometryCenter } from "./pivots";

export const isGroupHead = (node: SceneNode | undefined): node is GroupNode => node?.type === "group";
const isClosedGroup = (node: SceneNode | undefined): node is GroupNode => isGroupHead(node) && !node.open;
const parentNode = (scene: Scene, id: string): SceneNode | undefined => {
  const node = nodeById(scene, id);
  const parent = node && parentOf(node);
  return parent === undefined ? undefined : nodeById(scene, parent);
};

/** What a click on `id` selects: the outermost closed group around it, or else the object itself. */
export function unitOf(scene: Scene, id: string): string {
  const above = ancestorsOf(scene, id);
  for (let index = above.length - 1; index >= 0; index -= 1) if (isClosedGroup(nodeById(scene, above[index]!))) return above[index]!;
  return id;
}

/** The selection as the objects it is made of: the members of a closed group count as the group, once. */
export function selectionUnits(scene: Scene, ids: readonly string[]): string[] {
  return [...new Set(ids.map((id) => unitOf(scene, id)))];
}

/** Every node that selecting `ids` takes in: each closed group with all its members. */
export function expandUnits(scene: Scene, ids: readonly string[]): string[] {
  const out = new Set<string>();
  for (const unit of selectionUnits(scene, ids)) {
    out.add(unit);
    if (isClosedGroup(nodeById(scene, unit))) for (const member of descendantsOf(scene, unit)) out.add(member);
  }
  return [...out];
}

/** The middle of the members' geometry, or of their pivots where they have none. */
function middleOf(scene: Scene, members: readonly string[]): Vector3 {
  const low = new Vector3(Infinity, Infinity, Infinity), high = new Vector3(-Infinity, -Infinity, -Infinity);
  for (const id of members) {
    const node = nodeById(scene, id);
    if (!node || !isObject(node)) continue;
    const middle = geometryCenter(scene, node) ?? new Vector3().setFromMatrixPosition(worldMatrix(scene, id));
    low.min(middle);
    high.max(middle);
  }
  return Number.isFinite(low.x) ? low.add(high).multiplyScalar(0.5) : new Vector3();
}

/**
 * Groups the objects among `ids` under a new closed head named `name`, at the middle of their geometry and
 * turned with the world. It hangs where they all hung, if that was from the same object.
 */
export function groupNodes(scene: Scene, ids: readonly string[], name: string): { scene: Scene; id: string | undefined } {
  const members = topLevel(scene, selectionUnits(scene, ids)).filter((id) => { const node = nodeById(scene, id); return node !== undefined && isObject(node); });
  if (members.length === 0) return { scene, id: undefined };
  const parents = new Set(members.map((id) => parentOf(nodeById(scene, id)!)));
  const parent = parents.size === 1 ? [...parents][0] : undefined;
  const id = nextNodeId(scene.nodes);
  const head: GroupNode = {
    type: "group", id, name, open: false, hidden: false, frozen: false, extra: {}, ...(parent === undefined ? {} : { parent }),
    transform: { position: [0, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1] },
  };
  // The head stands at the middle, turned with the world, whatever its parent's turn and scale.
  const at = new Matrix4().makeTranslation(middleOf(scene, members));
  const above = parentMatrix(scene, head);
  const placed: GroupNode = { ...head, transform: matrixTransform(above ? above.clone().invert().multiply(at) : at) };
  return { scene: linkNodes(addNode(scene, placed), members, id).scene, id };
}

/** The group heads among the selection's objects. */
const headsAmong = (scene: Scene, ids: readonly string[]) => selectionUnits(scene, ids).filter((id) => isGroupHead(nodeById(scene, id)));

/** Ungroup: the selected groups' heads go, and their members hang where the heads hung, where they stand. */
export function ungroupNodes(scene: Scene, ids: readonly string[]): Scene {
  const heads = headsAmong(scene, ids);
  return heads.length ? removeNodes(scene, new Set(heads)) : scene;
}

/** Explode: the selected groups and every group inside them go, leaving their members. */
export function explodeNodes(scene: Scene, ids: readonly string[]): Scene {
  const heads = headsAmong(scene, ids);
  const all = new Set(heads.flatMap((head) => [head, ...descendantsOf(scene, head).filter((id) => isGroupHead(nodeById(scene, id)))]));
  return all.size ? removeNodes(scene, all) : scene;
}

/** Open the selected closed groups. */
export function openGroups(scene: Scene, ids: readonly string[]): Scene {
  return setOpen(scene, new Set(headsAmong(scene, ids).filter((id) => isClosedGroup(nodeById(scene, id)))), true);
}

/** Close the groups the selection lies in (or whose heads it holds), with the open groups inside them. */
export function closeGroups(scene: Scene, ids: readonly string[]): Scene {
  const heads = new Set<string>();
  for (const id of ids) {
    const node = nodeById(scene, id);
    const head = isGroupHead(node) && node.open ? id : ancestorsOf(scene, id).find((above) => { const group = nodeById(scene, above); return isGroupHead(group) && group.open; });
    if (head === undefined) continue;
    heads.add(head);
    for (const inner of descendantsOf(scene, head)) if (isGroupHead(nodeById(scene, inner))) heads.add(inner);
  }
  return setOpen(scene, heads, false);
}

function setOpen(scene: Scene, heads: ReadonlySet<string>, open: boolean): Scene {
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (!isGroupHead(node) || !heads.has(node.id) || node.open === open) return node;
    changed = true;
    return { ...node, open };
  });
  return changed ? { ...scene, nodes } : scene;
}

/** Attach: the selection's objects join `group` as members, where they stand; `refused` says what could not. */
export function attachNodes(scene: Scene, ids: readonly string[], group: string): { scene: Scene; refused: string[] } {
  const members = topLevel(scene, selectionUnits(scene, ids)).filter((id) => !isWithin(scene, group, id));
  const { scene: next, refused } = linkNodes(scene, members, group);
  return { scene: next, refused };
}

/** The selection's objects that are members of open groups: what Detach takes out. */
export const openMembers = (scene: Scene, ids: readonly string[]) =>
  topLevel(scene, selectionUnits(scene, ids)).filter((id) => { const head = parentNode(scene, id); return isGroupHead(head) && head.open; });

/** Detach: the selected members of open groups leave them, hanging where their groups hang; an emptied group goes. */
export function detachNodes(scene: Scene, ids: readonly string[]): Scene {
  return relink(scene, new Map(openMembers(scene, ids).map((id) => [id, parentOf(parentNode(scene, id)!)])));
}
