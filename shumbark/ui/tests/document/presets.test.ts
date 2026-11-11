// @vitest-environment node
import { DirectionalLight, PointLight, SpotLight } from "three";
import { describe, expect, it } from "vitest";
import { materialFromJson, materialToJson } from "../../src/document/materials";
import { nodeFromJson } from "../../src/document/nodeJson";
import { MATERIAL_PRESETS, presetMaterial, QUALITY, QUALITY_LEVELS, qualityOf } from "../../src/document/presets";
import { DEFAULT_RENDER, newScene, type Scene } from "../../src/document/scene";
import { buildRenderScene } from "../../src/render/renderScene";
import { cameraFrame, homeView } from "../../src/viewports/views";

describe("render quality levels", () => {
  it("run from Draft to Extra High, Medium being how a new scene renders, each told by the renderer's own settings", () => {
    expect([qualityOf(DEFAULT_RENDER), qualityOf({ ...DEFAULT_RENDER, renderer: "path_tracer" })]).toEqual(["medium", "medium"]);
    for (const level of QUALITY_LEVELS) {
      for (const renderer of ["scanline", "path_tracer"] as const) expect(qualityOf({ ...DEFAULT_RENDER, ...QUALITY[level], renderer })).toBe(level);
    }
    const samples = QUALITY_LEVELS.map((level) => QUALITY[level].samples), bounces = QUALITY_LEVELS.map((level) => QUALITY[level].bounces);
    expect([samples, bounces.every((value, index) => index === 0 || value > bounces[index - 1]!)]).toEqual([[64, 256, 1024, 4096, 16384], true]);
    // The Path Tracer's levels are told by the noise they leave, each half the last's (Draft's twice Low's).
    expect(QUALITY_LEVELS.map((level) => QUALITY[level].noiseThreshold)).toEqual([0.08, 0.04, 0.02, 0.01, 0.005]);
    expect([qualityOf({ ...DEFAULT_RENDER, renderer: "path_tracer", noiseThreshold: 0 }), qualityOf({ ...DEFAULT_RENDER, noiseThreshold: 0 })]).toEqual([undefined, "medium"]);
    // A setting of one's own is Custom for its renderer only.
    const own = { ...DEFAULT_RENDER, samples: 300 };
    expect([qualityOf({ ...own, renderer: "path_tracer" }), qualityOf(own)]).toEqual([undefined, "medium"]);
    expect(qualityOf({ ...DEFAULT_RENDER, antialias: false })).toBeUndefined();
  });

  it("scale every light's shadow map in scanline renders, grown at most to a limit unless the light asks for more", () => {
    const light = (id: string, kind: string, size: number) => nodeFromJson({ id, kind, name: id, params: { shadows: true, shadow_map_size: size }, transform: { position: [0, 0, 100] } });
    const box = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" });
    const scene: Scene = { ...newScene(), nodes: [box, light("spot", "spot_light", 2048), light("omni", "omni_light", 2048), light("sun", "directional_light", 8192)] };
    const sizes = (shadowQuality: number, maxShadowSize = 16384) => {
      const built = buildRenderScene(scene, { shadows: true, frame: cameraFrame(homeView("perspective", scene.grid)), maxShadowSize, shadowQuality });
      const of = (type: typeof SpotLight | typeof PointLight | typeof DirectionalLight) => (built.scene.children.find((child) => child instanceof type) as SpotLight).shadow.mapSize.x;
      const result = [of(SpotLight), of(PointLight), of(DirectionalLight)];
      built.dispose();
      return result;
    };
    expect([sizes(1), sizes(0.5), sizes(2), sizes(4)]).toEqual([[2048, 2048, 8192], [1024, 1024, 4096], [4096, 4096, 8192], [8192, 4096, 8192]]);
    // Within what the renderer holds, whatever the quality.
    expect(sizes(4, 4096)).toEqual([4096, 4096, 4096]);
  });
});

describe("material presets", () => {
  it("are twenty named materials whose values and maps a scene file keeps as they are", () => {
    expect([MATERIAL_PRESETS.length, new Set(MATERIAL_PRESETS.map((preset) => preset.name)).size]).toEqual([20, 20]);
    for (const preset of MATERIAL_PRESETS) {
      const material = presetMaterial(preset, "mat1");
      expect(materialFromJson(materialToJson(material))).toEqual(material);
    }
  });

  it("fill a material with their values over the defaults, and their procedural maps", () => {
    const named = (name: string) => presetMaterial(MATERIAL_PRESETS.find((preset) => preset.name === name)!);
    expect(named("Clear Glass").params).toMatchObject({ refraction: 100, ior: 1.52, glossiness: 100, opacity: 100, coat: 0 });
    expect([named("Velvet").params.sheen, named("Car Paint").params.coat, named("Gold").params.metalness]).toEqual([100, 100, 100]);
    // Bricks rise from their mortar: the Bump map's bricks are white and its mortar black.
    expect(named("Brick").maps?.bump?.params).toMatchObject({ brick: "#ffffff", mortar: "#000000", variation: 0 });
    expect([named("Polished Marble").maps?.diffuse?.type, named("Wall Paint").maps]).toEqual(["marble", undefined]);
  });
});
