// @vitest-environment node
import { describe, expect, it } from "vitest";
import { paramSpecs } from "../../src/document/animation";
import { addModifier } from "../../src/document/stack";
import { collapseNodes } from "../../src/document/editmesh";
import { evaluateNode, nodeBounds, renderMesh, UNKNOWN_MODIFIER_NOTE } from "../../src/document/evaluate";
import { type GeometryNode, type ShapeNode, type SplineNode } from "../../src/document/nodes";
import { NodeError, nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { setModifierParam } from "../../src/document/stack";
import { faceCount, signedVolume } from "../../src/geometry/mesh/polymesh";
import { SHAPE_PARAMS, SHAPES } from "../../src/geometry/shapes/parametric";

const circle = (extra: Record<string, unknown> = {}) => nodeFromJson({ id: "n1", kind: "circle", name: "Circle001", color: "#3c73c8", params: { radius: 10 }, ...extra }) as ShapeNode;
const line = () => nodeFromJson({
  id: "n2", kind: "editable_spline", name: "Line001", color: "#e5a50a", params: { steps: 2 },
  splines: [{ closed: false, knots: [["corner", [0, 0, 0]], ["bezier", [10, 0, 0], [-2, -1, 0], [2, 1, 0]], ["smooth", [20, 10, 0]], ["bezier_corner", [30, 0, 0], [0, 4, 0], [0, 0, 0]]] }],
}) as SplineNode;
const sceneOf = (...nodes: GeometryNode[]): Scene => ({ ...newScene(), nodes });
const withModifier = (scene: Scene, id: string, kind: Parameters<typeof addModifier>[2], params: Record<string, number | boolean | string> = {}) => {
  let { scene: next, modifierId } = addModifier(scene, id, kind, 0);
  for (const [key, value] of Object.entries(params)) next = setModifierParam(next, id, modifierId!, key, value);
  return next;
};
const node = (scene: Scene, id: string) => scene.nodes.find((item) => item.id === id) as GeometryNode;

describe("shape nodes", () => {
  it("keep parametric shapes and editable splines through the scene file, knot by knot", () => {
    const scene = sceneOf(circle(), line());
    const back = sceneFromJson(sceneToJson(scene));
    expect(back.nodes).toEqual(scene.nodes);
    expect(nodeToJson(line()).splines).toEqual([{ closed: false, knots: [
      ["corner", [0, 0, 0]], ["bezier", [10, 0, 0], [-2, -1, 0], [2, 1, 0]], ["smooth", [20, 10, 0]], ["bezier_corner", [30, 0, 0], [0, 4, 0], [0, 0, 0]],
    ] }]);
    // Shapes key their parameters like primitives.
    expect(paramSpecs(circle()).map((spec) => spec.key)).toEqual(SHAPES.circle.params.map((spec) => spec.key));
    expect(paramSpecs(line())).toBe(SHAPE_PARAMS);
  });

  it("refuse malformed splines", () => {
    const spline = (splines: unknown) => () => nodeFromJson({ id: "n3", kind: "editable_spline", name: "Bad", color: "#ffffff", splines });
    expect(spline("none")).toThrow(NodeError);
    expect(spline([{ closed: false, knots: [["corner", [0, 0, 0]]] }])).toThrow("A spline of Bad is malformed.");
    expect(spline([{ closed: true, knots: [["round", [0, 0, 0]], ["corner", [1, 0, 0]]] }])).toThrow("A knot of Bad is malformed.");
    expect(spline([{ closed: true, knots: [["bezier", [0, 0, 0]], ["corner", [1, 0, 0]]] }])).toThrow("A knot of Bad is malformed.");
    expect(spline([{ closed: true, knots: [["corner", [0, 0, 2e9]], ["corner", [1, 0, 0]]] }])).toThrow("A knot of Bad has an invalid point or handle.");
  });
});

describe("shape stacks", () => {
  it("draw shapes as lines until Extrude, Lathe or Bevel make meshes of them", () => {
    const flat = evaluateNode(circle());
    expect([faceCount(flat.mesh), flat.shape?.lines.length, flat.shape?.lines[0]!.points.length]).toEqual([0, 1, 28 * 3]);
    const extruded = sceneOf(circle());
    const solid = evaluateNode(node(withModifier(extruded, "n1", "extrude", { amount: 5 }), "n1"));
    expect([solid.shape, solid.shapes, signedVolume(solid.mesh) > 0, solid.mesh.uvs !== undefined]).toEqual([undefined, [false], true, true]);
    expect(nodeBounds(node(withModifier(extruded, "n1", "extrude", { amount: 5 }), "n1"))!.max[2]).toBeCloseTo(5, 6);
  });

  it("bend shapes as shapes, fill them flat for mesh modifiers, and leave meshes alone for the shape modifiers", () => {
    const bent = evaluateNode(node(withModifier(sceneOf(line()), "n2", "bend", { angle: 90, axis: "x" }), "n2"));
    expect([bent.shapes, bent.shape!.shape.splines[0]!.knots.length]).toEqual([[true], 4]);
    expect(bent.shape!.shape.splines[0]!.knots[3]!.point).not.toEqual(line().shape.splines[0]!.knots[3]!.point);
    const smoothed = evaluateNode(node(withModifier(sceneOf(circle()), "n1", "meshsmooth"), "n1"));
    expect([smoothed.shape, faceCount(smoothed.mesh) > 1]).toEqual([undefined, true]);
    const box = nodeFromJson({ id: "n4", kind: "box", name: "Box001", color: "#1a9a70" }) as GeometryNode;
    const refused = evaluateNode(node(withModifier(sceneOf(box), "n4", "extrude", { amount: 5 }), "n4"));
    expect([...refused.notes.values()]).toEqual(["Extrude works on shapes; below it the object is a mesh already, so it changes nothing."]);
    expect(UNKNOWN_MODIFIER_NOTE).toBeTruthy();
  });

  it("render renderable shapes as tubes, and nothing for the rest", () => {
    expect(renderMesh(circle())).toBeUndefined();
    const tube = renderMesh(circle({ params: { radius: 10, renderable: true, thickness: 2, sides: 6 } }))!;
    expect([faceCount(tube), signedVolume(tube) > 0]).toEqual([28 * 6, true]);
  });

  it("collapse shapes into editable splines, or into meshes once modifiers made meshes of them", () => {
    const shape = collapseNodes(sceneOf(circle({ params: { radius: 10, steps: 3 } })), ["n1"]).nodes[0] as SplineNode;
    expect([shape.type, shape.shape.splines[0]!.knots.length, shape.params.steps]).toEqual(["spline", 4, 3]);
    expect(collapseNodes(withModifier(sceneOf(circle()), "n1", "extrude", { amount: 5 }), ["n1"]).nodes[0]!.type).toBe("mesh");
    // Convert to Editable Mesh fills a shape flat.
    const filled = collapseNodes(sceneOf(circle()), ["n1"], true).nodes[0]!;
    expect([filled.type, filled.type === "mesh" && faceCount(filled.mesh)]).toEqual(["mesh", 1]);
  });
});
