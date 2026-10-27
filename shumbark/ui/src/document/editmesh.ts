/** Editable mesh edits on the scene: converting objects, changing a mesh, and splitting polygons off into an object. */
import { extractFaces } from "../geometry/mesh/editing";
import { faceCount, type PolyMesh } from "../geometry/mesh/polymesh";
import { updateNode, updateNodes } from "./edits";
import { evaluateNode } from "./evaluate";
import { nextNodeId, nextNodeName, WIRE_COLORS, type MeshNode } from "./nodes";
import type { Scene } from "./scene";

/**
 * Bake each object's stack into an editable mesh: Collapse, or Convert to Editable Mesh. Modifiers from a newer
 * release are not applied while evaluating, so they are lost here; the panel says so beforehand.
 */
export function collapseNodes(scene: Scene, ids: readonly string[]): Scene {
  return updateNodes(scene, ids, (node): MeshNode => {
    if (node.type === "mesh" && node.modifiers.length === 0) return node;
    const { id, name, transform, color, hidden, frozen, material, parent, offset, extra } = node;
    // The material, the link and the pivot stay with the object; stored meshes keep no mapping coordinates (see PolyMesh.uvs).
    const { uvs: _, ...mesh } = evaluateNode(node).mesh;
    return {
      type: "mesh", id, name, mesh, transform, color, hidden, frozen, modifiers: [], extra,
      ...(material === undefined ? {} : { material }), ...(parent === undefined ? {} : { parent }), ...(offset === undefined ? {} : { offset }),
    };
  });
}

/** Change an editable mesh's polygons with `change`; other nodes are left alone. */
export function editMesh(scene: Scene, id: string, change: (mesh: PolyMesh) => PolyMesh): Scene {
  return updateNode(scene, id, (node) => {
    if (node.type !== "mesh") return node;
    const mesh = change(node.mesh);
    return mesh === node.mesh ? node : { ...node, mesh };
  });
}

/** Split polygons off into a new editable mesh at the same place, named Object001 and so on. */
export function detachFaces(scene: Scene, id: string, faces: ReadonlySet<number>): { scene: Scene; id: string | undefined } {
  const node = scene.nodes.find((item) => item.id === id);
  if (node?.type !== "mesh" || faces.size === 0) return { scene, id: undefined };
  const { rest, part } = extractFaces(node.mesh, faces);
  if (faceCount(part) === 0) return { scene, id: undefined };
  const detachedId = nextNodeId(scene.nodes);
  const detached: MeshNode = {
    ...node, id: detachedId, name: nextNodeName(scene.nodes, "Object"), mesh: part, modifiers: [], extra: {},
    color: WIRE_COLORS[Number(detachedId.slice(1)) % WIRE_COLORS.length]!,
  };
  const nodes = scene.nodes.map((item) => (item.id === id ? { ...node, mesh: rest } : item));
  return { scene: { ...scene, nodes: [...nodes, detached] }, id: detachedId };
}
