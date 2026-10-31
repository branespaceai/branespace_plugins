// @vitest-environment node
import { Color, MeshPhongMaterial, NoColorSpace, SRGBColorSpace, type DataTexture, type Texture } from "three";
import { describe, expect, it } from "vitest";
import { MATERIAL_PARAMS, physical, type Material } from "../../src/document/materials";
import { defaults } from "../../src/geometry/objects/params";
import { keptShare, SCATTER_SIZE, scatterTable } from "../../src/render/energy";
import { surfaceFor } from "../../src/render/renderScene";
import { SURFACE_FLAGS, SURFACE_TEXELS, surfaceValues } from "../../src/render/traceScene";
import { MapTextures } from "../../src/textures/cache";
import { mapFromJson, newMap, type MapSlot, type MapType, type MaterialMap } from "../../src/textures/maps";
import { levelOf } from "../../src/textures/procedural";
import { phongLook } from "../../src/viewports/objects";

const map = (type: MapType, params: Record<string, unknown> = {}): MaterialMap => ({ ...newMap(type), params: { ...newMap(type).params, ...params } as MaterialMap["params"] });
const material = (maps: Partial<Record<MapSlot, MaterialMap>>, params: Record<string, unknown> = {}): Material =>
  ({ id: "mat1", name: "M", params: { ...defaults(MATERIAL_PARAMS), ...params } as Material["params"], maps, extraParams: {}, extra: {} });
const checker = map("checker", { color1: "#000000", color2: "#ffffff" });
/** The first channel of a baked texture's pixel `x` along its first row: the checker's black there at 0, its white at 4. */
const pixel = (texture: Texture | undefined, x: number) => Array.from(((texture as DataTexture).image.data as Uint8Array).subarray(x * 4, x * 4 + 3));
const near = (a: readonly number[], b: readonly number[]) => a.forEach((value, index) => expect(Math.abs(value - b[index]!)).toBeLessThanOrEqual(1));

describe("map channels", () => {
  it("read levels as data: Glossiness as roughness, Metalness and Opacity as they are, blended with the material's value below full amount", () => {
    const textures = new MapTextures({ size: 8 });
    const gloss = textures.channel(material({ glossiness: checker }), "glossiness");
    // White is glossy, so its roughness is the least there is; black is fully rough.
    expect([gloss?.colorSpace, pixel(gloss, 0), pixel(gloss, 4)]).toEqual([NoColorSpace, [255, 255, 255], [8, 8, 8]]);
    near(pixel(textures.channel(material({ glossiness: checker }, { glossiness: 70, glossiness_amount: 50 }), "glossiness"), 0), [166, 166, 166]);
    near(pixel(textures.channel(material({ metalness: checker }, { metalness: 30, metalness_amount: 50 }), "metalness"), 4), [166, 166, 166]);
    // An Opacity map below full amount blends over opaque, so less of it falls under half and is cut away.
    near(pixel(textures.channel(material({ opacity: checker }, { opacity_amount: 60 }), "opacity"), 0), [102, 102, 102]);
    // At full amount the material's own value plays no part, so changing it bakes nothing new.
    const full = material({ glossiness: checker });
    expect(textures.key({ ...full, params: { ...full.params, glossiness: 10 } }, "glossiness")).toBe(textures.key(full, "glossiness"));
    textures.dispose();
  });

  it("give Self-Illumination its colour over the diffuse colour's glow below full amount, and keep a Normal map's values as they are", () => {
    const textures = new MapTextures({ size: 8 });
    const glow = textures.channel(material({ self_illumination: checker }, { diffuse: "#ff0000", self_illumination: 40, self_illumination_amount: 50 }), "self_illumination");
    expect(glow?.colorSpace).toBe(SRGBColorSpace);
    near(pixel(glow, 0), [51, 0, 0]);
    const normal = textures.channel(material({ normal: map("checker", { color1: "#8080ff", color2: "#8080ff" }) }), "normal");
    expect([normal?.colorSpace, pixel(normal, 0)]).toEqual([NoColorSpace, [128, 128, 255]]);
    textures.dispose();
  });

  it("read a bitmap's levels from the channel its Mono Channel names, inverted if it says so", () => {
    expect([levelOf(10, 200, 30, 255, {}), levelOf(10, 200, 30, 255, { mono: "green" }), levelOf(10, 200, 30, 255, { mono: "green", invert: true })].map(Math.round))
      .toEqual([147, 200, 55]);
    // A glTF metallic-roughness picture: roughness in green, so Glossiness reads it inverted and turns it back into roughness.
    expect(Math.round(levelOf(0, 64, 255, 255, { mono: "green", invert: true, rough: true }))).toBe(64);
    expect(levelOf(0, 0, 0, 0, { mono: "alpha" })).toBe(0);
    const read = mapFromJson({ type: "bitmap", params: { mono: "blue", invert: true } }, "The map");
    expect([read.params.mono, read.params.invert]).toEqual(["blue", true]);
    expect(() => mapFromJson({ type: "bitmap", params: { mono: "purple" } }, "The map")).toThrow();
  });
});

describe("physical surfaces", () => {
  const everything = material({
    diffuse: checker, glossiness: map("noise"), metalness: checker, self_illumination: map("gradient"), opacity: checker, bump: map("noise"), normal: map("checker"),
  }, { opacity: 80, normal_amount: 50, normal_flip_green: true, coat: 100, coat_glossiness: 80, sheen: 50, sheen_color: "#ff8000", sheen_glossiness: 30, refraction: 100, absorption_color: "#808080", absorption_depth: 10 });

  it("wear every channel in the scanline renderer, with a coat, sheen and absorption", () => {
    const textures = new MapTextures({ size: 8 });
    const surface = surfaceFor(everything, 0, { textures, thickness: 2 });
    expect([surface.roughness, surface.roughnessMap, surface.metalness, surface.metalnessMap === textures.channel(everything, "metalness")]).toEqual([1, textures.channel(everything, "glossiness"), 1, true]);
    expect([surface.emissive.getHex(), surface.emissiveMap === textures.channel(everything, "self_illumination")]).toEqual([0xffffff, true]);
    // The Opacity map cuts below half whatever the Opacity, which blends what is left; its shadows are cut the same way.
    expect([surface.alphaMap !== null, surface.alphaTest, surface.opacity, surface.transparent]).toEqual([true, 0.4, 0.8, true]);
    expect([surface.normalMap !== null, surface.normalScale.toArray(), surface.bumpMap !== null]).toEqual([true, [0.5, -0.5], true]);
    expect([surface.clearcoat, surface.clearcoatRoughness, surface.sheen, surface.sheenColor.getHex(), surface.sheenRoughness])
      .toEqual([1, expect.closeTo(0.2, 6), 0.5, 0xff8000, expect.closeTo(0.7, 6)]);
    expect([surface.attenuationColor.getHex(), surface.attenuationDistance]).toEqual([0x808080, 10]);
    // No refraction, no absorption; a thin pane absorbs nothing either, as nothing measures its way through.
    expect(surfaceFor(material({}, { absorption_depth: 10 }), 0).attenuationDistance).toBe(Infinity);
    textures.dispose();
  });

  it("show colour, glow, cut-outs, bumps and normals in the viewports, leaving Glossiness and Metalness to renders", () => {
    const textures = new MapTextures({ size: 8 });
    const look = new MeshPhongMaterial();
    phongLook(everything, look, textures);
    expect([look.map !== null, look.emissiveMap === textures.channel(everything, "self_illumination"), look.emissive.getHex()]).toEqual([true, true, 0xffffff]);
    expect([look.alphaMap !== null, look.alphaTest, look.normalMap !== null, look.normalScale.toArray()]).toEqual([true, expect.closeTo(0.1, 6), true, [0.5, -0.5]]);
    phongLook(material({}), look, textures);
    expect([look.alphaMap, look.alphaTest, look.normalMap, look.emissiveMap]).toEqual([null, 0, null, null]);
    textures.dispose();
  });

  it("carry every map, the coat, the sheen and the absorption into the Path Tracer's record", () => {
    const textures = new MapTextures({ size: 8 });
    const layers: Texture[] = [];
    const values = surfaceValues(surfaceFor(everything, 0, { textures, thickness: 2 }), (texture) => (texture ? (layers.includes(texture) ? layers.indexOf(texture) : layers.push(texture) - 1) : -1));
    const texel = (index: number) => values.slice(index * 4, index * 4 + 4).map((value) => Math.round(value * 1000) / 1000);
    expect(values.length).toBe(SURFACE_TEXELS * 4);
    expect(texel(4)).toEqual([1, 0.2, 0.7, SURFACE_FLAGS.maps | SURFACE_FLAGS.layers | SURFACE_FLAGS.flipGreen]);
    // Sheen in its colour (linear) at its weight; absorption so that light falls to the colour after its distance.
    const orange = new Color(0xff8000);
    expect([texel(5).slice(0, 3), texel(6).slice(0, 3)]).toEqual([[0.5, Math.round(orange.g * 500) / 1000, 0], new Array(3).fill(Math.round((-Math.log(new Color(0x808080).r) / 10) * 1000) / 1000)]);
    // Diffuse Color, Bump, roughness, metalness, Normal, glow and Opacity, each a layer with its tiling; equal levels
    // share one, as the Metalness and Opacity checkers do.
    expect([7, 8, 9, 10, 11, 12, 13].map((index) => texel(index)[0])).toEqual([0, 1, 2, 3, 4, 5, 3]);
    expect([texel(7).slice(1, 3), texel(11)[3]]).toEqual([[4, 4], 0.5]);
    // Nothing to read beyond the basics where a surface has none of it.
    expect(surfaceValues(surfaceFor(material({}), 0))[19]).toBe(0);
    textures.dispose();
  });
});

describe("rough reflection's lost light", () => {
  it("is tabulated from the shader's own facets: none lost when smooth, 1 - ln 2 kept head on when fully rough", () => {
    expect(keptShare(1, 0)).toBeCloseTo(1, 4);
    expect(keptShare(1, 1)).toBeCloseTo(1 - Math.LN2, 2);
    const head = [0, 0.25, 0.5, 0.75, 1].map((roughness) => keptShare(1, roughness));
    expect(head.every((value, index) => index === 0 || value < head[index - 1]!)).toBe(true);
    const table = scatterTable();
    expect([table.length, table[SCATTER_SIZE * SCATTER_SIZE - 1]]).toEqual([SCATTER_SIZE * SCATTER_SIZE, expect.closeTo(keptShare(1, 1), 6)]);
    // A white metal keeps all its light once the rest is given back, as Turquin's factor does.
    const kept = keptShare(0.5, 0.75);
    expect(kept * (1 + (1 / kept - 1))).toBeCloseTo(1, 6);
    expect(physical(material({}).params).coat).toBe(0);
  });
});
