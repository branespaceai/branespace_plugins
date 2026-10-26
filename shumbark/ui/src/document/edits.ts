/** Pure scene edits; each returns a new scene and shares every node it does not change. */
import type { ParamValue } from "../geometry/objects/params";
import { fileCoordinate, isGeometry, nextNodeId, nextNodeName, type GeometryNode, type PrimitiveNode, type SceneNode, type Transform } from "./nodes";
import type { GridSettings, Scene, Units } from "./scene";

export function setSettings(scene: Scene, settings: { name: string; units: Units; grid: GridSettings }): Scene {
  const { name, units, grid } = settings;
  if (name === scene.name && units === scene.units && grid.spacing === scene.grid.spacing && grid.majorEvery === scene.grid.majorEvery) return scene;
  return { ...scene, name, units, grid };
}

export function addNode(scene: Scene, node: SceneNode): Scene {
  return { ...scene, nodes: [...scene.nodes, node] };
}

export function removeNodes(scene: Scene, ids: ReadonlySet<string>): Scene {
  if (!scene.nodes.some((node) => ids.has(node.id))) return scene;
  return { ...scene, nodes: scene.nodes.filter((node) => !ids.has(node.id)) };
}

/** Replace one node with geometry; foreign nodes and unknown ids leave the scene unchanged. */
export function updateNode(scene: Scene, id: string, update: (node: GeometryNode) => GeometryNode): Scene {
  return updateNodes(scene, [id], update);
}

/** Replace one parametric object; anything else leaves the scene unchanged. */
export function updatePrimitive(scene: Scene, id: string, update: (node: PrimitiveNode) => PrimitiveNode): Scene {
  return updateNode(scene, id, (node) => (node.type === "primitive" ? update(node) : node));
}

export function setParam(scene: Scene, id: string, key: string, value: ParamValue): Scene {
  return updatePrimitive(scene, id, (node) => (node.params[key] === value ? node : { ...node, params: { ...node.params, [key]: value } }));
}

export function setName(scene: Scene, id: string, name: string): Scene {
  return updateNode(scene, id, (node) => (node.name === name ? node : { ...node, name }));
}

export function setColor(scene: Scene, id: string, color: number): Scene {
  return updateNode(scene, id, (node) => (node.color === color ? node : { ...node, color }));
}

export function setTransform(scene: Scene, id: string, transform: Transform): Scene {
  return updateNode(scene, id, (node) => ({ ...node, transform }));
}

/** Replace several nodes with geometry in one pass; the scene is unchanged when no node changes. */
export function updateNodes(scene: Scene, ids: readonly string[], update: (node: GeometryNode) => GeometryNode): Scene {
  if (ids.length === 0) return scene;
  const chosen = new Set(ids);
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (!isGeometry(node) || !chosen.has(node.id)) return node;
    const next = update(node);
    if (next !== node) changed = true;
    return next;
  });
  return changed ? { ...scene, nodes } : scene;
}

/** Move objects by a world-space offset, within the coordinate range a scene file accepts. */
export function translateNodes(scene: Scene, ids: readonly string[], offset: readonly [number, number, number]): Scene {
  if (offset.every((value) => value === 0)) return scene;
  return updateNodes(scene, ids, (node) => {
    const [x, y, z] = node.transform.position;
    const position = [fileCoordinate(x + offset[0]), fileCoordinate(y + offset[1]), fileCoordinate(z + offset[2])] as const;
    return { ...node, transform: { ...node.transform, position } };
  });
}

/** Hide or show, freeze or unfreeze objects. */
export function setFlag(scene: Scene, ids: readonly string[], flag: "hidden" | "frozen", value: boolean): Scene {
  return updateNodes(scene, ids, (node) => (node[flag] === value ? node : { ...node, [flag]: value }));
}

/** Copies with fresh ids and the next free names (Box001 gives Box002), added after the existing nodes. */
export function cloneNodes(scene: Scene, ids: readonly string[]): { scene: Scene; ids: string[] } {
  const chosen = new Set(ids);
  const nodes = [...scene.nodes];
  const copies: string[] = [];
  for (const node of scene.nodes) {
    if (!isGeometry(node) || !chosen.has(node.id)) continue;
    const id = nextNodeId(nodes);
    nodes.push({ ...node, id, name: nextNodeName(nodes, node.name.replace(/\d+$/, "")) });
    copies.push(id);
  }
  return copies.length ? { scene: { ...scene, nodes }, ids: copies } : { scene, ids: [] };
}

export function geometry(scene: Scene, id: string | undefined): GeometryNode | undefined {
  const node = id === undefined ? undefined : scene.nodes.find((item) => item.id === id);
  return node && isGeometry(node) ? node : undefined;
}

export function primitive(scene: Scene, id: string | undefined): PrimitiveNode | undefined {
  const node = id === undefined ? undefined : scene.nodes.find((item) => item.id === id);
  return node?.type === "primitive" ? node : undefined;
}
