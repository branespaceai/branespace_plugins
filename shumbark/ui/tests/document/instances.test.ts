// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { cloneNodes, instancesOf, makeUnique, removeNodes, removeSelectionSet, setParam, setSelectionSet, setTransform } from "../../src/document/edits";
import { type ObjectNode, type PrimitiveNode, type SceneNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson as nodeToJsonOf } from "../../src/document/nodeJson";
import { setRangeTypes } from "../../src/animation/tracks";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { addModifier } from "../../src/document/stack";

const box = (id: string) => nodeFromJson({ id, kind: "box", name: `Box${id.slice(1).padStart(3, "0")}`, color: "#1a9a70" });
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const node = (scene: Scene, id: string) => scene.nodes.find((item) => item.id === id) as PrimitiveNode;

function sessionWith(scene: Scene) {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Setup", () => scene);
  return session;
}

describe("instances and references", () => {
  it("are clones that share their base object, instances their modifiers too, and copies nothing", () => {
    const scene = sceneOf(box("n1"));
    const instanced = cloneNodes(scene, ["n1"], "instance");
    expect([node(instanced.scene, "n1").instance, node(instanced.scene, "n2").instance, node(instanced.scene, "n2").name]).toEqual([{ group: "n1" }, { group: "n1" }, "Box002"]);
    const referenced = cloneNodes(instanced.scene, ["n2"], "reference");
    expect(node(referenced.scene, "n3").instance).toEqual({ group: "n1", reference: true });
    // An instance of a reference is a reference; a copy of an instance shares nothing.
    expect(node(cloneNodes(referenced.scene, ["n3"], "instance").scene, "n4").instance).toEqual({ group: "n1", reference: true });
    expect(node(cloneNodes(referenced.scene, ["n2"]).scene, "n4").instance).toBeUndefined();
    expect([instancesOf(referenced.scene, "n2"), instancesOf(scene, "n1")]).toEqual([["n1", "n3"], []]);
    expect(sceneFromJson(sceneToJson(referenced.scene)).nodes).toEqual(referenced.scene.nodes);
  });

  it("keep in step after every edit: parameters and their keys everywhere, modifiers among instances, each its own transform", () => {
    const session = sessionWith(cloneNodes(cloneNodes(sceneOf(box("n1")), ["n1"], "instance").scene, ["n1"], "reference").scene);
    session.apply("Change Height", (scene) => setParam(scene, "n3", "height", 80));
    expect(["n1", "n2", "n3"].map((id) => node(session.stored(), id).params.height)).toEqual([80, 80, 80]);
    session.apply("Add Bend", (scene) => addModifier(scene, "n2", "bend").scene);
    expect(["n1", "n2", "n3"].map((id) => node(session.stored(), id).modifiers.length)).toEqual([1, 1, 0]);
    session.apply("Add Taper", (scene) => addModifier(scene, "n3", "taper").scene);
    expect(["n1", "n2", "n3"].map((id) => node(session.stored(), id).modifiers.map((entry) => entry.kind))).toEqual([["bend"], ["bend"], ["taper"]]);
    session.apply("Move", (scene) => setTransform(scene, "n2", { position: [50, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1] }));
    expect(["n1", "n2"].map((id) => node(session.stored(), id).transform.position[0])).toEqual([0, 50]);
    session.setFrame(20);
    session.setAutoKey(true);
    session.apply("Change Width", (scene) => setParam(scene, "n1", "width", 10));
    expect(["n1", "n2", "n3"].map((id) => node(session.stored(), id).animation?.params?.width?.map((key) => key.frame))).toEqual([[0, 20], [0, 20], [0, 20]]);
  });

  it("keep named selection sets in the file, one per name", () => {
    const scene = setSelectionSet(setSelectionSet(sceneOf(box("n1"), box("n2")), "Pair", ["n1", "n2"]), "Pair", ["n2"]);
    expect(scene.selectionSets).toEqual([{ name: "Pair", nodes: ["n2"] }]);
    const json = sceneToJson(setSelectionSet(scene, "Gone", ["n9"]));
    expect(sceneFromJson(json).selectionSets.map((set) => set.name)).toEqual(["Pair", "Gone"]);
    expect(() => sceneFromJson({ ...json, selection_sets: [{ name: "A", nodes: [] }, { name: "A", nodes: [] }] })).toThrow(/share a name/);
    expect(removeSelectionSet(scene, "Pair").selectionSets).toEqual([]);
  });

  it("stop sharing with Make Unique, a group of one ending with it, and lose a member to Delete", () => {
    const scene = cloneNodes(sceneOf(box("n1")), ["n1"], "instance").scene;
    const unique = makeUnique(scene, ["n2"]);
    expect(unique.nodes.map((item) => (item as ObjectNode & { instance?: unknown }).instance)).toEqual([undefined, undefined]);
    expect(makeUnique(unique, ["n1"])).toBe(unique);
    const three = cloneNodes(scene, ["n1"], "instance").scene;
    expect(instancesOf(removeNodes(three, new Set(["n2"])), "n1")).toEqual(["n3"]);
  });

  it("share the out-of-range types of the tracks they share", () => {
    const animated = nodeFromJson({ ...nodeToJsonOf(box("n1")), animation: { params: { height: [[0, 10], [10, 30]] } } });
    const session = sessionWith(cloneNodes(sceneOf(animated), ["n1"], "instance").scene);
    session.apply("Loop", (scene) => setRangeTypes(scene, [{ node: "n1", kind: "param", key: "height" }], "loop", "loop"));
    expect((node(session.scene(), "n2") as ObjectNode).animation?.ranges).toEqual({ "param/height": ["loop", "loop"] });
  });
});
