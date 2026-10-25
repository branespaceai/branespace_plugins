/** Pure scene edits; each returns a new scene and shares every node it does not change. */
import type { ParamValue } from "../geometry/objects/params";
import { COORDINATE_LIMIT, tidy, type PrimitiveNode, type SceneNode, type Transform } from "./nodes";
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

/** Replace one primitive node; foreign nodes and unknown ids leave the scene unchanged. */
export function updatePrimitive(scene: Scene, id: string, update: (node: PrimitiveNode) => PrimitiveNode): Scene {
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (node.id !== id || node.type !== "primitive") return node;
    const next = update(node);
    if (next !== node) changed = true;
    return next;
  });
  return changed ? { ...scene, nodes } : scene;
}

export function setParam(scene: Scene, id: string, key: string, value: ParamValue): Scene {
  return updatePrimitive(scene, id, (node) => (node.params[key] === value ? node : { ...node, params: { ...node.params, [key]: value } }));
}

export function setName(scene: Scene, id: string, name: string): Scene {
  return updatePrimitive(scene, id, (node) => (node.name === name ? node : { ...node, name }));
}

export function setColor(scene: Scene, id: string, color: number): Scene {
  return updatePrimitive(scene, id, (node) => (node.color === color ? node : { ...node, color }));
}

export function setTransform(scene: Scene, id: string, transform: Transform): Scene {
  return updatePrimitive(scene, id, (node) => ({ ...node, transform }));
}

/** Move objects by a world-space offset, within the coordinate range a scene file accepts. */
export function translateNodes(scene: Scene, ids: readonly string[], offset: readonly [number, number, number]): Scene {
  if (ids.length === 0 || offset.every((value) => value === 0)) return scene;
  const moving = new Set(ids);
  const clamp = (value: number) => tidy(Math.min(COORDINATE_LIMIT, Math.max(-COORDINATE_LIMIT, value)));
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (node.type !== "primitive" || !moving.has(node.id)) return node;
    changed = true;
    const [x, y, z] = node.transform.position;
    const position = [clamp(x + offset[0]), clamp(y + offset[1]), clamp(z + offset[2])] as const;
    return { ...node, transform: { ...node.transform, position } };
  });
  return changed ? { ...scene, nodes } : scene;
}

export function primitive(scene: Scene, id: string | undefined): PrimitiveNode | undefined {
  const node = id === undefined ? undefined : scene.nodes.find((item) => item.id === id);
  return node?.type === "primitive" ? node : undefined;
}
