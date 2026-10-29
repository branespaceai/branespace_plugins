// @vitest-environment node
import { describe, expect, it } from "vitest";
import { sceneAt } from "../../src/document/animation";
import { evaluateNode } from "../../src/document/evaluate";
import { nodeFromJson, type GeometryNode, type SceneNode } from "../../src/document/nodes";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { faceCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { bindingRefusal, bindWarp, unbindWarp, worldMesh } from "../../src/hierarchy/world";

/** One drop at a time (Count 1 over a Life of 100), straight down at 10 a frame from an emitter at the origin. */
const spray = (params: Record<string, unknown> = {}) =>
  nodeFromJson({ id: "n1", kind: "spray", name: "Spray001", color: "#1a9a70", params: { count: 1, life: 100, speed: 10, drop_size: 2, ...params } });
const warp = (id: string, kind: string, params: Record<string, unknown> = {}, position = [0, 0, 0]) =>
  nodeFromJson({ id, kind, name: `${kind}${id}`, params, transform: { position } });
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const shown = (scene: Scene, frame: number, id = "n1"): PolyMesh => {
  const at = sceneAt(scene, frame);
  const node = at.nodes.find((item) => item.id === id) as GeometryNode;
  return worldMesh(at, node, evaluateNode(node).mesh);
};
/** The mean height of a mesh's vertices. */
const height = (mesh: PolyMesh) => {
  let total = 0;
  for (let index = 2; index < mesh.positions.length; index += 3) total += mesh.positions[index]!;
  return total / (mesh.positions.length / 3);
};

describe("particle systems", () => {
  it("emit Count particles over each Life, each flying from its birth alone", () => {
    const many = sceneOf(spray({ count: 100, life: 30 }));
    expect(faceCount(shown(many, 0))).toBe(4);
    expect(faceCount(shown(many, 60))).toBe(400);
    // A drop's middle lies a quarter of Drop Size behind the mean of its corners: at frame 10 it has fallen 100.
    expect(height(shown(sceneOf(spray()), 10))).toBeCloseTo(-100 + 0.5, 4);
    expect(shown(many, 60)).toBe(shown(many, 60));
    expect(sceneAt(many, 7).now).toBe(7);
  });

  it("fall faster under Gravity and bounce off a Deflector they are bound to", () => {
    let scene = sceneOf(spray(), warp("n2", "gravity", { strength: 1 }), warp("n3", "deflector", { width: 1000, length: 1000, bounce: 1 }, [0, 0, -50]));
    scene = bindWarp(scene, "n1", "n2");
    // 10 frames of 10 a frame, and half of 0.1 a frame per frame squared.
    expect(height(shown(scene, 10))).toBeCloseTo(-105 + 0.5, 3);
    scene = bindWarp(unbindWarp(scene, "n1", "n2"), "n1", "n3");
    // Down 50 to the deflector by frame 5, and back up as far by frame 10.
    expect(height(shown(scene, 10))).toBeCloseTo(-0.5, 3);
    // A deflector off to the side is missed.
    const aside = { ...scene, nodes: scene.nodes.map((node) => (node.id === "n3" ? warp("n3", "deflector", { width: 10, length: 10 }, [500, 0, -50]) : node)) };
    expect(height(shown(aside, 10))).toBeCloseTo(-100 + 0.5, 3);
  });

  it("move bound surfaces with Ripple, refuse bindings that do nothing, and round-trip through the file", () => {
    const plane = nodeFromJson({ id: "n4", kind: "plane", name: "Plane001", color: "#1a9a70", params: { length: 100, width: 100 } });
    let scene = sceneOf(spray(), plane, warp("n2", "gravity"), warp("n5", "ripple", { amplitude: 5, wavelength: 25, phase: 0.25 }));
    expect(bindingRefusal(scene, "n4", "n2")).toMatch(/particle systems only/);
    expect(bindingRefusal(scene, "n1", "n5")).toMatch(/not on particle systems/);
    scene = bindWarp(bindWarp(scene, "n4", "n5"), "n1", "n2");
    const own = evaluateNode(scene.nodes[1] as GeometryNode).mesh, moved = shown(scene, 0, "n4");
    // At the ripple's centre the wave stands a quarter turn on: sin(-90 degrees) of 5 down.
    const centre = [];
    for (let index = 0; index < own.positions.length; index += 3) {
      if (Math.abs(own.positions[index]!) < 1e-6 && Math.abs(own.positions[index + 1]!) < 1e-6) centre.push(moved.positions[index + 2]!);
    }
    expect(centre.length).toBeGreaterThan(0);
    for (const z of centre) expect(z).toBeCloseTo(-5, 4);
    const back = sceneFromJson(sceneToJson(scene));
    expect(back.nodes.map((node) => [node.type, "warps" in node ? node.warps : undefined])).toEqual([
      ["particles", ["n2"]], ["primitive", ["n5"]], ["warp", undefined], ["warp", undefined],
    ]);
    expect(() => sceneFromJson({ ...sceneToJson(scene), nodes: [{ ...(sceneToJson(scene).nodes as Record<string, unknown>[])[0], warps: ["n2", "n2"] }] }))
      .toThrow(/space warp bindings of Spray001/);
  });
});
