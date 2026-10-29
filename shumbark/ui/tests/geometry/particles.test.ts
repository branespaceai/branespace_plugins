// @vitest-environment node
import { describe, expect, it } from "vitest";
import { sceneAt } from "../../src/document/animation";
import { removeNodes } from "../../src/document/edits";
import { evaluateNode } from "../../src/document/evaluate";
import { type GeometryNode, type SceneNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { faceCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { gatherExport } from "../../src/files/exchange/formats";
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

  it("come to rest on a Deflector they can no longer leave, and show in exports", () => {
    // One drop that lives 1000 frames, falling onto a deflector 50 below.
    const resting = (bounce: number) => {
      const scene = sceneOf(spray({ life: 1000 }), warp("n2", "gravity", { strength: 1 }), warp("n3", "deflector", { width: 1000, length: 1000, bounce }, [0, 0, -50]));
      return bindWarp(bindWarp(scene, "n1", "n2"), "n1", "n3");
    };
    // At rest a drop points down on the deflector, its corners' mean half a unit above it.
    for (const frame of [10, 500]) expect(height(shown(resting(0), frame))).toBeCloseTo(-49.5, 3);
    expect(height(shown(resting(0.5), 500))).toBeCloseTo(-49.5, 2);
    const exported = gatherExport(sceneAt(resting(0), 10), { generator: "test" });
    expect(faceCount(exported.meshes.find((mesh) => mesh.name === "Spray001")!.mesh)).toBe(4);
  });

  it("slide off a Deflector's edge when Wind pushes them along it, and fall on from there", () => {
    // Wind turned to blow along +X, as hard as Gravity pulls down, onto a 40 by 40 deflector 50 below.
    const wind = nodeFromJson({ id: "n4", kind: "wind", name: "Wind001", params: { strength: 1 }, transform: { position: [0, 0, 0], rotation: [0, -90, 0] } });
    const scene = sceneOf(spray({ life: 1000 }), warp("n2", "gravity", { strength: 1 }), warp("n3", "deflector", { width: 40, length: 40, bounce: 0 }, [0, 0, -50]), wind);
    const bound = ["n2", "n3", "n4"].reduce((current, id) => bindWarp(current, "n1", id), scene);
    // Sliding, the drop lies along the way it moves, on the deflector; past its edge it falls.
    expect(Math.abs(height(shown(bound, 10)) + 50)).toBeLessThan(1);
    expect(height(shown(bound, 100))).toBeLessThan(-200);
  });

  it("let go of a space warp that is deleted, so a later object with its id is not bound", () => {
    const scene = bindWarp(sceneOf(spray(), warp("n2", "gravity", { strength: 1 })), "n1", "n2");
    expect((removeNodes(scene, new Set(["n2"])).nodes[0] as GeometryNode).warps).toBeUndefined();
  });

  it("make each snowflake of twelve convex kites, six a side", () => {
    const snow = nodeFromJson({ id: "n1", kind: "snow", name: "Snow001", color: "#ffffff", params: { count: 1, life: 100, speed: 1, flake_size: 4 } });
    const flake = shown(sceneOf(snow), 10);
    expect(faceCount(flake)).toBe(12);
    expect(Array.from({ length: 12 }, (_, face) => flake.faceStarts[face + 1]! - flake.faceStarts[face]!)).toEqual(Array(12).fill(4));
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
