/** Pure scene edits; each returns a new scene and shares every node it does not change. */
import { text, type ParamValue } from "../geometry/objects/params";
import { releaseFor, targetsOf, withTargets } from "../hierarchy/controllers";
import { dropEmptyGroups, relink } from "../hierarchy/linking";
import { ancestorsOf, parentOf } from "../hierarchy/links";
import { skinWithout } from "../hierarchy/skin";
import { profileGrid, type LightProfile } from "../textures/ies";
import { fitIntensity, keepLightUnits, keepSpotCone, targetName } from "./lights";
import { namedMaterials, type Material } from "./materials";
import {
  isGeometry, isObject, nextNodeId, nextNodeName, type GeometryNode, type Instance, type LoftNode, type ObjectNode, type PrimitiveNode, type SceneNode, type Transform,
} from "./nodes";
import { sameEnvironment, sameRenderSettings, type Environment, type GridSettings, type RenderSettings, type Scene, type Units } from "./scene";

export function setSettings(scene: Scene, settings: { name: string; units: Units; grid: GridSettings }): Scene {
  const { name, units, grid } = settings;
  if (name === scene.name && units === scene.units && grid.spacing === scene.grid.spacing && grid.majorEvery === scene.grid.majorEvery) return scene;
  return { ...scene, name, units, grid };
}

export function addNode(scene: Scene, node: SceneNode): Scene {
  return { ...scene, nodes: [...scene.nodes, node] };
}

/**
 * Deletes the nodes among `ids`, with the targets of the lights and cameras among them, and the lights and
 * cameras whose targets are among them. What hung from a deleted node hangs from the nearest node above it that
 * stays, where it stands; what followed or looked at one loses that controller, where it stands; and a group
 * whose members all went goes too.
 */
export function removeNodes(scene: Scene, chosen: ReadonlySet<string>): Scene {
  if (!scene.nodes.some((node) => chosen.has(node.id))) return scene;
  const ids = withTargets(scene, chosen);
  const orphans = new Map<string, string | undefined>();
  const left = new Set<string>();
  for (const node of scene.nodes) {
    const parent = parentOf(node);
    if (parent === undefined || !ids.has(parent)) continue;
    if (ids.has(node.id)) continue;
    orphans.set(node.id, ancestorsOf(scene, node.id).find((above) => !ids.has(above)));
  }
  for (const id of ids) {
    const node = scene.nodes.find((item) => item.id === id);
    const parent = node && parentOf(node);
    if (parent !== undefined && !ids.has(parent)) left.add(parent);
  }
  const relinked = relink(scene, orphans);
  // Group heads the deletion leaves empty go too, so references are let go of against everything that went.
  const remaining = dropEmptyGroups({ ...relinked, nodes: relinked.nodes.filter((node) => !ids.has(node.id)) }, left);
  const kept = new Set(remaining.nodes.map((node) => node.id));
  const gone = new Set(scene.nodes.map((node) => node.id).filter((id) => !kept.has(id)));
  const selectionSets = remaining.selectionSets.map((set) => (set.nodes.some((id) => gone.has(id)) ? { ...set, nodes: set.nodes.filter((id) => !gone.has(id)) } : set));
  return releaseFor(scene, gone)(pruneMaterials({ ...remaining, selectionSets, nodes: remaining.nodes.map((node) => forget(node, gone)) }));
}

/**
 * `node` without its references to the deleted `ids`: the object an IK chain's end follows, skin bones, space warp
 * bindings and the shapes a loft follows (it keeps its copies of them). Ids are given out again, so a reference left
 * behind would reach a later object; named selection sets let go of them too (see removeNodes).
 */
function forget(node: SceneNode, ids: ReadonlySet<string>): SceneNode {
  if (isObject(node) && node.ik?.follow !== undefined && ids.has(node.ik.follow)) {
    const { follow: _, ...ik } = node.ik;
    node = { ...node, ik } as SceneNode;
  }
  if (!isGeometry(node)) return node;
  let next: GeometryNode = node;
  if (next.skin?.bones.some((bone) => ids.has(bone.node))) next = { ...next, skin: skinWithout(next.skin, (bone) => !ids.has(bone.node)) };
  if (next.warps?.some((id) => ids.has(id))) {
    const warps = next.warps.filter((id) => !ids.has(id));
    if (warps.length) next = { ...next, warps };
    else { const { warps: _, ...rest } = next; next = rest as GeometryNode; }
  }
  if (next.type === "loft") {
    const loose = <S extends { readonly node?: string }>(source: S): S => {
      if (source.node === undefined || !ids.has(source.node)) return source;
      const { node: _, ...rest } = source;
      return rest as S;
    };
    const path = loose(next.path), sections = next.sections.map(loose);
    if (path !== next.path || sections.some((section, index) => section !== (next as LoftNode).sections[index])) next = { ...next, path, sections };
  }
  return next;
}

/**
 * The scene keeps the materials its objects wear: a material no object wears any more leaves the library.
 * (The Material Editor keeps such a material in its slot.)
 */
function pruneMaterials(scene: Scene): Scene {
  const worn = new Set(scene.nodes.flatMap((node) => (isGeometry(node) && node.material !== undefined ? [node.material] : [])));
  // What a worn Multi/Sub-Object names stays too.
  for (const material of scene.materials) if (worn.has(material.id)) for (const id of namedMaterials(material).slice(1)) worn.add(id);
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
  const { background, ambient, sky, fog, hdri } = environment;
  const next = { background, ambient, ...(sky ? { sky } : {}), ...(fog ? { fog } : {}), ...(hdri ? { hdri } : {}) };
  return sameEnvironment({ ...next, extra: {} }, { ...current, extra: {} }) ? scene : { ...scene, environment: { extra: current.extra, ...next } };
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
    if (node.type === "mesh" || node.type === "group" || node.type === "target" || node.params[key] === value) return node;
    const params = { ...node.params, [key]: value };
    if (node.type !== "light") return { ...node, params };
    const coned = node.kind === "spot" ? keepSpotCone(params, key) : params;
    return { ...node, params: keepLightUnits(node.kind, node.params, coned, key, profileGrid(node.profile)?.flux) };
  });
}

/**
 * Gives an omni or spot light a light profile, or takes its profile away. A light in candela or lumens takes the
 * profile's own intensity in them, so that it shines as the fixture the file measured.
 */
export function setLightProfile(scene: Scene, id: string, profile: LightProfile | undefined): Scene {
  return updateObject(scene, id, (node) => {
    if (node.type !== "light" || (node.kind !== "omni" && node.kind !== "spot") || node.profile?.sha256 === profile?.sha256) return node;
    const { profile: _, ...rest } = node;
    if (!profile) return rest;
    const grid = profileGrid(profile), units = text(node.params, "units");
    const intensity = !grid ? undefined : units === "candela" ? grid.peak : units === "lumens" ? grid.peak * grid.flux : undefined;
    return { ...rest, profile, ...(intensity === undefined ? {} : { params: { ...node.params, intensity: fitIntensity(intensity) } }) };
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

/** Hide or show, freeze or unfreeze objects. */
export function setFlag(scene: Scene, ids: readonly string[], flag: "hidden" | "frozen", value: boolean): Scene {
  return updateObjects(scene, ids, (node) => (node[flag] === value ? node : { ...node, [flag]: value }));
}

/**
 * Copies with fresh ids and the next free names (Box001 gives Box002), added after the existing nodes. A copy
 * hangs from the copy of its parent when both are copied, and else from the original's parent. A copy shares
 * nothing; an instance or a reference joins its original's instances (see Instance in nodes.ts), a group of
 * them starting with the original, and an instance of a reference is a reference too.
 */
export function cloneNodes(scene: Scene, ids: readonly string[], mode: CloneMode = "copy"): { scene: Scene; ids: string[]; originals: string[] } {
  // A light or camera's target is cloned with it.
  const chosen = new Set([...ids, ...targetsOf(scene, ids)]);
  const nodes = [...scene.nodes];
  const copies: string[] = [];
  const copyOf = new Map<string, string>();
  const originals: ObjectNode[] = [];
  for (const node of scene.nodes) {
    if (!isObject(node) || !chosen.has(node.id)) continue;
    const id = nextNodeId(nodes);
    // Each copy keeps its original's parent until every copy has an id; then copied parents' copies take over.
    const { instance: _, ...own } = node as ObjectNode & { instance?: Instance };
    nodes.push({ ...own, id, name: nextNodeName(nodes, node.name.replace(/\d+$/, "")) } as ObjectNode);
    copyOf.set(node.id, id);
    originals.push(node);
    copies.push(id);
  }
  if (copies.length === 0) return { scene, ids: [], originals: [] };
  const start = scene.nodes.length;
  originals.forEach((node, index) => {
    const copy = nodes[start + index] as ObjectNode;
    const parent = node.parent === undefined ? undefined : copyOf.get(node.parent);
    // Controllers follow or look at the copies of what was cloned with them.
    const motion = node.motion && Object.fromEntries(Object.entries(node.motion).map(([slot, controller]) => [slot, copyOf.has(controller!.node) ? { ...controller!, node: copyOf.get(controller!.node)! } : controller]));
    nodes[start + index] = { ...copy, ...(parent !== undefined ? { parent } : {}), ...(motion ? { motion } : {}) };
  });
  // A cloned target takes the name of its clone's light or camera: Camera002.Target.
  originals.forEach((node, index) => {
    const look = node.type === "light" || node.type === "camera" ? node.motion?.rotation?.node : undefined;
    const target = look === undefined ? undefined : copyOf.get(look);
    const at = target === undefined ? -1 : nodes.findIndex((item) => item.id === target);
    if (at >= 0 && nodes[at]!.type === "target") nodes[at] = { ...nodes[at] as ObjectNode, name: targetName(nodes[start + index]!.name) };
  });
  if (mode !== "copy") {
    originals.forEach((node, index) => {
      if (node.type === "group" || node.type === "target") return;
      const group = node.instance?.group ?? node.id;
      const reference = mode === "reference" || node.instance?.reference === true;
      if (!node.instance) nodes[scene.nodes.indexOf(node)] = { ...node, instance: { group } };
      nodes[start + index] = { ...nodes[start + index] as ObjectNode, instance: { group, ...(reference ? { reference: true } : {}) } } as ObjectNode;
    });
  }
  return { scene: { ...scene, nodes }, ids: copies, originals: originals.map((node) => node.id) };
}

/** How Clone makes its copies: copies of their own, instances that share all they are made of, or references that share their base object. */
export type CloneMode = "copy" | "instance" | "reference";

const instanceOf = (node: SceneNode) => (isObject(node) && node.type !== "group" && node.type !== "target" ? node.instance : undefined);
const withoutInstance = (node: SceneNode): SceneNode => {
  const { instance: _, ...rest } = node as ObjectNode & { instance?: Instance };
  return rest as SceneNode;
};

/** The other objects `id` shares with: its instances and references. */
export function instancesOf(scene: Scene, id: string): string[] {
  const node = scene.nodes.find((item) => item.id === id);
  const own = node && instanceOf(node);
  return own ? scene.nodes.filter((node) => node.id !== id && instanceOf(node)?.group === own.group).map((node) => node.id) : [];
}

/** Make Unique: the objects among `ids` stop sharing with their instances; a group left with one member ends. */
export function makeUnique(scene: Scene, ids: readonly string[]): Scene {
  const chosen = new Set(ids);
  if (!scene.nodes.some((node) => chosen.has(node.id) && instanceOf(node))) return scene;
  const left = scene.nodes.map((node) => (chosen.has(node.id) && instanceOf(node) ? withoutInstance(node) : node));
  const members = new Map<string, number>();
  for (const node of left) { const group = instanceOf(node)?.group; if (group !== undefined) members.set(group, (members.get(group) ?? 0) + 1); }
  return { ...scene, nodes: left.map((node) => (members.get(instanceOf(node)?.group ?? "") === 1 ? withoutInstance(node) : node)) };
}

/** A named selection set of `ids`, in place of any set of that name. */
export function setSelectionSet(scene: Scene, name: string, ids: readonly string[]): Scene {
  const set = { name, nodes: [...ids] };
  const at = scene.selectionSets.findIndex((item) => item.name === name);
  return { ...scene, selectionSets: at < 0 ? [...scene.selectionSets, set] : scene.selectionSets.map((item, index) => (index === at ? set : item)) };
}

export function removeSelectionSet(scene: Scene, name: string): Scene {
  return scene.selectionSets.some((set) => set.name === name) ? { ...scene, selectionSets: scene.selectionSets.filter((set) => set.name !== name) } : scene;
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
