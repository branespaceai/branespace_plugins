/** Pure scene edits; each returns a new scene and shares every node it does not change. */
import type { ParamValue } from "../geometry/objects/params";
import { keepSpotCone } from "./lights";
import type { Material } from "./materials";
import {
  fileCoordinate, isGeometry, isObject, nextNodeId, nextNodeName, type GeometryNode, type ObjectNode, type PrimitiveNode, type SceneNode, type Transform,
} from "./nodes";
import { sameFog, sameRenderSettings, sameSky, type Environment, type GridSettings, type RenderSettings, type Scene, type Units } from "./scene";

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
  return pruneMaterials({ ...scene, nodes: scene.nodes.filter((node) => !ids.has(node.id)) });
}

/**
 * The scene keeps the materials its objects wear: a material no object wears any more leaves the library.
 * (The Material Editor keeps such a material in its slot.)
 */
function pruneMaterials(scene: Scene): Scene {
  const worn = new Set(scene.nodes.flatMap((node) => (isGeometry(node) && node.material !== undefined ? [node.material] : [])));
  return scene.materials.every((material) => worn.has(material.id)) ? scene : { ...scene, materials: scene.materials.filter((material) => worn.has(material.id)) };
}

/** Puts `material` on the geometry among `ids`; a material new to the scene joins its library. */
export function assignMaterial(scene: Scene, ids: readonly string[], material: Material): Scene {
  const known = scene.materials.some((item) => item.id === material.id);
  const withLibrary = known ? scene : { ...scene, materials: [...scene.materials, material] };
  const next = updateNodes(withLibrary, ids, (node) => (node.material === material.id ? node : { ...node, material: material.id }));
  return next === withLibrary && !known ? scene : pruneMaterials(next);
}

/** Takes the materials off the geometry among `ids`, which then shows its wire colour again. */
export function removeMaterial(scene: Scene, ids: readonly string[]): Scene {
  return pruneMaterials(updateNodes(scene, ids, (node) => {
    if (node.material === undefined) return node;
    const { material: _, ...rest } = node;
    return rest as typeof node;
  }));
}

export function updateMaterial(scene: Scene, id: string, update: (material: Material) => Material): Scene {
  let changed = false;
  const materials = scene.materials.map((material) => {
    if (material.id !== id) return material;
    const next = update(material);
    if (next !== material) changed = true;
    return next;
  });
  return changed ? { ...scene, materials } : scene;
}

export function setMaterialParam(scene: Scene, id: string, key: string, value: ParamValue): Scene {
  return updateMaterial(scene, id, (material) => (material.params[key] === value ? material : { ...material, params: { ...material.params, [key]: value } }));
}

export function setMaterialName(scene: Scene, id: string, name: string): Scene {
  return updateMaterial(scene, id, (material) => (material.name === name ? material : { ...material, name }));
}

/** The environment's colours, sky and fog; leaving `sky` or `fog` out takes it away. */
export function setEnvironment(scene: Scene, environment: Omit<Environment, "extra">): Scene {
  const current = scene.environment;
  const { background, ambient, sky, fog } = environment;
  if (background === current.background && ambient === current.ambient && sameSky(sky, current.sky) && sameFog(fog, current.fog)) return scene;
  return { ...scene, environment: { extra: current.extra, background, ambient, ...(sky ? { sky } : {}), ...(fog ? { fog } : {}) } };
}

/** The render settings; leaving `occlusionRadius` out lets the render work the radius out. */
export function setRenderSettings(scene: Scene, settings: Omit<RenderSettings, "extra">): Scene {
  const current = scene.render;
  if (sameRenderSettings(settings, current)) return scene;
  const { occlusionRadius, ...rest } = settings;
  return { ...scene, render: { ...rest, ...(occlusionRadius === undefined ? {} : { occlusionRadius }), extra: current.extra } };
}

/** Replace several objects in one pass; foreign nodes, unknown ids and unchanged objects leave the scene as it is. */
export function updateObjects(scene: Scene, ids: readonly string[], update: (node: ObjectNode) => ObjectNode): Scene {
  if (ids.length === 0) return scene;
  const chosen = new Set(ids);
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (!isObject(node) || !chosen.has(node.id)) return node;
    const next = update(node);
    if (next !== node) changed = true;
    return next;
  });
  return changed ? { ...scene, nodes } : scene;
}

export const updateObject = (scene: Scene, id: string, update: (node: ObjectNode) => ObjectNode): Scene => updateObjects(scene, [id], update);

/** Replace one node with geometry; anything else leaves the scene unchanged. */
export function updateNode(scene: Scene, id: string, update: (node: GeometryNode) => GeometryNode): Scene {
  return updateNodes(scene, [id], update);
}

/** Replace one parametric object; anything else leaves the scene unchanged. */
export function updatePrimitive(scene: Scene, id: string, update: (node: PrimitiveNode) => PrimitiveNode): Scene {
  return updateNode(scene, id, (node) => (node.type === "primitive" ? update(node) : node));
}

/** Change a parameter of a parametric object, a light or a camera. */
export function setParam(scene: Scene, id: string, key: string, value: ParamValue): Scene {
  return updateObject(scene, id, (node) => {
    if (node.type === "mesh" || node.params[key] === value) return node;
    const params = { ...node.params, [key]: value };
    return { ...node, params: node.type === "light" && node.kind === "spot" ? keepSpotCone(params, key) : params };
  });
}

export function setName(scene: Scene, id: string, name: string): Scene {
  return updateObject(scene, id, (node) => (node.name === name ? node : { ...node, name }));
}

export function setColor(scene: Scene, id: string, color: number): Scene {
  return updateNode(scene, id, (node) => (node.color === color ? node : { ...node, color }));
}

export function setTransform(scene: Scene, id: string, transform: Transform): Scene {
  return updateObject(scene, id, (node) => ({ ...node, transform }));
}

/** Replace several nodes with geometry in one pass; anything else is left alone. */
export function updateNodes(scene: Scene, ids: readonly string[], update: (node: GeometryNode) => GeometryNode): Scene {
  return updateObjects(scene, ids, (node) => (isGeometry(node) ? update(node) : node));
}

/** Move objects by a world-space offset, within the coordinate range a scene file accepts. */
export function translateNodes(scene: Scene, ids: readonly string[], offset: readonly [number, number, number]): Scene {
  if (offset.every((value) => value === 0)) return scene;
  return updateObjects(scene, ids, (node) => {
    const [x, y, z] = node.transform.position;
    const position = [fileCoordinate(x + offset[0]), fileCoordinate(y + offset[1]), fileCoordinate(z + offset[2])] as const;
    return { ...node, transform: { ...node.transform, position } };
  });
}

/** Hide or show, freeze or unfreeze objects. */
export function setFlag(scene: Scene, ids: readonly string[], flag: "hidden" | "frozen", value: boolean): Scene {
  return updateObjects(scene, ids, (node) => (node[flag] === value ? node : { ...node, [flag]: value }));
}

/** Copies with fresh ids and the next free names (Box001 gives Box002), added after the existing nodes. */
export function cloneNodes(scene: Scene, ids: readonly string[]): { scene: Scene; ids: string[] } {
  const chosen = new Set(ids);
  const nodes = [...scene.nodes];
  const copies: string[] = [];
  for (const node of scene.nodes) {
    if (!isObject(node) || !chosen.has(node.id)) continue;
    const id = nextNodeId(nodes);
    nodes.push({ ...node, id, name: nextNodeName(nodes, node.name.replace(/\d+$/, "")) });
    copies.push(id);
  }
  return copies.length ? { scene: { ...scene, nodes }, ids: copies } : { scene, ids: [] };
}

export function object(scene: Scene, id: string | undefined): ObjectNode | undefined {
  const node = id === undefined ? undefined : scene.nodes.find((item) => item.id === id);
  return node && isObject(node) ? node : undefined;
}

export function geometry(scene: Scene, id: string | undefined): GeometryNode | undefined {
  const node = id === undefined ? undefined : scene.nodes.find((item) => item.id === id);
  return node && isGeometry(node) ? node : undefined;
}

export function primitive(scene: Scene, id: string | undefined): PrimitiveNode | undefined {
  const node = id === undefined ? undefined : scene.nodes.find((item) => item.id === id);
  return node?.type === "primitive" ? node : undefined;
}
