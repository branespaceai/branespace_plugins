/**
 * Editable mesh and editable spline edits on the scene: converting objects, changing a mesh or a spline's knots,
 * and splitting polygons off into an object.
 */
import { extractFaces } from "../geometry/mesh/editing";
import { faceCount, topologyKey, type PolyMesh } from "../geometry/mesh/polymesh";
import { SHAPE_PARAMS } from "../geometry/shapes/parametric";
import type { Shape } from "../geometry/shapes/spline";
import { fillLines } from "../geometry/shapes/sweeps";
import { updateNode, updateNodes } from "./edits";
import { actedOn, worldMesh } from "../hierarchy/world";
import { evaluateNode } from "./evaluate";
import { placementKeys } from "./keying";
import { nextNodeId, nextNodeName, WIRE_COLORS, type GeometryNode, type MeshNode, type Modifier, type SplineNode } from "./nodes";
import type { Scene } from "./scene";

/**
 * What a node keeps whatever it becomes: its place, looks, link and pivot, the controllers and IK joints that move
 * it, and the keys of where it stands (an editable mesh collapsed into one keeps them too).
 */
function kept(node: GeometryNode) {
  const { id, name, transform, color, hidden, frozen, material, parent, offset, motion, ik, extra } = node;
  const animation = placementKeys(node.animation, motion);
  return {
    id, name, transform, color, hidden, frozen, modifiers: [], extra,
    ...(material === undefined ? {} : { material }), ...(parent === undefined ? {} : { parent }), ...(offset === undefined ? {} : { offset }),
    ...(motion === undefined ? {} : { motion }), ...(ik === undefined ? {} : { ik }), ...(animation === undefined ? {} : { animation }),
  };
}

/**
 * Bake each object's stack into what it ends as: Collapse, or Convert to Editable Mesh or Spline. A stack that
 * ends in a shape becomes an editable spline, unless `mesh` asks for a mesh, which then is the shape filled
 * flat. A mesh is baked as the scene shows it: a skinned mesh as its bones bend it, a surface as its Ripples and
 * Waves move it, a particle system as its particles stand at this frame (as Snapshot makes them). Modifiers from
 * a newer release are not applied while evaluating, so they are lost here; the panel says so beforehand.
 */
export function collapseNodes(scene: Scene, ids: readonly string[], mesh = false): Scene {
  return updateNodes(scene, ids, (node): GeometryNode => {
    if ((node.type === "mesh" || (node.type === "spline" && !mesh)) && node.modifiers.length === 0 && !actedOn(node)) return node;
    const evaluation = evaluateNode(node);
    if (evaluation.shape && !mesh) {
      // The shape keeps its Rendering and Interpolation, which an editable spline has too.
      const params = Object.fromEntries(SHAPE_PARAMS.map((spec) => [spec.key, node.type === "shape" || node.type === "spline" ? node.params[spec.key] ?? spec.default : spec.default]));
      return { type: "spline", ...kept(node), shape: evaluation.shape.shape, params, extraParams: {} } satisfies SplineNode;
    }
    // Stored meshes keep no mapping coordinates (see PolyMesh.uvs): those a UVW Map or Unwrap UVW gave stay on an
    // Unwrap UVW over the collapsed mesh, as an import's do; other mapping the mesh works out again by itself.
    const { uvs, ...baked } = worldMesh(scene, node, evaluation.shape ? fillLines(evaluation.shape.lines) : evaluation.mesh);
    const mapped = node.modifiers.some((entry) => entry.type === "modifier" && entry.enabled && (entry.kind === "uvwmap" || entry.kind === "unwrap"));
    const modifiers: Modifier[] = mapped && uvs
      ? [{ type: "modifier", id: "m1", kind: "unwrap", enabled: true, params: {}, extraParams: {}, extra: {}, uvs, uvsTopology: topologyKey(baked) }] : [];
    return { type: "mesh", ...kept(node), mesh: baked, modifiers } satisfies MeshNode;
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

/** Change an editable spline's knots with `change`; other nodes are left alone. */
export function editSpline(scene: Scene, id: string, change: (shape: Shape) => Shape): Scene {
  return updateNode(scene, id, (node) => {
    if (node.type !== "spline") return node;
    const shape = change(node.shape);
    return shape === node.shape ? node : { ...node, shape };
  });
}

/** Split polygons off into a new editable mesh at the same place, named Object001 and so on. */
export function detachFaces(scene: Scene, id: string, faces: ReadonlySet<number>): { scene: Scene; id: string | undefined } {
  const node = scene.nodes.find((item) => item.id === id);
  if (node?.type !== "mesh" || faces.size === 0) return { scene, id: undefined };
  const { rest, part } = extractFaces(node.mesh, faces);
  if (faceCount(part) === 0) return { scene, id: undefined };
  const detachedId = nextNodeId(scene.nodes);
  // It has no modifiers, so it keeps only the keys of where it stands: the next modifier given an id would inherit others.
  const { animation: _, ...base } = node;
  const keys = placementKeys(node.animation, node.motion);
  const detached: MeshNode = {
    ...base, id: detachedId, name: nextNodeName(scene.nodes, "Object"), mesh: part, modifiers: [], extra: {},
    color: WIRE_COLORS[Number(detachedId.slice(1)) % WIRE_COLORS.length]!, ...(keys ? { animation: keys } : {}),
  };
  const nodes = scene.nodes.map((item) => (item.id === id ? { ...node, mesh: rest } : item));
  return { scene: { ...scene, nodes: [...nodes, detached] }, id: detachedId };
}
