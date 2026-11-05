// @vitest-environment node
import { Color, type Group, type LineSegments, type LineBasicMaterial, type Mesh, type MeshPhongMaterial, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { setParam, setTransform } from "../../src/document/edits";
import { type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { primitiveMesh } from "../../src/geometry/objects/primitives";
import { sceneBounds, zoomExtents } from "../../src/viewports/extents";
import { transformMatrix } from "../../src/document/transforms";
import { bracketPositions, FROZEN_COLOR, OBJECT_LAYERS, objectLayers, SceneObjects, SELECTION_COLOR } from "../../src/viewports/objects";
import { homeDisplay, homeView } from "../../src/viewports/views";

const box = (id: string, extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70", ...extra }) as PrimitiveNode;
const sceneOf = (...nodes: Scene["nodes"]): Scene => ({ ...newScene(), nodes });
const parts = (group: Group) => {
  const [smooth, facets, wire, edges, brackets] = group.children as [Mesh, Mesh, LineSegments, LineSegments, LineSegments];
  return { smooth, facets, wire, edges, brackets };
};
// Shaded meshes hold one material per look (see shadedGeometry); a plain object has one.
const hex = (material: unknown) => ((Array.isArray(material) ? material[0] : material) as MeshPhongMaterial | LineBasicMaterial).color.getHex();

describe("viewport objects", () => {
  it("show visible objects of known kinds and update only what changed", () => {
    const objects = new SceneObjects();
    const first = sceneOf(box("n1"), box("n2", { hidden: true }), nodeFromJson({ id: "n3", kind: "scatter", name: "Scatter" }));
    expect(objects.sync(first, [])).toBe(true);
    expect(objects.size).toBe(1);
    expect(objects.sync(first, [])).toBe(false);
    const group = objects.root.children[0] as Group;
    const { smooth, facets, wire, edges } = parts(group);
    expect(smooth.geometry).toBe(facets.geometry);
    expect(wire.geometry).toBe(edges.geometry);
    const shaded = smooth.geometry;

    const moved = setTransform(first, "n1", { position: [100, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1] });
    expect(objects.sync(moved, [])).toBe(true);
    expect(smooth.geometry).toBe(shaded);
    expect(new Vector3().setFromMatrixPosition(group.matrix).x).toBe(100);
    expect(objects.reach).toBeCloseTo(Math.hypot(100, 25) + Math.hypot(50, 50, 50) / 2);

    let disposed = 0;
    shaded.addEventListener("dispose", () => { disposed += 1; });
    objects.sync(setParam(moved, "n1", "height", 80), []);
    expect([disposed, smooth.geometry === shaded, facets.geometry === smooth.geometry]).toEqual([1, false, true]);
    objects.sync(newScene(), []);
    expect([objects.size, objects.root.children.length]).toEqual([0, 0]);
  });

  it("highlight the selection and grey out frozen objects", () => {
    const objects = new SceneObjects();
    objects.sync(sceneOf(box("n1"), box("n2", { frozen: true })), ["n1"]);
    const [selected, frozen] = (objects.root.children as Group[]).map(parts);
    expect([hex(selected!.wire.material), hex(selected!.edges.material), selected!.brackets.visible]).toEqual([SELECTION_COLOR, SELECTION_COLOR, true]);
    expect(hex(selected!.smooth.material)).toBe(0x1a9a70);
    expect([hex(frozen!.wire.material), hex(frozen!.smooth.material), frozen!.brackets.visible]).toEqual([FROZEN_COLOR, FROZEN_COLOR, false]);
    objects.sync(sceneOf(box("n1"), box("n2", { frozen: true })), []);
    expect(selected!.brackets.visible).toBe(false);
    const darker = new Color(0x1a9a70).multiplyScalar(0.45).getHex();
    expect(hex(selected!.edges.material)).toBe(darker);
  });

  it("draw shapes as lines in every shading mode, white while selected and without brackets", () => {
    const objects = new SceneObjects();
    objects.sync(sceneOf(nodeFromJson({ id: "n1", kind: "circle", name: "Circle001", color: "#3c73c8", params: { radius: 10 } })), ["n1"]);
    const group = objects.root.children[0] as Group;
    const lines = group.children[5] as LineSegments;
    const { brackets, smooth } = parts(group);
    expect([lines.layers.isEnabled(OBJECT_LAYERS.lines), lines.geometry.getAttribute("position").count, hex(lines.material), brackets.visible, smooth.geometry.getIndex()?.count ?? 0])
      .toEqual([true, 28 * 2, SELECTION_COLOR, false, 0]);
  });

  it("draw each shading mode from its own layers, and shapes' lines in all of them", () => {
    expect(objectLayers(homeDisplay("top"))).toEqual([OBJECT_LAYERS.wire, OBJECT_LAYERS.lines]);
    expect(objectLayers(homeDisplay("perspective"))).toEqual([OBJECT_LAYERS.smooth, OBJECT_LAYERS.brackets, OBJECT_LAYERS.lines]);
    expect(objectLayers({ wireframe: false, shaded: "facets", edgedFaces: true })).toEqual([OBJECT_LAYERS.facets, OBJECT_LAYERS.brackets, OBJECT_LAYERS.edges, OBJECT_LAYERS.lines]);
    // Path Traced shades smoothly until its picture shows; over the picture only the brackets, lines and edges.
    const traced = { wireframe: false, shaded: "traced", edgedFaces: true } as const;
    expect([objectLayers(traced), objectLayers(traced, true)]).toEqual([[OBJECT_LAYERS.smooth, OBJECT_LAYERS.brackets, OBJECT_LAYERS.edges, OBJECT_LAYERS.lines], [OBJECT_LAYERS.brackets, OBJECT_LAYERS.edges, OBJECT_LAYERS.lines]]);
  });

  it("turn about X first, then Y, then Z, in world axes", () => {
    const matrix = transformMatrix({ position: [0, 0, 0], rotation: [90, 0, 90], scale: [1, 1, 1] });
    const point = new Vector3(1, 0, 0).applyMatrix4(matrix);
    expect([point.x, point.y, point.z].map((value) => Math.round(value))).toEqual([0, 1, 0]);
  });

  it("bracket every corner, also of flat objects", () => {
    expect(bracketPositions({ min: [0, 0, 0], max: [10, 20, 30] }).length).toBe(24 * 6);
    expect(bracketPositions({ min: [-5, -5, 0], max: [5, 5, 0] }).length).toBe(24 * 6);
  });

  it("reuse a built mesh for the same parameters", () => {
    const node = box("n1");
    expect(primitiveMesh("box", node.params)).toBe(primitiveMesh("box", node.params));
    expect(primitiveMesh("box", { ...node.params })).not.toBe(primitiveMesh("box", node.params));
  });
});

describe("zoom extents", () => {
  const scene = sceneOf(
    box("n1"),
    { ...box("n2"), transform: { position: [200, 0, 0], rotation: [0, 0, 0], scale: [2, 1, 1] } },
    box("n3", { hidden: true, transform: { position: [0, 0, 5000] } }),
  );

  it("measure the shown objects, or only the chosen ones", () => {
    expect(sceneBounds(scene)).toEqual({ min: [-25, -25, 0], max: [250, 25, 50] });
    expect(sceneBounds(scene, new Set(["n1"]))).toEqual({ min: [-25, -25, 0], max: [25, 25, 50] });
    expect(sceneBounds(newScene())).toBeUndefined();
  });

  it("fit the bounds in orthographic and perspective views", () => {
    const bounds = { min: [-25, -25, 0], max: [25, 25, 50] } as const;
    const grid = newScene().grid;
    const top = zoomExtents(homeView("top", grid), { min: [...bounds.min], max: [...bounds.max] }, 2);
    expect(top).toMatchObject({ kind: "ortho", target: [0, 0, 25] });
    expect(top.kind === "ortho" && top.halfHeight).toBeCloseTo(25 * 1.15);
    const wide = zoomExtents(homeView("front", grid), { min: [-100, 0, 0], max: [100, 0, 10] }, 1);
    expect(wide.kind === "ortho" && wide.halfHeight).toBeCloseTo(100 * 1.15);
    const perspective = zoomExtents(homeView("perspective", grid), { min: [...bounds.min], max: [...bounds.max] }, 1.5);
    const radius = Math.hypot(50, 50, 50) / 2;
    expect(perspective.kind === "perspective" && perspective.distance).toBeCloseTo((radius * 1.15) / Math.sin((22.5 * Math.PI) / 180));
  });
});
