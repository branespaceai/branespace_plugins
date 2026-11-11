// @vitest-environment node
import { Color, CubeTexture, DirectionalLight, Fog, MixOperation, PointLight, Sphere, SpotLight, SRGBColorSpace, Vector3, type FogExp2, type Group, type Mesh, type MeshPhongMaterial } from "three";
import { describe, expect, it } from "vitest";
import { assignMaterial, setEnvironment, updateMaterial } from "../../src/document/edits";
import { MATERIAL_PARAMS, withMap, type Material } from "../../src/document/materials";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DEFAULT_SKY, newScene, type Scene } from "../../src/document/scene";
import { defaults } from "../../src/geometry/objects/params";
import { occlusionRadius, supersampling } from "../../src/render/render";
import { buildRenderScene, surfaceFor } from "../../src/render/renderScene";
import { skyCube } from "../../src/textures/environment";
import { newMap, type MapSlot, type MaterialMap } from "../../src/textures/maps";
import { BUMP_SCALE, SceneObjects } from "../../src/viewports/objects";
import { cameraFrame, homeView } from "../../src/viewports/views";

const material = (params: Record<string, unknown> = {}, maps?: Partial<Record<MapSlot, MaterialMap>>): Material =>
  ({ id: "mat1", name: "M", params: { ...defaults(MATERIAL_PARAMS), ...params } as Material["params"], ...(maps ? { maps } : {}), extraParams: {}, extra: {} });
const box = (id: string) => nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70" });
const shaded = (objects: SceneObjects, index = 0) => ((objects.root.children[index] as Group).children[0] as Mesh<never, MeshPhongMaterial[]>).material[0]!;

describe("materials in viewports", () => {
  it("show maps, bumps and reflections of a studio gradient or the sky, and let refraction show through", () => {
    const objects = new SceneObjects();
    const mapped = material({ diffuse: "#ff0000", reflection: 40, refraction: 100, bump_amount: 50 }, { diffuse: newMap("checker"), bump: newMap("noise") });
    let scene: Scene = assignMaterial({ ...newScene(), nodes: [box("n1"), box("n2")] }, ["n1", "n2"], mapped);
    objects.sync(scene, []);
    const look = shaded(objects);
    // The map holds the colour, and both boxes show the one texture.
    expect([look.color.getHexString(), look.map, look.map === shaded(objects, 1).map]).toEqual(["ffffff", expect.anything(), true]);
    expect([look.bumpMap !== null, look.bumpScale]).toEqual([true, 0.5 * BUMP_SCALE]);
    expect([look.envMap instanceof CubeTexture, look.reflectivity, look.combine]).toEqual([true, 0.4, MixOperation]);
    expect(look.opacity).toBeCloseTo(0.25, 6);
    const studio = look.envMap;
    scene = setEnvironment(scene, { background: 0, ambient: 0, sky: DEFAULT_SKY });
    expect(objects.sync(scene, [])).toBe(true);
    expect(shaded(objects).envMap).not.toBe(studio);
    scene = updateMaterial(scene, "mat1", (item) => withMap(withMap(item, "diffuse", undefined), "bump", undefined));
    objects.sync(scene, []);
    expect([shaded(objects).map, shaded(objects).bumpMap, shaded(objects).color.getHexString()]).toEqual([null, null, "ff0000"]);
    objects.dispose();
  });
});

describe("materials in renders", () => {
  const environment = skyCube(DEFAULT_SKY, 16);

  it("turn Reflection into a mirror and Refraction into clear glass, leaving plain materials as they were", () => {
    const plain = surfaceFor(material(), 0, { environment });
    expect([plain.specularIntensity, plain.specularColor.r, plain.envMap, plain.transmission]).toEqual([0.3, expect.closeTo(1, 6), null, 0]);
    const mirror = surfaceFor(material({ reflection: 100, diffuse: "#ff0000" }), 0, { environment });
    expect([mirror.specularIntensity, mirror.specularColor.r * 0.04, mirror.color.getHex(), mirror.envMap]).toEqual([1, expect.closeTo(1, 6), 0, environment]);
    const glass = surfaceFor(material({ refraction: 100, ior: 1.8 }), 0, { environment, thickness: 5 });
    expect([glass.transmission, glass.ior, glass.thickness, glass.color.getHexString(), glass.envMap]).toEqual([1, 1.8, 5, "ffffff", environment]);
    // Red glass stays red; metals keep their colour under Reflection.
    expect(surfaceFor(material({ refraction: 100, diffuse: "#800000" }), 0).color.getHexString()).toBe("ff0000");
    expect(surfaceFor(material({ metalness: 100, reflection: 50, diffuse: "#ffcc00" }), 0).color.getHexString()).toBe("ffcc00");
  });

  it("show the sky behind the objects, as one colour in orthographic views, and list the reflective objects", () => {
    let scene: Scene = assignMaterial({ ...newScene(), nodes: [box("n1"), box("n2")] }, ["n1"], material({ reflection: 50 }));
    scene = setEnvironment(scene, { background: 0x102030, ambient: 0, sky: DEFAULT_SKY });
    const perspective = buildRenderScene(scene, { shadows: false, frame: cameraFrame(homeView("perspective", scene.grid)) });
    expect([perspective.scene.background instanceof CubeTexture, perspective.reflective.length]).toEqual([true, 1]);
    const top = buildRenderScene(scene, { shadows: false, frame: cameraFrame(homeView("top", scene.grid)), orthographic: true });
    expect((top.scene.background as Color).getHex(SRGBColorSpace)).toBe(DEFAULT_SKY.ground);
    const colour = buildRenderScene(setEnvironment(scene, { background: 0x102030, ambient: 0 }), { shadows: false, frame: cameraFrame(homeView("top", scene.grid)), orthographic: true });
    expect((colour.scene.background as Color).getHex(SRGBColorSpace)).toBe(0x102030);
    for (const built of [perspective, top, colour]) built.dispose();
  });
});

describe("the world of a render", () => {
  const perspective = (scene: Scene) => cameraFrame(homeView("perspective", scene.grid));
  const misty = (scene: Scene): Scene => setEnvironment(scene, { background: 0x102030, ambient: 0, sky: DEFAULT_SKY, fog: { type: "linear", color: 0x808080, near: 10, far: 100 } });

  it("lights with the sky in place of the default lights, shows fog only from a viewpoint, and leaves the background out when asked", () => {
    const scene = misty({ ...newScene(), nodes: [box("n1")] });
    const seen = buildRenderScene(scene, { shadows: false, frame: perspective(scene) });
    expect([seen.scene.environment instanceof CubeTexture, seen.scene.environmentIntensity, seen.scene.fog instanceof Fog]).toEqual([true, 1, true]);
    expect((seen.scene.background as Color).getHex(SRGBColorSpace)).toBe(0x808080);
    expect(seen.scene.children.some((child) => child instanceof DirectionalLight)).toBe(false);
    const top = buildRenderScene(scene, { shadows: false, frame: cameraFrame(homeView("top", scene.grid)), orthographic: true, transparent: true });
    expect([top.scene.fog, top.scene.background, (top.behind as Color).getHex(SRGBColorSpace)]).toEqual([null, null, DEFAULT_SKY.ground]);
    const thick = buildRenderScene(setEnvironment(scene, { ...scene.environment, fog: { type: "exponential", color: 0, near: 0, far: 50 } }), { shadows: false, frame: perspective(scene) });
    expect((thick.scene.fog as FogExp2).density).toBeCloseTo(0.04, 9);
    for (const built of [seen, top, thick]) built.dispose();
  });

  it("gives each shadow its light's map size, within what the renderer holds, and its Sample Range", () => {
    const sun = nodeFromJson({ id: "l1", kind: "directional_light", name: "FDirect001", params: { shadows: true, shadow_map_size: 4096, sample_range: 7 } });
    const scene: Scene = { ...newScene(), nodes: [box("n1"), sun] };
    const built = buildRenderScene(scene, { shadows: true, frame: perspective(scene), maxShadowSize: 2048 });
    const light = built.scene.children.find((child) => child instanceof DirectionalLight) as DirectionalLight;
    expect([light.castShadow, light.shadow.mapSize.x, light.shadow.radius]).toEqual([true, 2048, 7]);
    built.dispose();
  });

  it("keeps an object beside a spot or omni light in its shadow map, whose near plane lies across where the map looks", () => {
    const ball = (id: string, radius: number, position: [number, number, number]) => nodeFromJson({ id, kind: "sphere", name: `Sphere ${id}`, color: "#1a9a70", params: { radius }, transform: { position } });
    // A small ball beside the light, some 72 degrees from straight down, shadows a large one further on.
    const balls = [ball("n1", 4, [34.5, -34.5, 48.3]), ball("n2", 18, [-32.1, 32.1, 17.7])];
    const at = { position: [60, -60, 60] };
    const spot = nodeFromJson({ id: "l1", kind: "spot_light", name: "FSpot001", params: { shadows: true, hotspot: 148, falloff: 150 }, transform: at });
    const omni = nodeFromJson({ id: "l1", kind: "omni_light", name: "Omni001", params: { shadows: true }, transform: at });
    // The small ball begins 7.7 below the spot light, and 21.5 out along the cube faces that see it from the omni light.
    for (const [light, nearest] of [[spot, 7.7], [omni, 21.5]] as const) {
      const scene: Scene = { ...newScene(), nodes: [...balls, light] };
      const built = buildRenderScene(scene, { shadows: true, frame: perspective(scene) });
      const shining = built.scene.children.find((child) => child instanceof SpotLight || child instanceof PointLight) as SpotLight | PointLight;
      expect([shining.castShadow, shining.shadow.camera.near < nearest]).toEqual([true, true]);
      built.dispose();
    }
  });

  it("supersamples as much as fits, and works an occlusion radius out from the size of what renders", () => {
    expect([supersampling(640, 480, 16384), supersampling(1280, 720, 16384), supersampling(1920, 1080, 16384), supersampling(4096, 4096, 16384), supersampling(640, 480, 2000)])
      .toEqual([4, 3, 2, 1, 3]);
    const built = { bounds: new Sphere(new Vector3(), 50) };
    expect([occlusionRadius({}, built), occlusionRadius({ occlusionRadius: 3 }, built)]).toEqual([4, 3]);
  });
});
