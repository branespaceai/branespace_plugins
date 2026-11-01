// @vitest-environment node
import { Matrix4 } from "three";
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { MAX_MODIFIERS, type Modifier, type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import {
  addModifier, moveLatticePoints, moveModifier, removeModifier, resetLattice, setModifierEnabled, setModifierMap, setModifierMapParam, setModifierParam,
} from "../../src/document/stack";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";
import { newMap } from "../../src/textures/maps";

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

describe("FFD and Displace entries", () => {
  const entry = (scene: Scene, index: number) => (scene.nodes[0] as PrimitiveNode).modifiers[index] as Modifier;

  it("move and reset an FFD's control points, and set a Displace's map and its parameters, each edit one step", () => {
    let scene = sceneOf(box({ params: { length: 20, width: 20, height: 20 }, modifiers: [{ id: "m1", kind: "ffd2" }, { id: "m2", kind: "displace" }] }));
    // The box's top corner at +x +y, a 20-unit lattice's point 7, raised by 10: half the lattice.
    scene = moveLatticePoints(scene, "n1", "m1", [7], new Matrix4().makeTranslation(0, 0, 10));
    expect([...entry(scene, 0).lattice!.subarray(21, 24)]).toEqual([0, 0, 0.5]);
    scene = setModifierMapParam(setModifierMap(scene, "n1", "m2", newMap("noise")), "n1", "m2", "size", 50);
    expect([entry(scene, 1).map?.type, entry(scene, 1).map?.params.size]).toEqual(["noise", 50]);
    expect(setModifierMapParam(scene, "n1", "m2", "size", 50)).toBe(scene);
    const reset = resetLattice(scene, "n1", "m1");
    expect([entry(reset, 0).lattice, resetLattice(reset, "n1", "m1")]).toEqual([undefined, reset]);
    expect(entry(setModifierMap(scene, "n1", "m2", undefined), 1).map).toBeUndefined();
    // Both live in files: the control points as base64 floats, the map as a material map is.
    const node = scene.nodes[0] as PrimitiveNode;
    expect(nodeFromJson(nodeToJson(node))).toEqual(node);
  });

  it("refuse control points that do not fit their lattice, and keep a map or control points on another kind of modifier as they came", () => {
    expect(() => box({ modifiers: [{ id: "m1", kind: "ffd3", lattice: "AAAA" }] })).toThrow(/FFD control points/);
    expect(box({ modifiers: [{ id: "m1", kind: "bend", lattice: "AAAA" }] }).modifiers[0]).toMatchObject({ extra: { lattice: "AAAA" } });
    expect(() => box({ modifiers: [{ id: "m1", kind: "displace", map: { type: "plasma" } }] })).toThrow(/unknown type/);
    expect(box({ modifiers: [{ id: "m1", kind: "bend", map: { type: "noise" } }] }).modifiers[0]).toMatchObject({ extra: { map: { type: "noise" } } });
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
