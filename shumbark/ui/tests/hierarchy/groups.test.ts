// @vitest-environment node
import { Matrix4, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode, cloneNodes, removeNodes, setSelectionSet } from "../../src/document/edits";
import { type GroupNode, type PrimitiveNode, type SceneNode, type Transform } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import {
  attachNodes, closeGroups, detachNodes, explodeNodes, groupNodes, openGroups, selectionUnits, ungroupNodes, unitOf,
} from "../../src/hierarchy/groups";
import { worldMatrix } from "../../src/hierarchy/links";

const box = (id: string, transform: Partial<Transform> = {}, extra: Record<string, unknown> = {}) => nodeFromJson({
  id, kind: "box", name: `Box${id}`, color: "#1a9a70", params: { width: 10, length: 10, height: 10 }, transform, ...extra,
}) as PrimitiveNode;
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const node = <N extends SceneNode = PrimitiveNode>(scene: Scene, id: string) => scene.nodes.find((item) => item.id === id) as N;
const sameMatrix = (a: Matrix4, b: Matrix4) => a.elements.forEach((value, index) => expect(value).toBeCloseTo(b.elements[index]!, 6));
const at = (scene: Scene, id: string) => new Vector3().setFromMatrixPosition(worldMatrix(scene, id)).toArray().map((value) => Math.round(value * 1e6) / 1e6);

describe("groups", () => {
  const scene = sceneOf(box("n1", { position: [-20, 0, 0] }), box("n2", { position: [20, 0, 0] }), box("n3", { position: [0, 50, 0] }));

  it("group the selection under a closed head at the middle of its geometry, each member where it stood", () => {
    const { scene: grouped, id } = groupNodes(scene, ["n1", "n2"], "Group001");
    const head = node<GroupNode>(grouped, id!);
    expect([head.type, head.name, head.open, at(grouped, id!)]).toEqual(["group", "Group001", false, [0, 0, 5]]);
    expect([node(grouped, "n1").parent, node(grouped, "n2").parent, node(grouped, "n3").parent]).toEqual([id, id, undefined]);
    for (const member of ["n1", "n2"]) sameMatrix(worldMatrix(grouped, member), worldMatrix(scene, member));
    expect([unitOf(grouped, "n1"), selectionUnits(grouped, ["n1", "n2", id!, "n3"])]).toEqual([id, [id, "n3"]]);
  });

  it("select a closed group whole from any member, and its members one by one once it is open", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", () => scene);
    session.apply("Group", (current) => groupNodes(current, ["n1", "n2"], "Group001").scene);
    const head = session.scene().nodes.find((item) => item.type === "group")!.id;
    session.select(["n1"]);
    expect(session.selection()).toEqual([head, "n1", "n2"]);
    session.apply("Open", (current) => openGroups(current, [head]), [head]);
    session.select(["n1"]);
    expect(session.selection()).toEqual(["n1"]);
    session.apply("Close", (current) => closeGroups(current, ["n1"]));
    expect(session.selection()).toEqual([head, "n1", "n2"]);
  });

  it("attach to a group, detach from an open one, and drop a group that loses its last member", () => {
    const { scene: grouped, id } = groupNodes(scene, ["n1"], "Group001");
    const attached = attachNodes(grouped, ["n3"], id!).scene;
    expect(node(attached, "n3").parent).toBe(id);
    sameMatrix(worldMatrix(attached, "n3"), worldMatrix(scene, "n3"));
    const open = openGroups(attached, [id!]);
    expect(detachNodes(attached, ["n3"])).toBe(attached);
    const detached = detachNodes(open, ["n3"]);
    expect(node(detached, "n3").parent).toBeUndefined();
    const emptied = detachNodes(openGroups(grouped, [id!]), ["n1"]);
    expect(emptied.nodes.some((item) => item.id === id)).toBe(false);
  });

  it("ungroup and explode, keeping members where they stand; delete and clone groups whole", () => {
    const inner = groupNodes(scene, ["n1", "n2"], "Inner");
    const outer = groupNodes(inner.scene, [inner.id!, "n3"], "Outer");
    const ungrouped = ungroupNodes(outer.scene, [outer.id!]);
    expect([ungrouped.nodes.some((item) => item.id === outer.id), node(ungrouped, inner.id!).parent, node(ungrouped, "n3").parent]).toEqual([false, undefined, undefined]);
    const exploded = explodeNodes(outer.scene, [outer.id!]);
    expect(exploded.nodes.map((item) => [item.id, (item as PrimitiveNode).parent])).toEqual([["n1", undefined], ["n2", undefined], ["n3", undefined]]);
    for (const member of ["n1", "n2", "n3"]) sameMatrix(worldMatrix(exploded, member), worldMatrix(scene, member));
    const whole = [outer.id!, inner.id!, "n1", "n2", "n3"];
    expect(removeNodes(outer.scene, new Set(whole)).nodes).toEqual([]);
    const copies = cloneNodes(outer.scene, whole);
    const copyOf = (id: string) => copies.ids[outer.scene.nodes.findIndex((item) => item.id === id)]!;
    expect(node(copies.scene, copyOf("n1")).parent).toBe(copyOf(inner.id!));
  });

  it("let go of a group head its last member's deletion left empty, in named selection sets too", () => {
    let scene = addNode(addNode(newScene(), nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" })), nodeFromJson({ id: "n2", kind: "sphere", name: "Sphere001", color: "#1a9a70" }));
    const grouped = groupNodes(scene, ["n1"], "Group001");
    scene = setSelectionSet(grouped.scene, "Set A", [grouped.id!, "n1", "n2"]);
    const after = removeNodes(scene, new Set(["n1"]));
    expect([after.nodes.some((node) => node.id === grouped.id), after.selectionSets.find((set) => set.name === "Set A")!.nodes]).toEqual([false, ["n2"]]);
  });
});
