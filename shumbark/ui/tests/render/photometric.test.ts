/** Lights in real units, light profiles on lights and in scene files, and how the Path Tracer chooses among lights. */
import { DirectionalLight, PointLight, SpotLight } from "three";
import { describe, expect, it } from "vitest";
import { addNode, setLightProfile, setParam } from "../../src/document/edits";
import { LIGHT_PARAMS, lumensPerCandela } from "../../src/document/lights";
import type { LightNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene, type Units } from "../../src/document/scene";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";
import { ComputeClient } from "../../src/platform/compute/client";
import { decayExponent, lightIntensity, panelGlow, threeLight } from "../../src/render/lighting";
import { LIGHT_TEXELS, lightPicks, traceScene } from "../../src/render/traceScene";
import { PROFILE_PHI, PROFILE_THETA, readProfile } from "../../src/textures/ies";
import { homeView } from "../../src/viewports/views";

const light = (kind: string, params: Record<string, unknown> = {}, extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id: "l1", kind, name: "Light001", params, ...extra }) as LightNode;
const close = (value: number, expected: number) => Math.abs(value - expected) <= Math.abs(expected) * 1e-6;
/** A downlight profile whose peak is 600 candela, all its light below the horizon, falling as the cosine. */
const downlight = () => {
  const thetas = Array.from({ length: 19 }, (_, k) => k * 5);
  const text = ["IESNA:LM-63-2002", "TILT=NONE", `1 -1 1 ${thetas.length} 1 1 2 0 0 0`, "1 1 40", thetas.join(" "), "0",
    thetas.map((theta) => (600 * Math.cos((theta * Math.PI) / 180)).toFixed(4)).join(" ")].join("\n");
  return readProfile("downlight.ies", new Blob([text]));
};
const withLight = (node: LightNode, units: Units = "meters"): Scene => addNode({ ...newScene(), units }, node);

describe("lights in real units", () => {
  it("offer candela and lumens beside the Multiplier, lux on a direct light, and begin as the classic Multiplier", () => {
    const units = (kind: keyof typeof LIGHT_PARAMS) => LIGHT_PARAMS[kind].find((spec) => spec.key === "units")?.options?.map(([value]) => value);
    expect([units("omni"), units("spot"), units("area"), units("directional"), units("sun")])
      .toEqual([["multiplier", "candela", "lumens"], ["multiplier", "candela", "lumens"], ["multiplier", "candela", "lumens"], ["multiplier", "lux"], undefined]);
    const classic = light("omni_light", { multiplier: 2, decay: "inverse", decay_start: 10 });
    expect([classic.params.units, classic.params.intensity, lightIntensity(classic), decayExponent(classic)]).toEqual(["multiplier", 1000, 2 * Math.PI * 10, 1]);
  });

  it("shine candela over the square of a scene unit in metres, falling with the distance squared whatever their Decay, the Multiplier dimming them", () => {
    const candela = light("omni_light", { units: "candela", intensity: 1000, multiplier: 0.5, decay: "none" });
    expect([lightIntensity(candela, "meters"), close(lightIntensity(candela, "generic"), 500 / 0.0254 ** 2), decayExponent(candela)]).toEqual([500, true, 2]);
    expect((threeLight(candela, "centimeters") as PointLight).decay).toBe(2);
  });

  it("spread lumens over the solid angle the light fills: all round, a spot light's cone, an area light's panel", () => {
    const omni = light("omni_light", { units: "lumens", intensity: 4000 * Math.PI });
    expect(close(lightIntensity(omni, "meters"), 1000)).toBe(true);
    const spot = light("spot_light", { units: "lumens", intensity: 1000, hotspot: 40, falloff: 60 });
    const cone = 2 * Math.PI * (1 - (Math.cos((60 * Math.PI) / 360) + Math.cos((40 * Math.PI) / 360)) / 2);
    expect([close(lumensPerCandela("spot", spot.params), cone), close(lightIntensity(spot, "meters"), 1000 / cone)]).toEqual([true, true]);
    // A panel of 2 m by 1 m giving 600 candela straight out glows at 300 candela a square metre.
    const panel = light("area_light", { units: "candela", intensity: 600, width: 2, length: 1 });
    expect([lightIntensity(panel, "meters"), close(panelGlow(panel, "meters").r, 300)]).toEqual([600, true]);
    expect(close(lightIntensity(light("area_light", { units: "lumens", intensity: 600 * Math.PI }), "meters"), 600)).toBe(true);
  });

  it("light a surface facing a direct light in lux at its Intensity", () => {
    const sunlike = threeLight(light("directional_light", { units: "lux", intensity: 50000, multiplier: 0.5 })) as DirectionalLight;
    expect(sunlike.intensity).toBe(25000);
    expect(() => light("directional_light", { units: "candela" })).toThrow(/out of range/);
  });

  it("keep a light as bright when its units change between candela and lumens", () => {
    let scene = withLight(light("omni_light", { units: "candela", intensity: 1000 }));
    scene = setParam(scene, "l1", "units", "lumens");
    expect((scene.nodes[0] as LightNode).params.intensity).toBe(12566.4);
    scene = setParam(scene, "l1", "units", "candela");
    expect((scene.nodes[0] as LightNode).params.intensity).toBe(1000);
    // From the Multiplier the number stays as it was: a classic light has no real units to convert.
    expect((setParam(withLight(light("omni_light", { intensity: 750 })), "l1", "units", "lumens").nodes[0] as LightNode).params.intensity).toBe(750);
  });
});

describe("light profiles on lights", () => {
  it("take the profile's own candela or lumens on lights in real units, and shape the light by it, a spot's cone aside", async () => {
    const profile = await downlight();
    const chosen = (units: string) => (setLightProfile(withLight(light("spot_light", { units })), "l1", profile).nodes[0] as LightNode);
    // In lumens a profile's light is its peak candela times its own solid angle: π for light falling as the cosine.
    const lumens = chosen("lumens").params.intensity as number;
    expect([chosen("candela").params.intensity, Math.abs(lumens - 600 * Math.PI) < 2, chosen("multiplier").params.intensity]).toEqual([600, true, 1000]);
    expect(Math.abs(lightIntensity(chosen("lumens"), "meters") - 600) < 0.01).toBe(true);
    expect([threeLight(chosen("candela"), "meters", true) instanceof PointLight, threeLight(chosen("candela"), "meters") instanceof SpotLight]).toEqual([true, true]);
    const removed = setLightProfile(withLight(chosen("candela")), "l1", undefined).nodes[0] as LightNode;
    expect(["profile" in removed, removed.params.intensity]).toEqual([false, 600]);
    expect(setLightProfile(withLight(light("directional_light")), "l1", profile).nodes[0]).not.toHaveProperty("profile");
  });

  it("travel in scene files as pictures do, by digest, and keep a profile on another kind as a field it does not know", async () => {
    const profile = await downlight();
    const scene = setLightProfile(withLight(light("omni_light", { units: "candela" })), "l1", profile);
    expect(nodeToJson(scene.nodes[0]!)).toMatchObject({ profile: { name: "downlight.ies", sha256: profile.sha256 } });
    const compute = new ComputeClient();
    const opened = (await decodeSceneFile(await encodeSceneFile(scene, [], compute), compute)).scene.nodes[0] as LightNode;
    expect([opened.profile?.name, opened.profile?.sha256, opened.profile?.bytes?.length]).toEqual(["downlight.ies", profile.sha256, profile.bytes!.length]);
    const direct = light("directional_light", {}, { profile: { name: "x.ies", sha256: profile.sha256 } });
    expect(["profile" in direct, (direct as LightNode & { extra: Record<string, unknown> }).extra.profile]).toEqual([false, { name: "x.ies", sha256: profile.sha256 }]);
    expect(() => light("omni_light", {}, { profile: { name: "x.ies", sha256: "nope" } })).toThrow(/light profile of Light001/);
  });

  it("reach the Path Tracer as a grid with the light's way down and its way across at 0°", async () => {
    const profile = await downlight();
    const scene = setLightProfile(withLight(light("omni_light", {}, { transform: { position: [0, 0, 50], rotation: [0, 0, 90], scale: [1, 1, 1] } })), "l1", profile);
    const traced = traceScene(scene, homeView("perspective", scene.grid), 4 / 3, { width: 32, height: 24, transparent: false, depthOfField: false, fStop: 2.8 });
    const texels = [...traced.lights.slice(0, LIGHT_TEXELS * 4)].map((value) => Math.round(value * 1000) / 1000 + 0);
    expect([traced.profiles.length, texels.slice(8, 11), texels.slice(16, 20)]).toEqual([PROFILE_THETA * PROFILE_PHI, [0, 0, -1], [0, 1, 0, 0]]);
  });
});

describe("choosing among lights", () => {
  it("seeks each kind of light and each light as often as its share of the light, a quarter of the time evenly", () => {
    const picks = lightPicks(undefined, 1, [99, 0]);
    expect([picks.glow, picks.env, picks.lights]).toEqual([0, 0.75 * (1 / 100) + 0.125, [0.875, 0.125]]);
    expect(lightPicks(0, 0, [0, 0])).toEqual({ glow: 1 / 3, env: 1 / 3, lights: [0.5, 0.5] });
    expect(lightPicks(undefined, undefined, [])).toEqual({ glow: 0, env: 0, lights: [] });
  });

  it("gives a Daylight's sun most of the shadow rays beside classic lights", () => {
    const sun = nodeFromJson({ id: "l2", kind: "daylight", name: "Daylight001", params: {} }) as LightNode;
    const scene = addNode(withLight(light("omni_light"), "meters"), sun);
    const traced = traceScene(scene, homeView("perspective", scene.grid), 4 / 3, { width: 32, height: 24, transparent: false, depthOfField: false, fStop: 2.8 });
    const shares = [0, 1].map((index) => traced.lights[index * LIGHT_TEXELS * 4 + 15]!);
    expect([shares[1]! > 0.8, shares[0]! >= 0.125, Math.abs(shares[0]! + shares[1]! - 1) < 1e-6]).toEqual([true, true, true]);
  });
});
