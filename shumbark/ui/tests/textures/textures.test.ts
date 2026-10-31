// @vitest-environment node
import { NoColorSpace, SRGBColorSpace, type DataTexture } from "three";
import { describe, expect, it, vi } from "vitest";
import { MATERIAL_PARAMS, type Material } from "../../src/document/materials";
import { DEFAULT_SKY } from "../../src/document/scene";
import { defaults } from "../../src/geometry/objects/params";
import { MapTextures } from "../../src/textures/cache";
import { colorCube, skyColor, skyCube } from "../../src/textures/environment";
import { imageName, imageType, readImage, ImageError, MAX_IMAGE_BYTES } from "../../src/textures/images";
import { MapError, mapFromJson, mapToJson, newMap, type MapSlot, type MapType, type MaterialMap } from "../../src/textures/maps";
import { bakeMap, patternOf, periodicNoise } from "../../src/textures/procedural";

const map = (type: MapType, params: Record<string, unknown> = {}): MaterialMap => ({ ...newMap(type), params: { ...newMap(type).params, ...params } as MaterialMap["params"] });
const material = (maps: Partial<Record<MapSlot, MaterialMap>>, params: Record<string, unknown> = {}): Material =>
  ({ id: "mat1", name: "M", params: { ...defaults(MATERIAL_PARAMS), ...params } as Material["params"], maps, extraParams: {}, extra: {} });
const near = (a: readonly number[], b: readonly number[], tolerance: number) => a.forEach((value, index) => expect(Math.abs(value - b[index]!)).toBeLessThan(tolerance));
const PNG = Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0, 0, 13, 0x49, 0x48, 0x44, 0x52]);
const DIGEST = "ab".repeat(32);

describe("procedural maps", () => {
  it("bake the same pixels every time, with the seed alone changing the noise", () => {
    const noise = map("noise");
    expect(bakeMap(noise, { size: 16 })).toEqual(bakeMap(noise, { size: 16 }));
    expect(bakeMap(map("noise", { seed: 7 }), { size: 16 })).not.toEqual(bakeMap(noise, { size: 16 }));
    expect(periodicNoise(0, 0.3, 5, 2)).toBe(periodicNoise(1, 0.3, 5, 2));
  });

  it("meet their neighbouring tiles without a seam where the pattern runs on", () => {
    for (const type of ["noise", "marble", "wood"] as const) {
      const pattern = patternOf(map(type));
      for (const v of [0.1, 0.37, 0.62, 0.9]) {
        near(pattern(1 - 1e-9, v), pattern(0, v), 0.5);
        near(pattern(v, 1 - 1e-9), pattern(v, 0), 0.5);
      }
    }
  });

  it("lay out checks, bricks and gradients as the classic maps do", () => {
    const checker = patternOf(map("checker", { color1: "#000000", color2: "#ffffff" }));
    expect([checker(0.25, 0.25), checker(0.75, 0.25), checker(0.75, 0.75)]).toEqual([[0, 0, 0], [255, 255, 255], [0, 0, 0]]);
    const bricks = patternOf(map("bricks", { brick: "#a00000", mortar: "#ffffff", variation: 0 }));
    // The first row starts with a joint; the middle of a brick is brick-coloured.
    expect([bricks(0.6, 0.001), bricks(0.6, 0.06)]).toEqual([[255, 255, 255], [160, 0, 0]]);
    const gradient = patternOf(map("gradient", { color1: "#000000", color2: "#808080", color3: "#ffffff" }));
    expect([gradient(0.5, 0), gradient(0.5, 0.5), gradient(0.5, 1 - 1e-9).map(Math.round)]).toEqual([[0, 0, 0], [128, 128, 128], [255, 255, 255]]);
    expect(patternOf(map("gradient", { shape: "radial", color1: "#000000" }))(0.5, 0.5)).toEqual([0, 0, 0]);
  });

  it("blend a colour map over the diffuse colour by its amount, and give height maps brightness", () => {
    const checker = map("checker", { color1: "#000000", color2: "#ffffff" });
    const covered = bakeMap(checker, { size: 4, over: { color: 0xff0000, amount: 0 } });
    expect(Array.from(covered.subarray(0, 4))).toEqual([255, 0, 0, 255]);
    const half = bakeMap(checker, { size: 4, over: { color: 0xff0000, amount: 0.5 } });
    expect(Array.from(half.subarray(0, 4))).toEqual([128, 0, 0, 255]);
    const height = bakeMap(map("bricks"), { size: 8, levels: {} });
    for (let at = 0; at < height.length; at += 4) expect(new Set([height[at], height[at + 1], height[at + 2]]).size).toBe(1);
  });
});

describe("maps in scene files", () => {
  it("read and write each map, keeping what a newer release adds", () => {
    const stored = { type: "noise", params: { size: 50, octaves: 3 }, output: { invert: true } };
    const read = mapFromJson(stored, "The map");
    expect(read).toMatchObject({ type: "noise", params: { size: 50, kind: "fractal" }, extraParams: { octaves: 3 }, extra: { output: { invert: true } } });
    expect(mapFromJson(mapToJson(read), "The map")).toEqual(read);
    expect(mapToJson(read)).toMatchObject({ output: { invert: true }, params: { octaves: 3, size: 50 } });
  });

  it("give bitmaps the picture the file carries, or keep a missing one by name", () => {
    const bytes = new Uint8Array([1, 2, 3]);
    const stored = { type: "bitmap", params: { u_tile: 2 }, image: { name: "bricks.png", media_type: "image/png", sha256: DIGEST } };
    const carried = mapFromJson(stored, "The map", new Map([[DIGEST, bytes]]));
    expect(carried.image).toEqual({ name: "bricks.png", mediaType: "image/png", sha256: DIGEST, bytes });
    expect(mapToJson(carried)).toEqual({ ...stored, params: { u_tile: 2, v_tile: 1, mono: "intensity", invert: false } });
    expect(mapFromJson(stored, "The map").image).toEqual({ name: "bricks.png", mediaType: "image/png", sha256: DIGEST });
  });

  it("refuse unknown types, misplaced or malformed pictures and parameters out of range", () => {
    const image = { name: "a.png", media_type: "image/png", sha256: DIGEST };
    expect(() => mapFromJson({ type: "cellular" }, "The map")).toThrow(MapError);
    expect(() => mapFromJson({ type: "checker", image }, "The map")).toThrow(/not a bitmap/);
    expect(() => mapFromJson({ type: "bitmap", image: { ...image, sha256: "xyz" } }, "The map")).toThrow(/digest/);
    expect(() => mapFromJson({ type: "bitmap", image: { ...image, media_type: "image/tiff" } }, "The map")).toThrow(/unknown type/);
    expect(() => mapFromJson({ type: "bitmap", image: { ...image, name: "../a.png" } }, "The map")).toThrow(/name/);
    expect(() => mapFromJson({ type: "checker", params: { u_tile: 0 } }, "The map")).toThrow(/u_tile/);
  });
});

describe("pictures", () => {
  it("are told apart by their own bytes", () => {
    const ascii = (text: string) => Array.from(text, (char) => char.charCodeAt(0));
    expect(imageType(PNG)).toBe("image/png");
    expect(imageType(Uint8Array.from([0xff, 0xd8, 0xff, 0xe0]))).toBe("image/jpeg");
    expect(imageType(Uint8Array.from([...ascii("RIFF"), 0, 0, 0, 0, ...ascii("WEBP")]))).toBe("image/webp");
    expect(imageType(Uint8Array.from(ascii("GIF89a")))).toBe("image/gif");
    expect(imageType(Uint8Array.from([...ascii("BM"), ...new Array(30).fill(0)]))).toBe("image/bmp");
    expect(imageType(Uint8Array.from([0, 0, 0, 28, ...ascii("ftypavif")]))).toBe("image/avif");
    expect(imageType(Uint8Array.from(ascii("<svg xmlns")))).toBeUndefined();
    expect(imageName("C:\\pictures/brick\u0007 wall.png")).toBe("brick wall.png");
    expect(imageName("/")).toBe("image");
  });

  it("refuse files that are too large, are not pictures, or cannot be drawn here", async () => {
    const huge = { size: MAX_IMAGE_BYTES + 1, arrayBuffer: () => Promise.reject(new Error("never read")) } as unknown as Blob;
    await expect(readImage("huge.png", huge)).rejects.toThrow(/larger than 128 MiB/);
    await expect(readImage("notes.txt", new Blob(["plain text"]))).rejects.toThrow(/not a PNG, JPEG/);
    // Node has no picture decoder, as a browser without createImageBitmap has none.
    await expect(readImage("a.png", new Blob([PNG]))).rejects.toThrow(ImageError);
  });
});

describe("the sky", () => {
  it("runs from the ground through the horizon to the zenith", () => {
    const rgb = (value: number) => [(value >> 16) & 255, (value >> 8) & 255, value & 255];
    expect(skyColor(DEFAULT_SKY, 1)).toEqual(rgb(DEFAULT_SKY.zenith));
    expect(skyColor(DEFAULT_SKY, 0)).toEqual(rgb(DEFAULT_SKY.horizon));
    expect(skyColor(DEFAULT_SKY, -1)).toEqual(rgb(DEFAULT_SKY.ground));
  });

  it("makes cube textures whose top face is the zenith and bottom face the ground", () => {
    const cube = skyCube(DEFAULT_SKY, 16);
    const middle = (face: number) => Array.from((cube.image[face] as DataTexture).image.data!.subarray((8 * 16 + 8) * 4, (8 * 16 + 8) * 4 + 3));
    near(middle(4), skyColor(DEFAULT_SKY, 1), 12);
    near(middle(5), skyColor(DEFAULT_SKY, -1), 1);
    expect(cube.colorSpace).toBe(SRGBColorSpace);
    const plain = colorCube(0x336699);
    expect(new Set((plain.image as DataTexture[]).map((face) => Array.from(face.image.data!.subarray(0, 3)).join()))).toEqual(new Set(["51,102,153"]));
  });
});

describe("map textures", () => {
  it("share one texture per map and look, tiled as the map says", () => {
    const textures = new MapTextures({ size: 8 });
    const checker = map("checker");
    const a = material({ diffuse: checker, bump: checker });
    const b = { ...material({ diffuse: checker }), id: "mat2" };
    const diffuse = textures.channel(a, "diffuse")!;
    expect(textures.channel(b, "diffuse")).toBe(diffuse);
    expect([diffuse.repeat.x, diffuse.repeat.y, diffuse.colorSpace]).toEqual([4, 4, SRGBColorSpace]);
    const bump = textures.channel(a, "bump")!;
    expect([bump === diffuse, bump.colorSpace]).toEqual([false, NoColorSpace]);
    expect(textures.channel(material({}), "diffuse")).toBeUndefined();
  });

  it("blend over the diffuse colour only below full amount, and let go of what nothing uses", async () => {
    const textures = new MapTextures({ size: 8 });
    const checker = map("checker");
    const full = material({ diffuse: checker });
    expect(textures.key({ ...full, params: { ...full.params, diffuse: "#ff0000" } }, "diffuse")).toBe(textures.key(full, "diffuse"));
    const half = material({ diffuse: checker }, { diffuse_amount: 50 });
    expect(textures.key({ ...half, params: { ...half.params, diffuse: "#ff0000" } }, "diffuse")).not.toBe(textures.key(half, "diffuse"));
    const kept = textures.channel(full, "diffuse")!;
    const dropped = textures.channel(half, "diffuse")!;
    const disposed = vi.spyOn(dropped, "dispose");
    textures.keep(new Set([textures.key(full, "diffuse")!]));
    expect([disposed.mock.calls.length, textures.channel(full, "diffuse")]).toEqual([1, kept]);
    // A bitmap whose picture the file did not carry shows nothing and keeps nothing waiting.
    const missing = material({ diffuse: { ...map("bitmap"), image: { name: "a.png", mediaType: "image/png", sha256: DIGEST } } });
    expect(textures.channel(missing, "diffuse")).toBeUndefined();
    await expect(textures.ready()).resolves.toBeUndefined();
    textures.dispose();
  });
});
