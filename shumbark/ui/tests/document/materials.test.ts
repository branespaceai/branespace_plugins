// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { assignMaterial, cloneNodes, removeMaterial, removeNodes, setEnvironment, setMaterialParam, setParam, setRenderSettings } from "../../src/document/edits";
import { collapseNodes } from "../../src/document/editmesh";
import { keepSpotCone } from "../../src/document/lights";
import { libraryImages, MATERIAL_PARAMS, materialFromJson, materialToJson, nextMaterialId, physical, withMap, withMapParam, type Material } from "../../src/document/materials";
import { type GeometryNode, type LightNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { DEFAULT_ENVIRONMENT, DEFAULT_RENDER, DEFAULT_SKY, newScene, sameEnvironment, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { defaults } from "../../src/geometry/objects/params";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";
import { newMap } from "../../src/textures/maps";

const box = (id: string, extra: Record<string, unknown> = {}) => nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70", ...extra });
const red: Material = { id: "mat1", name: "Red", params: { ...defaults(MATERIAL_PARAMS), diffuse: "#c83c28" }, extraParams: {}, extra: {} };
const geometryOf = (scene: Scene, id: string) => scene.nodes.find((node) => node.id === id) as GeometryNode;

describe("lights and cameras in scene files", () => {
  it("read and write each kind with defaults, keeping newer fields", () => {
    const spot = nodeFromJson({ id: "n1", kind: "spot_light", name: "FSpot001", params: { multiplier: 2, barn_doors: true }, transform: { position: [0, 0, 100] }, gobo: "x" }) as LightNode;
    expect(spot).toMatchObject({ type: "light", kind: "spot", hidden: false, frozen: false, extraParams: { barn_doors: true }, extra: { gobo: "x" } });
    expect(spot.params).toEqual({
      on: true, color: "#ffffff", kelvin: 6500, units: "multiplier", intensity: 1000, multiplier: 2, shadows: false, hotspot: 43, falloff: 45, decay: "none", decay_start: 40, shadow_map_size: 2048, sample_range: 4, light_radius: 0,
    });
    expect(nodeToJson(spot)).toMatchObject({ kind: "spot_light", gobo: "x", params: { barn_doors: true, multiplier: 2 } });
    expect(nodeFromJson(nodeToJson(spot))).toEqual(spot);
    const camera = nodeFromJson({ id: "n2", kind: "camera", name: "Camera001", params: { fov: 60 } });
    expect(camera).toMatchObject({ type: "camera", params: { fov: 60, target_distance: 160 } });
    expect(nodeFromJson({ id: "n3", kind: "omni_light", name: "Omni001" })).toMatchObject({ type: "light", kind: "omni" });
    expect(() => nodeFromJson({ id: "n4", kind: "camera", name: "Camera002", params: { fov: 179 } })).toThrow(/fov is out of range/);
    expect(() => nodeFromJson({ id: "n5", kind: "directional_light", name: "FDirect001", params: { color: "white" } })).toThrow(/color is out of range/);
  });

  it("survive a save and an open with materials, the environment and render settings", async () => {
    const compute = new ComputeClient();
    let scene: Scene = { ...newScene(), nodes: [box("n1"), nodeFromJson({ id: "n2", kind: "omni_light", name: "Omni001" }), nodeFromJson({ id: "n3", kind: "camera", name: "Camera001" })] };
    scene = assignMaterial(scene, ["n1"], red);
    scene = setEnvironment(scene, { background: 0x1e2a44, ambient: 0x202020 });
    const { extra: _, ...defaults } = DEFAULT_RENDER;
    scene = setRenderSettings(scene, { ...defaults, width: 320, height: 240, shadows: false, antialias: true });
    const json = sceneToJson(scene);
    expect(json).toMatchObject({ environment: { background: "#1e2a44", ambient: "#202020" }, render: { width: 320, height: 240, shadows: false, antialias: true } });
    expect((json.materials as unknown[]).length).toBe(1);
    const reopened = (await decodeSceneFile(await encodeSceneFile(scene, [], compute), compute)).scene;
    expect(reopened).toEqual(scene);
  });

  it("leave a plain scene's JSON as it was and refuse bad references and settings", () => {
    const plain = sceneToJson({ ...newScene(), nodes: [box("n1")] });
    expect(Object.keys(plain)).not.toContain("materials");
    expect(Object.keys(plain)).not.toContain("environment");
    expect(Object.keys(plain)).not.toContain("render");
    const base = { format: "shumbark.scene", version: 1, name: "S", units: "generic", grid: { spacing: 10, major_every: 10 } };
    expect(() => sceneFromJson({ ...base, nodes: [{ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", material: "mat9" }] })).toThrow(/material of Box001 is missing/);
    expect(() => sceneFromJson({ ...base, nodes: [], render: { width: 8 } })).toThrow(/render width/);
    expect(() => sceneFromJson({ ...base, nodes: [], environment: { ambient: "grey" } })).toThrow(/ambient colour/);
    // Settings from before the noise threshold trace every pixel to its samples, as they did.
    expect(sceneFromJson({ ...base, nodes: [], render: { height: 720, motion_blur: true } }).render).toEqual({ ...DEFAULT_RENDER, noiseThreshold: 0, height: 720, extra: { motion_blur: true } });
    expect(() => sceneFromJson({ ...base, nodes: [], materials: [{ id: "mat1", name: "A" }, { id: "mat1", name: "B" }] })).toThrow(/share an id/);
  });
});

describe("materials", () => {
  it("map the classic controls onto physically based values", () => {
    expect(physical(red.params)).toEqual({
      color: 0xc83c28, roughness: 0.7, metalness: 0, specularIntensity: 0.3, emissive: 0, opacity: 1, reflection: 0, refraction: 0, ior: 1.5,
      absorptionColor: 0xffffff, absorptionDepth: 0, coat: 0, coatRoughness: expect.closeTo(0.1, 6), sheen: 0, sheenColor: 0xffffff, sheenRoughness: 0.5,
    });
    expect(physical({ ...red.params, glossiness: 100, opacity: 25 })).toMatchObject({ roughness: 0.03, opacity: 0.25 });
    expect(physical({ ...red.params, reflection: 40, refraction: 100, ior: 2 })).toMatchObject({ reflection: 0.4, refraction: 1, ior: 2 });
    expect(materialFromJson({ id: "mat2", name: "Gold", params: { metalness: 100, anisotropy: 0.5 } })).toMatchObject({ params: { metalness: 100, diffuse: "#969696" }, extraParams: { anisotropy: 0.5 } });
    expect(nextMaterialId([{ id: "mat1" }, { id: "mat7" }, { id: "draft" }])).toBe("mat8");
  });

  it("join the library when assigned and leave it when nothing wears them", () => {
    const scene: Scene = { ...newScene(), nodes: [box("n1"), box("n2"), nodeFromJson({ id: "n3", kind: "omni_light", name: "Omni001" })] };
    const worn = assignMaterial(scene, ["n1", "n2", "n3"], red);
    expect(worn.materials).toEqual([red]);
    expect([geometryOf(worn, "n1").material, geometryOf(worn, "n2").material]).toEqual(["mat1", "mat1"]);
    expect(assignMaterial(worn, ["n1"], red)).toBe(worn);
    expect(assignMaterial(scene, ["n3"], red)).toBe(scene);
    const one = removeNodes(worn, new Set(["n1"]));
    expect(one.materials).toEqual([red]);
    expect(removeNodes(one, new Set(["n2"])).materials).toEqual([]);
    const bare = removeMaterial(worn, ["n1", "n2"]);
    expect([bare.materials, "material" in geometryOf(bare, "n1")]).toEqual([[], false]);
    const changed = setMaterialParam(worn, "mat1", "glossiness", 80);
    expect([changed.materials[0]!.params.glossiness, changed.nodes]).toEqual([80, worn.nodes]);
  });

  it("stay on clones and collapsed meshes", () => {
    const worn = assignMaterial({ ...newScene(), nodes: [box("n1")] }, ["n1"], red);
    const cloned = cloneNodes(worn, ["n1"]);
    expect(geometryOf(cloned.scene, cloned.ids[0]!).material).toBe("mat1");
    expect(geometryOf(collapseNodes(worn, ["n1"]), "n1")).toMatchObject({ type: "mesh", material: "mat1" });
  });
});

describe("material maps", () => {
  it("read and write maps, keeping channels and map types from a newer release", () => {
    const stored = {
      id: "mat1", name: "Brick", params: { reflection: 20 },
      maps: { diffuse: { type: "bricks", params: { rows: 12 } }, bump: { type: "cellular", params: {} }, specular: { type: "noise" } },
    };
    const read = materialFromJson(stored);
    expect([Object.keys(read.maps!), read.maps!.diffuse!.params.rows, read.params.reflection]).toEqual([["diffuse"], 12, 20]);
    expect(read.extraMaps).toEqual({ bump: { type: "cellular", params: {} }, specular: { type: "noise" } });
    expect(materialToJson(read).maps).toMatchObject({ bump: { type: "cellular" }, specular: { type: "noise" }, diffuse: { type: "bricks" } });
    expect(materialFromJson(materialToJson(read))).toEqual(read);
    expect(Object.keys(materialToJson(red))).not.toContain("maps");
    expect(() => materialFromJson({ ...stored, maps: { diffuse: { type: "bricks", params: { rows: 0 } } } })).toThrow(/rows/);
    expect(() => materialFromJson({ ...stored, maps: [] })).toThrow(/malformed maps/);
  });

  it("change one channel's map at a time, and list each picture once", () => {
    const checker = newMap("checker");
    const worn = withMap(red, "diffuse", checker);
    expect([worn.maps, withMap(worn, "diffuse", checker) === worn, "maps" in withMap(worn, "diffuse", undefined)]).toEqual([{ diffuse: checker }, true, false]);
    expect(withMapParam(worn, "diffuse", "u_tile", 2).maps?.diffuse?.params.u_tile).toBe(2);
    expect(withMapParam(worn, "bump", "u_tile", 2)).toBe(worn);
    const image = { name: "a.png", mediaType: "image/png" as const, sha256: "cd".repeat(32), bytes: new Uint8Array([1]) };
    const bitmap = { ...newMap("bitmap"), image };
    const pictured = withMap(withMap(red, "diffuse", bitmap), "bump", bitmap);
    expect(libraryImages([pictured, { ...pictured, id: "mat2" }, withMap(red, "diffuse", { ...bitmap, image: { ...image, bytes: undefined } })])).toEqual([image]);
  });
});

describe("the environment's sky", () => {
  it("is saved with the environment and can be taken away again", () => {
    const sky = { zenith: 0x112233, horizon: 0x445566, ground: 0x778899, light: 50 };
    const scene = setEnvironment(newScene(), { background: 0, ambient: 0, sky });
    const json = sceneToJson(scene);
    expect(json.environment).toEqual({ background: "#000000", ambient: "#000000", sky: { zenith: "#112233", horizon: "#445566", ground: "#778899", light: 50 } });
    expect(sceneFromJson(json).environment).toEqual(scene.environment);
    expect(setEnvironment(scene, { background: 0, ambient: 0, sky: { ...sky } })).toBe(scene);
    const cleared = setEnvironment(scene, { background: 0, ambient: 0 });
    expect(["sky" in cleared.environment, sameEnvironment(cleared.environment, DEFAULT_ENVIRONMENT)]).toEqual([false, true]);
    expect(sceneFromJson({ ...json, environment: { sky: {} } }).environment.sky).toEqual(DEFAULT_SKY);
    expect(() => sceneFromJson({ ...json, environment: { sky: { zenith: "blue" } } })).toThrow(/sky's zenith colour/);
  });
});

describe("render settings and fog in scene files", () => {
  it("read and write every render setting, an unset occlusion radius staying automatic", () => {
    const { extra: _, ...defaults } = DEFAULT_RENDER;
    const settings = {
      ...defaults, transparent: true, toneMapping: "agx" as const, exposure: -1.5, physicalCamera: true, ev: 13.5, occlusion: false, occlusionStrength: 60, shadowQuality: 2,
      renderer: "path_tracer" as const, samples: 1024, timeLimit: 90.5, bounces: 12,
    };
    const scene = setRenderSettings(newScene(), { ...settings, occlusionRadius: 12 });
    const json = sceneToJson(scene);
    expect(json.render).toEqual({
      width: 640, height: 480, shadows: true, antialias: true, transparent: true, tone_mapping: "agx", exposure: -1.5, physical_camera: true, ev: 13.5,
      ambient_occlusion: false, ao_radius: 12, ao_strength: 60, shadow_quality: 2,
      renderer: "path_tracer", samples: 1024, time_limit: 90.5, bounces: 12, noise_threshold: 0.02, glare: 0, denoise: true, depth_of_field: false, f_stop: 2.8, time_output: "single",
      range_start: 0, range_end: 100, every_nth: 1,
    });
    expect(sceneFromJson(json).render).toEqual(scene.render);
    expect("occlusionRadius" in setRenderSettings(scene, settings).render).toBe(false);
    expect(setRenderSettings(scene, { ...settings, occlusionRadius: 12 })).toBe(scene);
    const base = sceneToJson(newScene());
    expect(() => sceneFromJson({ ...base, render: { tone_mapping: "hdr10" } })).toThrow(/tone mapping/);
    expect(() => sceneFromJson({ ...base, render: { exposure: 11 } })).toThrow(/exposure must be from -10 to 10/);
    expect(() => sceneFromJson({ ...base, render: { ev: 30 } })).toThrow(/EV must be from -6 to 24/);
    expect(() => sceneFromJson({ ...base, render: { ao_radius: 0 } })).toThrow(/occlusion radius/);
    expect(() => sceneFromJson({ ...base, render: { shadow_quality: 3 } })).toThrow(/shadow quality must be one of 0.5, 1, 2, 4/);
    expect(sceneFromJson(base).render).toMatchObject({ renderer: "scanline", samples: 1024, noiseThreshold: 0.02, glare: 0, timeLimit: 0, bounces: 8, denoise: true, depthOfField: false, fStop: 2.8 });
    expect(() => sceneFromJson({ ...base, render: { f_stop: 0.1 } })).toThrow(/f-stop must be from 0.5 to 64/);
    expect(() => sceneFromJson({ ...base, render: { denoise: "yes" } })).toThrow(/denoise must be true or false/);
    expect(() => sceneFromJson({ ...base, render: { renderer: "radiosity" } })).toThrow(/renderer is not one/);
    expect(() => sceneFromJson({ ...base, render: { samples: 0.5 } })).toThrow(/samples must be a whole number from 1 to 65536/);
    expect(() => sceneFromJson({ ...base, render: { bounces: 33 } })).toThrow(/bounces must be a whole number from 1 to 32/);
    expect(() => sceneFromJson({ ...base, render: { time_limit: -1 } })).toThrow(/time limit/);
  });

  it("keep fog with the environment, and refuse fog that ends before it starts", () => {
    const fog = { type: "exponential" as const, color: 0x445566, near: 5, far: 250 };
    const scene = setEnvironment(newScene(), { background: 0, ambient: 0, fog });
    const json = sceneToJson(scene);
    expect(json.environment).toEqual({ background: "#000000", ambient: "#000000", fog: { type: "exponential", color: "#445566", near: 5, far: 250 } });
    expect(sceneFromJson(json).environment).toEqual(scene.environment);
    expect("fog" in setEnvironment(scene, { background: 0, ambient: 0 }).environment).toBe(false);
    expect(() => sceneFromJson({ ...json, environment: { fog: { near: 300, far: 200 } } })).toThrow(/farther away than it starts/);
    expect(() => sceneFromJson({ ...json, environment: { fog: { type: "volumetric" } } })).toThrow(/fog's type/);
  });
});

describe("spot lights", () => {
  it("keep the hotspot inside the falloff, moving whichever angle was not set", () => {
    const spot = nodeFromJson({ id: "n1", kind: "spot_light", name: "FSpot001" });
    const scene: Scene = { ...newScene(), nodes: [spot] };
    const params = (next: Scene) => (next.nodes[0] as LightNode).params;
    expect(params(setParam(scene, "n1", "hotspot", 60))).toMatchObject({ hotspot: 60, falloff: 60.5 });
    expect(params(setParam(scene, "n1", "falloff", 30))).toMatchObject({ hotspot: 29.5, falloff: 30 });
    expect(params(setParam(scene, "n1", "hotspot", 20))).toMatchObject({ hotspot: 20, falloff: 45 });
    expect(keepSpotCone({ hotspot: 179, falloff: 10 }, "hotspot")).toEqual({ hotspot: 179, falloff: 179.5 });
  });
});
