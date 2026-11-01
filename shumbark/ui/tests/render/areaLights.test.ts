// @vitest-environment node
import { BackSide, Mesh, SpotLight, Vector3, type MeshBasicMaterial } from "three";
import { describe, expect, it } from "vitest";
import { LIGHT_GROUPS, LIGHT_PARAMS } from "../../src/document/lights";
import type { LightNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { lightIntensity, panelGlow, threeLight } from "../../src/render/lighting";
import { buildRenderScene } from "../../src/render/renderScene";
import { SURFACE_FLAGS, SURFACE_TEXELS, traceScene } from "../../src/render/traceScene";
import { cameraFrame, homeView } from "../../src/viewports/views";

const round = (value: number) => Math.round(value * 1e4) / 1e4;
const box = () => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" });
const panel = (params: Record<string, unknown> = {}, scale: [number, number, number] = [1, 1, 1]) =>
  nodeFromJson({ id: "l1", kind: "area_light", name: "FArea001", params, transform: { position: [0, 0, 100], scale } }) as LightNode;
const settings = { width: 640, height: 480, transparent: false, depthOfField: false, fStop: 2.8 };
const frame = (scene: Scene) => cameraFrame(homeView("perspective", scene.grid));

describe("area lights", () => {
  it("shine from one side of their panel, standing in viewports and scanline renders for an inverse-square spot light across a half turn", () => {
    expect(LIGHT_GROUPS.area.map((group) => group.title)).toEqual(["General Parameters", "Area Light Parameters", "Shadow Parameters"]);
    expect(LIGHT_PARAMS.area.map((spec) => spec.key)).toEqual(["on", "color", "kelvin", "units", "intensity", "multiplier", "shadows", "width", "length", "decay_start", "visible", "shadow_map_size", "sample_range"]);
    const made = panel();
    expect([made.kind, made.params.width, made.params.length, made.params.decay_start, made.params.visible, nodeToJson(made).kind]).toEqual(["area", 40, 40, 100, true, "area_light"]);
    const light = threeLight(made) as SpotLight;
    // At Decay Start it lights a white surface as fully as an Inverse Square light does: π times 100² before the square of the distance.
    expect([light instanceof SpotLight, light.angle, light.penumbra, light.decay, round(light.intensity)]).toEqual([true, Math.PI / 2, 1, 2, round(Math.PI * 10000)]);
    // Its face glows with that intensity over the panel's area, as its scale makes it.
    expect(round(panelGlow(panel({ width: 20, length: 10 })).r)).toBe(round((Math.PI * 10000) / 200));
    expect(round(panelGlow(panel({ width: 20, length: 10 }, [2, 1, 1])).r)).toBe(round((Math.PI * 10000) / 400));
    expect([lightIntensity(panel({ on: false })), panelGlow(panel({ on: false })).r, threeLight(panel({ on: false }))]).toEqual([Math.PI * 10000, 0, undefined]);
  });

  it("show their glowing face in renders where they show in renders, and the Path Tracer shines them from the panel instead", () => {
    const scene: Scene = { ...newScene(), nodes: [box(), panel({ width: 20, length: 10 })] };
    const built = buildRenderScene(scene, { shadows: false, frame: frame(scene) });
    const face = built.scene.children.find((child) => child.userData.panel) as Mesh | undefined;
    expect([face instanceof Mesh, (face?.material as MeshBasicMaterial | undefined)?.side, face?.castShadow]).toEqual([true, BackSide, false]);
    built.dispose();
    const unseen: Scene = { ...scene, nodes: [box(), panel({ width: 20, length: 10, visible: false })] };
    const hidden = buildRenderScene(unseen, { shadows: false, frame: frame(unseen) });
    expect(hidden.scene.children.some((child) => child.userData.panel)).toBe(false);
    hidden.dispose();

    const traced = traceScene(scene, homeView("perspective", scene.grid), 4 / 3, settings);
    // The box's twelve triangles and the panel's two; no light of the other kinds.
    expect([traced.positions.length / 9, traced.lights.length]).toEqual([14, 0]);
    const surface = traced.surfaceOf[12]!, values = [...traced.surfaces.slice(surface * SURFACE_TEXELS * 4, (surface + 1) * SURFACE_TEXELS * 4)].map(round);
    expect([traced.surfaceOf[13], surface === traced.surfaceOf[0]]).toEqual([surface, false]);
    expect([values.slice(0, 4), values.slice(8, 11), values[19]]).toEqual([[0, 0, 0, 1], new Array(3).fill(round((Math.PI * 10000) / 200)), SURFACE_FLAGS.face]);
    for (const triangle of [12, 13]) {
      const corner = (k: number) => new Vector3(...traced.positions.slice(triangle * 9 + k * 3, triangle * 9 + k * 3 + 3));
      // Each triangle's edges cross towards the side the panel shines to, down its local -Z.
      const crossed = corner(1).sub(corner(0)).cross(corner(2).sub(corner(0)));
      expect([round(crossed.normalize().z), [0, 1, 2].every((k) => Math.abs(corner(k).x) <= 10 && Math.abs(corner(k).y) <= 5 && corner(k).z === 100)]).toEqual([-1, true]);
      expect([...traced.normals.slice(triangle * 9, triangle * 9 + 9)].map(round)).toEqual([0, 0, -1, 0, 0, -1, 0, 0, -1]);
    }
    // Its glow is the panel's area times its brightness, all of its intensity.
    expect(traced.glow.length).toBe(14);
    expect(traced.glow[12]! + traced.glow[13]!).toBeCloseTo(Math.PI * 10000, 1);
    const shy = traceScene(unseen, homeView("perspective", unseen.grid), 4 / 3, settings);
    expect(shy.surfaces[shy.surfaceOf[12]! * SURFACE_TEXELS * 4 + 19]).toBe(SURFACE_FLAGS.face | SURFACE_FLAGS.hidden);
  });

  it("cast scanline shadows from a map no wider than the objects need, under a half turn", () => {
    const scene: Scene = { ...newScene(), nodes: [box(), panel({ shadows: true })] };
    const built = buildRenderScene(scene, { shadows: true, frame: frame(scene) });
    const light = built.scene.children.find((child) => child instanceof SpotLight) as SpotLight;
    // The box is small and straight below, so the map is far narrower than the light's half turn.
    expect([light.castShadow, light.shadow.focus > 0, light.shadow.focus < 0.5]).toEqual([true, true, true]);
    built.dispose();
  });
});
