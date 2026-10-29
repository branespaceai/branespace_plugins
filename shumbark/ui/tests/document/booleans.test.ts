// @vitest-environment node
import { describe, expect, it } from "vitest";
import { booleanDepth, createBoolean } from "../../src/document/compound";
import { setParam } from "../../src/document/edits";
import { evaluateNode } from "../../src/document/evaluate";
import { applyAtFrame } from "../../src/document/keying";
import { type BooleanNode, type GeometryNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { signedVolume } from "../../src/geometry/mesh/polymesh";

/** A bar 100 by 50 by 50 turned a quarter about Z (so it runs along Y), and a cube of 50 across over its far end. */
const scene = (): Scene => ({
  ...newScene(),
  nodes: [
    nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { width: 100, length: 50, height: 50 }, transform: { position: [10, 0, 0], rotation: [0, 0, 90] } }),
    nodeFromJson({ id: "n2", kind: "box", name: "Box002", color: "#9a1a70", params: { width: 50, length: 50, height: 50 }, transform: { position: [10, 50, 0] } }),
  ],
});
const volume = (node: GeometryNode) => signedVolume(evaluateNode(node).mesh);

describe("booleans", () => {
  it("make A a boolean of itself and B, each operand where it stands, B gone with Move", () => {
    const made = createBoolean(scene(), "n1", "n2", "move")!;
    expect(made.nodes.map((node) => node.id)).toEqual(["n1"]);
    const node = made.nodes[0] as BooleanNode;
    expect([node.type, node.name, node.transform.position]).toEqual(["boolean", "Box001", [10, 0, 0]]);
    // The bar less the quarter of it the cube covers: 250,000 - 62,500.
    expect(volume(node)).toBeCloseTo(187500, 0);
    expect(volume(setParam(made, "n1", "operation", "union").nodes[0] as GeometryNode)).toBeCloseTo(312500, 0);
    expect(volume(setParam(made, "n1", "operation", "intersection").nodes[0] as GeometryNode)).toBeCloseTo(62500, 0);
    expect(volume(setParam(made, "n1", "operation", "subtraction_ba").nodes[0] as GeometryNode)).toBeCloseTo(62500, 0);
  });

  it("keep B with Copy, nest, round-trip through the file and refuse what is no surface", () => {
    const copied = createBoolean(scene(), "n1", "n2", "copy")!;
    expect(copied.nodes.map((node) => node.id)).toEqual(["n1", "n2"]);
    const nested = createBoolean(copied, "n1", "n2", "copy")!;
    expect(booleanDepth(nested.nodes[0] as GeometryNode)).toBe(2);
    const back = sceneFromJson(sceneToJson(nested));
    expect(volume(back.nodes[0] as GeometryNode)).toBeCloseTo(volume(nested.nodes[0] as GeometryNode), 3);
    expect(createBoolean(scene(), "n1", "n1", "move")).toBeUndefined();
    expect(createBoolean(scene(), "n1", "missing", "move")).toBeUndefined();
  });

  it("give operands ids of their own within 40 characters, nested or not", () => {
    const long = "n".repeat(39);
    const base = scene();
    const renamed: Scene = { ...base, nodes: [{ ...base.nodes[0]!, id: long } as GeometryNode, base.nodes[1]!] };
    const once = createBoolean(renamed, long, "n2", "copy")!;
    const twice = createBoolean(once, long, "n2", "move")!;
    const ids: string[] = [];
    const gather = (node: GeometryNode): void => { ids.push(node.id); if (node.type === "boolean") { gather(node.operands[0]); gather(node.operands[1]); } };
    gather(twice.nodes[0] as GeometryNode);
    expect(ids.every((id) => id.length <= 40)).toBe(true);
    expect(new Set(ids).size).toBe(ids.length);
    expect(sceneFromJson(sceneToJson(twice)).nodes).toEqual(twice.nodes);
  });

  it("bake an operand its placing skews, so the boolean cuts what the viewport showed", () => {
    // A stretched twice along X, B turned 45 degrees inside it: in A's own space B is a skewed cube.
    const skewed: Scene = { ...newScene(), nodes: [
      nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { width: 50, length: 50, height: 50 }, transform: { scale: [2, 1, 1] } }),
      nodeFromJson({ id: "n2", kind: "box", name: "Box002", color: "#9a1a70", params: { width: 20, length: 20, height: 20 }, transform: { position: [0, 0, 25], rotation: [0, 0, 45] } }),
    ] };
    const cut = createBoolean(skewed, "n1", "n2", "move")!.nodes[0] as BooleanNode;
    expect(cut.operands[1].type).toBe("mesh");
    // In A's own space: 125,000 less half of B's 8,000.
    expect(volume(cut)).toBeCloseTo(121000, 0);
  });

  it("keep A's keys and loops when made at a frame A is animated at", () => {
    const base = scene();
    const moving: Scene = { ...base, nodes: [nodeFromJson({ ...nodeToJson(base.nodes[0]!), animation: { position: [[0, [10, 0, 0]], [10, [10, 20, 0]]], ranges: { position: ["loop", "loop"] } } }), base.nodes[1]!] };
    const made = applyAtFrame(moving, { frame: 5, autoKey: false }, (shown) => createBoolean(shown, "n1", "n2", "move")!);
    const node = made.nodes.find((item) => item.id === "n1") as BooleanNode;
    expect([node.type, node.animation?.ranges, node.animation?.position?.length]).toEqual(["boolean", { position: ["loop", "loop"] }, 2]);
  });
});
