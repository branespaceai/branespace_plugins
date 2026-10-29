// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { MAX_MODIFIERS, type Modifier, type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { addModifier, moveModifier, removeModifier, setModifierEnabled, setModifierParam } from "../../src/document/stack";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";

const box = (extra: Record<string, unknown> = {}) => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", ...extra }) as PrimitiveNode;
const sceneOf = (node: PrimitiveNode): Scene => ({ ...newScene(), nodes: [node] });
const stack = (scene: Scene) => (scene.nodes[0] as PrimitiveNode).modifiers.map((entry) => entry.type === "modifier" ? `${entry.id}:${entry.kind}${entry.enabled ? "" : "(off)"}` : `${entry.id}:?${entry.kind}`);

describe("modifier stack edits", () => {
  it("add above a chosen entry, remove, reorder and switch modifiers off", () => {
    let scene = sceneOf(box());
    ({ scene } = addModifier(scene, "n1", "bend"));
    ({ scene } = addModifier(scene, "n1", "meshsmooth"));
    const inserted = addModifier(scene, "n1", "twist", 1);
    scene = inserted.scene;
    expect([inserted.modifierId, stack(scene)]).toEqual(["m3", ["m1:bend", "m3:twist", "m2:meshsmooth"]]);
    expect(stack(moveModifier(scene, "n1", "m3", 1))).toEqual(["m1:bend", "m2:meshsmooth", "m3:twist"]);
    expect(moveModifier(scene, "n1", "m1", -1)).toBe(scene);
    expect(stack(setModifierEnabled(scene, "n1", "m1", false))).toEqual(["m1:bend(off)", "m3:twist", "m2:meshsmooth"]);
    expect(stack(removeModifier(scene, "n1", "m3"))).toEqual(["m1:bend", "m2:meshsmooth"]);
    const bent = setModifierParam(scene, "n1", "m1", "angle", 45);
    expect(((bent.nodes[0] as PrimitiveNode).modifiers[0] as Modifier).params.angle).toBe(45);
    expect(setModifierParam(bent, "n1", "m1", "angle", 45)).toBe(bent);
  });

  it("stop adding at the stack limit and leave modifiers from newer releases alone", () => {
    const full = box({ modifiers: Array.from({ length: MAX_MODIFIERS }, (_, index) => ({ id: `m${index + 1}`, kind: "bend" })) });
    expect(addModifier(sceneOf(full), "n1", "bend").modifierId).toBeUndefined();
    const foreign = sceneOf(box({ modifiers: [{ id: "m1", kind: "lattice", control: 3 }] }));
    expect(setModifierEnabled(foreign, "n1", "m1", false)).toBe(foreign);
    expect(stack(foreign)).toEqual(["m1:?lattice"]);
  });
});

describe("modifiers in files", () => {
  it("read and write the stack with defaults, and keep newer fields and kinds", () => {
    const node = box({ modifiers: [
      { id: "m1", kind: "bend", params: { angle: 30, axis: "x", wobble: 2 }, ring: true },
      { id: "m4", kind: "lattice", control: 3 },
      { id: "m2", kind: "meshsmooth", enabled: false },
    ] });
    const [bend, foreign, smooth] = node.modifiers;
    expect(bend).toMatchObject({ type: "modifier", kind: "bend", enabled: true, params: { angle: 30, axis: "x", direction: 0, limit: false }, extraParams: { wobble: 2 }, extra: { ring: true } });
    expect(foreign).toEqual({ type: "foreign", id: "m4", kind: "lattice", raw: { id: "m4", kind: "lattice", control: 3 } });
    expect(smooth).toMatchObject({ enabled: false, params: { iterations: 1, smooth: true } });
    expect(nodeFromJson(nodeToJson(node))).toEqual(node);
    expect(nodeToJson(box())).not.toHaveProperty("modifiers");
  });

  it("refuse stacks it cannot trust", () => {
    expect(() => box({ modifiers: [{ id: "m1", kind: "bend", params: { axis: "w" } }] })).toThrow(/axis is out of range/);
    expect(() => box({ modifiers: [{ id: "m1", kind: "bend" }, { id: "m1", kind: "taper" }] })).toThrow(/share an id/);
    expect(() => box({ modifiers: [{ kind: "bend" }] })).toThrow(/valid id/);
    expect(() => box({ modifiers: {} })).toThrow(/malformed modifier stack/);
  });

  it("survive a .shumbark round trip", async () => {
    const compute = new ComputeClient();
    const scene = sceneOf(box({ modifiers: [{ id: "m1", kind: "twist", params: { angle: 90, bias: 25 } }] }));
    expect((await decodeSceneFile(await encodeSceneFile(scene, [], compute), compute)).scene).toEqual(scene);
  });
});
