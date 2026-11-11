// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { nextNodeId, nextNodeName, type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson } from "../../src/document/scene";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";

const box = (overrides: Record<string, unknown> = {}) => ({
  id: "n1", name: "Box001", kind: "box", params: { length: 20, width: 30, height: -10, length_segments: 2 },
  transform: { position: [5, -3, 0], rotation: [90, 0, 45], scale: [1, 2, -1] }, color: "#8a2be2", ...overrides,
});

describe("scene nodes", () => {
  it("read a primitive with defaults for missing parameters and keep newer fields", () => {
    const node = nodeFromJson(box({ params: { length: 20, width: 30, height: -10, taper: 3 }, layer: "Props" })) as PrimitiveNode;
    expect(node).toMatchObject({ type: "primitive", kind: "box", color: 0x8a2be2, hidden: false, frozen: false });
    expect(node.params).toMatchObject({ length: 20, width: 30, height: -10, width_segments: 1, height_segments: 1 });
    expect(node.extraParams).toEqual({ taper: 3 });
    expect(node.extra).toEqual({ layer: "Props" });
    expect(node.transform).toEqual({ position: [5, -3, 0], rotation: [90, 0, 45], scale: [1, 2, -1] });
    const json = nodeToJson(node);
    expect(json).toMatchObject({ layer: "Props", params: { taper: 3, length: 20 }, color: "#8a2be2" });
    expect(nodeFromJson(json)).toEqual(node);
  });

  it("refuse invalid values instead of guessing", () => {
    expect(() => nodeFromJson(box({ params: { width: -5 } }))).toThrow(/width is out of range/);
    expect(() => nodeFromJson(box({ params: { length_segments: 2.5 } }))).toThrow(/out of range/);
    expect(() => nodeFromJson(box({ color: "purple" }))).toThrow(/colour/);
    expect(() => nodeFromJson(box({ transform: { scale: [1, 0, 1] } }))).toThrow(/scale/);
    expect(() => nodeFromJson(box({ id: "has space" }))).toThrow(/id/);
    expect(() => nodeFromJson(box({ name: "" }))).toThrow(/name/);
  });

  it("keep nodes of unknown kinds verbatim and refuse duplicate ids in a scene", () => {
    const foreign = { id: "n7", kind: "scatter", name: "Scatter001", source: [1, 2] };
    expect(nodeFromJson(foreign)).toEqual({ type: "foreign", id: "n7", name: "Scatter001", kind: "scatter", raw: foreign });
    const json = { ...sceneToJson(newScene()), nodes: [box(), box()] };
    expect(() => sceneFromJson(json)).toThrow(/share an id/);
  });

  it("survive a .shumbark round trip", async () => {
    const compute = new ComputeClient();
    const scene = { ...newScene(), nodes: [nodeFromJson(box()), nodeFromJson({ id: "n2", kind: "teapot", name: "Teapot001", color: "#1a9a70" })] };
    const decoded = await decodeSceneFile(await encodeSceneFile(scene, [], compute), compute);
    expect(decoded.scene).toEqual(scene);
  });

  it("name and number new objects the way Max does", () => {
    const nodes = [nodeFromJson(box()), nodeFromJson(box({ id: "n4", name: "Box007" })), nodeFromJson(box({ id: "x", name: "Boxer" }))];
    expect(nextNodeName(nodes, "Box")).toBe("Box008");
    expect(nextNodeName(nodes, "Sphere")).toBe("Sphere001");
    expect(nextNodeId(nodes)).toBe("n5");
  });
});
