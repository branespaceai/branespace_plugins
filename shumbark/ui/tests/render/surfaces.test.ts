// @vitest-environment node
import { Color, CubeTexture, MixOperation, SRGBColorSpace, type Group, type Mesh, type MeshPhongMaterial } from "three";
import { describe, expect, it } from "vitest";
import { assignMaterial, setEnvironment, updateMaterial } from "../../src/document/edits";
import { MATERIAL_PARAMS, withMap, type Material } from "../../src/document/materials";
import { nodeFromJson } from "../../src/document/nodes";
import { DEFAULT_SKY, newScene, type Scene } from "../../src/document/scene";
import { defaults } from "../../src/geometry/objects/params";
import { buildRenderScene, surfaceFor } from "../../src/render/renderScene";
import { skyCube } from "../../src/textures/environment";
import { newMap, type MapSlot, type MaterialMap } from "../../src/textures/maps";
import { BUMP_SCALE, SceneObjects } from "../../src/viewports/objects";
import { cameraFrame, homeView } from "../../src/viewports/views";

const material = (params: Record<string, unknown> = {}, maps?: Partial<Record<MapSlot, MaterialMap>>): Material =>
  ({ id: "mat1", name: "M", params: { ...defaults(MATERIAL_PARAMS), ...params } as Material["params"], ...(maps ? { maps } : {}), extraParams: {}, extra: {} });
const box = (id: string) => nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70" });
const shaded = (objects: SceneObjects, index = 0) => ((objects.root.children[index] as Group).children[0] as Mesh<never, MeshPhongMaterial>).material;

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
