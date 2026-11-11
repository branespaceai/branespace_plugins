// @vitest-environment node
import { Matrix4, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { sceneAt } from "../../src/document/animation";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode, cloneNodes, removeNodes } from "../../src/document/edits";
import { type ForeignNode, type PrimitiveNode, type SceneNode, type Transform } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { linkNodes } from "../../src/hierarchy/linking";
import { worldMatrix } from "../../src/hierarchy/links";

const box = (id: string, transform: Partial<Transform> = {}, extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "box", name: `Box${id}`, color: "#1a9a70", transform, ...extra }) as PrimitiveNode;
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const node = (scene: Scene, id: string) => scene.nodes.find((item) => item.id === id) as PrimitiveNode;
const sameMatrix = (a: Matrix4, b: Matrix4) => a.elements.forEach((value, index) => expect(value).toBeCloseTo(b.elements[index]!, 6));
const at = (scene: Scene, id: string) => new Vector3().setFromMatrixPosition(worldMatrix(scene, id)).toArray();
const round = (value: number) => Math.round(value * 1e6) / 1e6;

describe("linking", () => {
  it("keeps an object where it stands as it is linked and unlinked, under turned, scaled and mirrored parents", () => {
    const parents: Partial<Transform>[] = [
      { position: [10, -4, 2], rotation: [30, 45, 60] }, { position: [0, 5, 0], rotation: [0, 0, 90], scale: [2, 2, 2] }, { scale: [-1, 1, 1], rotation: [0, 20, 0] },
    ];
    for (const transform of parents) {
      const scene = sceneOf(box("n1", transform), box("n2", { position: [3, 4, 5], rotation: [10, 20, 30], scale: [1, 2, 3] }));
      const linked = linkNodes(scene, ["n2"], "n1");
      expect([linked.linked, linked.refused, node(linked.scene, "n2").parent]).toEqual([["n2"], [], "n1"]);
      sameMatrix(worldMatrix(linked.scene, "n2"), worldMatrix(scene, "n2"));
      const unlinked = linkNodes(linked.scene, ["n2"], undefined).scene;
      expect(node(unlinked, "n2").parent).toBeUndefined();
      sameMatrix(worldMatrix(unlinked, "n2"), worldMatrix(scene, "n2"));
    }
  });

  it("refuses loops and leaves what is already linked", () => {
    const scene = sceneOf(box("n1"), box("n2", {}, { parent: "n1" }), box("n3", {}, { parent: "n2" }));
    const loop = linkNodes(scene, ["n1"], "n3");
    expect([loop.scene, loop.refused]).toEqual([scene, ["Boxn1 cannot hang from Boxn3, which hangs from it."]]);
    expect(linkNodes(scene, ["n2"], "n1").scene).toBe(scene);
  });

  it("carries keys into the new parent's space, so the motion stays the same and a spin stays a spin", () => {
    const animation = {
      position: [[0, [0, 0, 0]], [10, [10, 0, 0]], [20, [10, 10, 0]]],
      rotation: [[0, [0, 0, 0]], [10, [0, 0, 360]], [20, [0, 0, 720]]],
    };
    const scene = sceneOf(box("n1", { position: [5, 0, 0], rotation: [0, 0, 90], scale: [2, 2, 2] }), box("n2", {}, { animation }));
    const linked = linkNodes(scene, ["n2"], "n1").scene;
    for (const frame of [0, 5, 10, 15, 20]) sameMatrix(worldMatrix(sceneAt(linked, frame), "n2"), worldMatrix(sceneAt(scene, frame), "n2"));
    const turns = node(linked, "n2").animation!.rotation!.map((key) => key.value[2]);
    expect([turns[1]! - turns[0]!, turns[2]! - turns[1]!]).toEqual([360, 360]);
  });

  it("hangs what hung from a deleted object from the next object above it, and clones keep their links", () => {
    const scene = sceneOf(box("n1", { position: [0, 0, 10] }), box("n2", { position: [5, 0, 0] }, { parent: "n1" }), box("n3", { position: [0, 5, 0] }, { parent: "n2" }));
    const without = removeNodes(scene, new Set(["n2"]));
    expect(node(without, "n3").parent).toBe("n1");
    expect(at(without, "n3").map(round)).toEqual(at(scene, "n3").map(round));
    expect(node(removeNodes(scene, new Set(["n1", "n2"])), "n3").parent).toBeUndefined();
    const both = cloneNodes(scene, ["n2", "n3"]);
    expect(both.ids.map((id) => node(both.scene, id).parent)).toEqual(["n1", both.ids[0]]);
    const one = cloneNodes(scene, ["n3"]);
    expect(node(one.scene, one.ids[0]!).parent).toBe("n2");
  });

  it("keeps an object from a newer release where it stands when its parent goes, in a file that opens again", () => {
    const raw = { id: "n3", name: "Future", kind: "hologram", parent: "n2", transform: { position: [1, 0, 0] }, charge: 9 };
    const scene = sceneOf(box("n1", { position: [0, 0, 10] }), box("n2", { position: [5, 0, 0] }, { parent: "n1" }), { type: "foreign", id: "n3", name: "Future", kind: "hologram", raw });
    const moved = removeNodes(scene, new Set(["n2"])).nodes.find((item) => item.id === "n3") as ForeignNode;
    expect(moved.raw).toMatchObject({ parent: "n1", charge: 9, transform: { position: [6, 0, 0] } });
    const gone = removeNodes(scene, new Set(["n1", "n2"]));
    const free = gone.nodes.find((item) => item.id === "n3") as ForeignNode;
    expect(free.raw.parent).toBeUndefined();
    expect(free.raw.transform).toMatchObject({ position: [6, 0, 10] });
    expect(() => sceneFromJson(JSON.parse(JSON.stringify(sceneToJson(gone))))).not.toThrow();
  });

  it("never keys a link, even with Auto Key on", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => addNode(addNode(scene, box("n1", { position: [0, 0, 10], rotation: [0, 0, 45] })), box("n2", { position: [5, 0, 0] })));
    session.setAutoKey(true);
    session.setFrame(10);
    session.apply("Link", (scene) => linkNodes(scene, ["n2"], "n1").scene);
    const linked = node(session.stored(), "n2");
    expect([linked.parent, linked.animation]).toEqual(["n1", undefined]);
    expect(at(session.scene(), "n2").map(round)).toEqual([5, 0, 0]);
  });
});
