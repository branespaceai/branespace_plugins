// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/compute/client";
import { assignMaterial, cloneNodes, removeMaterial, removeNodes, setEnvironment, setMaterialParam, setParam, setRenderSettings } from "../../src/document/edits";
import { collapseNodes } from "../../src/document/editmesh";
import { keepSpotCone } from "../../src/document/lights";
import { MATERIAL_PARAMS, materialFromJson, nextMaterialId, physical, type Material } from "../../src/document/materials";
import { nodeFromJson, nodeToJson, type GeometryNode, type LightNode } from "../../src/document/nodes";
import { DEFAULT_RENDER, newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { defaults } from "../../src/geometry/objects/params";
import { decodeSceneFile, encodeSceneFile } from "../../src/format/sceneFile";

const box = (id: string, extra: Record<string, unknown> = {}) => nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70", ...extra });
const red: Material = { id: "mat1", name: "Red", params: { ...defaults(MATERIAL_PARAMS), diffuse: "#c83c28" }, extraParams: {}, extra: {} };
const geometryOf = (scene: Scene, id: string) => scene.nodes.find((node) => node.id === id) as GeometryNode;

describe("lights and cameras in scene files", () => {
  it("read and write each kind with defaults, keeping newer fields", () => {
    const spot = nodeFromJson({ id: "n1", kind: "spot_light", name: "FSpot001", params: { multiplier: 2, barn_doors: true }, transform: { position: [0, 0, 100] }, gobo: "x" }) as LightNode;
    expect(spot).toMatchObject({ type: "light", kind: "spot", hidden: false, frozen: false, extraParams: { barn_doors: true }, extra: { gobo: "x" } });
    expect(spot.params).toEqual({ on: true, color: "#ffffff", multiplier: 2, shadows: false, hotspot: 43, falloff: 45 });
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
    scene = setRenderSettings(scene, { width: 320, height: 240, shadows: false, antialias: true });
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
    expect(sceneFromJson({ ...base, nodes: [], render: { height: 720, motion_blur: true } }).render).toEqual({ ...DEFAULT_RENDER, height: 720, extra: { motion_blur: true } });
    expect(() => sceneFromJson({ ...base, nodes: [], materials: [{ id: "mat1", name: "A" }, { id: "mat1", name: "B" }] })).toThrow(/share an id/);
  });
});

describe("materials", () => {
  it("map the classic controls onto physically based values", () => {
    expect(physical(red.params)).toEqual({ color: 0xc83c28, roughness: 0.7, metalness: 0, specularIntensity: 0.3, emissive: 0, opacity: 1 });
    expect(physical({ ...red.params, glossiness: 100, opacity: 25 })).toMatchObject({ roughness: 0.03, opacity: 0.25 });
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
