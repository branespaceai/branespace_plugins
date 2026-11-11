// @vitest-environment node
/** HDRIs from files: pictures this release cannot read, pictures larger than renders keep, and suns smaller than a table's cell. */
import { DataUtils, type CubeTexture, type DataTexture } from "three";
import { describe, expect, it } from "vitest";
import { setEnvironment } from "../../src/document/edits";
import { newScene, type Scene } from "../../src/document/scene";
import { sha256 } from "../../src/files/scene/payload";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";
import { ComputeClient } from "../../src/platform/compute/client";
import { environmentPicture, SceneLights } from "../../src/render/lighting";
import { buildRenderScene } from "../../src/render/renderScene";
import { pictureTables } from "../../src/textures/environment";
import { decodeHdr, hdrUnreadable, type HdrImage } from "../../src/textures/hdr";
import { hexDigest } from "../../src/textures/images";

/** An .hdr picture of one even colour, its rows run-length encoded. */
function evenHdr(width: number, height: number): Uint8Array {
  const out = [...new TextEncoder().encode(`#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y ${height} +X ${width}\n`)];
  for (let y = 0; y < height; y += 1) {
    out.push(2, 2, width >> 8, width & 255);
    for (let channel = 0; channel < 4; channel += 1) for (let x = 0; x < width; x += 127) out.push(128 + Math.min(127, width - x), 128);
  }
  return new Uint8Array(out);
}
const image = async (name: string, bytes: Uint8Array): Promise<HdrImage> => ({ name, sha256: hexDigest(await sha256(bytes)), bytes });
const lit = (hdri: HdrImage): Scene => setEnvironment(newScene(), { background: 0, ambient: 0, hdri: { image: hdri, rotation: 0, strength: 1 } });
const frame = { right: [1, 0, 0] as [number, number, number], up: [0, 0, 1] as [number, number, number], forward: [0, 1, 0] as [number, number, number] };

describe("a scene whose HDRI is no picture this release reads", () => {
  it("opens, and shows and renders as though it had no picture, saying it cannot be read", async () => {
    // The first bytes of an OpenEXR picture, as a later release that reads them could keep in the HDRI's chunk.
    const exr = new Uint8Array([0x76, 0x2f, 0x31, 0x01, 2, 0, 0, 0, ...new TextEncoder().encode("channels\0chlist\0")]);
    const compute = new ComputeClient();
    const opened = (await decodeSceneFile(await encodeSceneFile(lit(await image("sky.exr", exr)), [], compute), compute)).scene;
    expect(environmentPicture(opened)).toBeUndefined();
    expect(() => new SceneLights().sync(opened)).not.toThrow();
    expect(() => buildRenderScene(opened, { shadows: false, frame }).dispose()).not.toThrow();
    expect(hdrUnreadable(opened.environment.hdri!.image)).toBe(true);
    expect(hdrUnreadable(await image("even.hdr", evenHdr(64, 32)))).toBe(false);
  });
});

describe("a large HDRI", () => {
  it("decodes to at most 2048 by 1024 pixels however tall its file says it is, and is refused beyond 8192 by 8192", () => {
    const tall = decodeHdr(evenHdr(2048, 4100));
    expect([tall.width, tall.height]).toEqual([409, 820]);
    expect(() => decodeHdr(new TextEncoder().encode("#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 8192 +X 8193\n")))
      .toThrow("The .hdr picture has more pixels than this release reads (8192 by 8192).");
  });

  it("makes cube faces a whole number of texels a side, every texel holding the picture", async () => {
    // 2500 by 1250 decodes at 1250 by 625, a quarter of which across is 312.5.
    const built = buildRenderScene(lit(await image("even.hdr", evenHdr(2500, 1250))), { shadows: false, frame });
    const face = ((built.scene.environment as CubeTexture).images as DataTexture[])[0]!;
    const size = face.image.width, data = face.image.data as Uint16Array;
    let held = 0;
    for (let texel = 0; texel < size * size; texel += 1) if (data[texel * 4 + 3] === DataUtils.toHalfFloat(1)) held += 1;
    built.dispose();
    expect(Number.isInteger(size)).toBe(true);
    expect(held).toBe(size * size);
  });
});

describe("the Path Tracer's tables for choosing an HDRI's bright ways", () => {
  it("weigh each cell by all the pixels it covers, so that a sun a few pixels across is found", () => {
    // An even sky of 2048 by 1024 with a sun 3 pixels across, in cell (128, 32) of the 256 by 128 grid but not under
    // its middle; weighed by solid angle the sun is about a third of all the light.
    const width = 2048, height = 1024, data = new Float32Array(width * height * 3).fill(1);
    for (let y = 256; y < 259; y += 1) for (let x = 1024; x < 1027; x += 1) data.fill(1e5, (y * width + x) * 3, (y * width + x) * 3 + 3);
    const tables = pictureTables({ width, height, data });
    const row = 32, at = row * (tables.width + 1) + 128;
    const chance = (tables.rows[row + 1]! - tables.rows[row]!) * (tables.columns[at + 1]! - tables.columns[at]!);
    expect(chance).toBeGreaterThan(0.25);
    expect(chance).toBeLessThan(0.45);
  });
});
