// @vitest-environment node
import { DataUtils, type DataTexture } from "three";
import { describe, expect, it } from "vitest";
import { setEnvironment } from "../../src/document/edits";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";
import { ComputeClient } from "../../src/platform/compute/client";
import { environmentPicture } from "../../src/render/lighting";
import { pictureAt, pictureCube, pictureScale, pictureTables } from "../../src/textures/environment";
import { decodeHdr, hdrPicture, type HdrImage } from "../../src/textures/hdr";
import { hexDigest } from "../../src/textures/images";
import { sha256 } from "../../src/files/scene/payload";

/** A pixel as an .hdr file stores it: a shared exponent and three 8-bit mantissas. */
function rgbe(r: number, g: number, b: number): number[] {
  const most = Math.max(r, g, b);
  if (most < 1e-32) return [0, 0, 0, 0];
  const exponent = Math.floor(Math.log2(most)) + 1, scale = 256 / 2 ** exponent;
  return [Math.floor(r * scale), Math.floor(g * scale), Math.floor(b * scale), exponent + 128];
}

/** A small .hdr file: each row flat, or run-length encoded channel by channel (a run where a channel stays the same, bytes as they are elsewhere). */
function hdrFile(width: number, height: number, pixel: (x: number, y: number) => [number, number, number], runs: boolean, order = "-Y"): Uint8Array {
  const out = [...new TextEncoder().encode(`#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n${order} ${height} +X ${width}\n`)];
  for (let y = 0; y < height; y += 1) {
    const row = Array.from({ length: width }, (_, x) => rgbe(...pixel(x, y)));
    if (!runs) { out.push(...row.flat()); continue; }
    out.push(2, 2, width >> 8, width & 255);
    for (let channel = 0; channel < 4; channel += 1) {
      const values = row.map((value) => value[channel]!);
      if (values.every((value) => value === values[0]) && width <= 127) out.push(128 + width, values[0]!);
      else for (let at = 0; at < width; at += 128) out.push(Math.min(128, width - at), ...values.slice(at, at + 128));
    }
  }
  return new Uint8Array(out);
}

/** A sky that is dim blue above, brown below, with a red mark on the +X horizon and a bright sun up towards +Y. */
const sky = (x: number, y: number, width: number, height: number): [number, number, number] => {
  const phi = ((x + 0.5) / width - 0.5) * 2 * Math.PI, theta = ((y + 0.5) / height) * Math.PI;
  if (Math.abs(phi) < 0.2 && Math.abs(theta - Math.PI / 2) < 0.2) return [50, 1, 1];
  if (Math.abs(phi - Math.PI / 2) < 0.1 && Math.abs(theta - Math.PI / 3) < 0.1) return [3e6, 3e6, 3e6];
  return theta < Math.PI / 2 ? [0.4, 0.6, 1] : [0.3, 0.2, 0.1];
};

describe("HDRI pictures", () => {
  it("read run-length encoded and flat rows alike, in linear light", () => {
    const pixel = (x: number, y: number): [number, number, number] => [x + 1, y + 0.5, 0.25];
    for (const runs of [true, false]) {
      const picture = decodeHdr(hdrFile(16, 2, pixel, runs));
      expect([picture.width, picture.height]).toEqual([16, 2]);
      expect([picture.data[0], picture.data[1], picture.data[2], picture.data[(16 + 3) * 3]]).toEqual([
        expect.closeTo(1, 1), expect.closeTo(0.5, 1), expect.closeTo(0.25, 2), expect.closeTo(4, 1),
      ]);
    }
  });

  it("scale wide pictures down by whole steps to at most 2048 across, averaging what they take in", () => {
    const picture = decodeHdr(hdrFile(4100, 3, (x) => [x % 3 === 0 ? 3 : 0, 1, 1], false));
    expect([picture.width, picture.height, picture.data[0]]).toEqual([1366, 1, expect.closeTo(1, 1)]);
  });

  it("refuse what is no .hdr picture, rows in another order, or a file that ends early", () => {
    const good = hdrFile(8, 2, () => [1, 1, 1], true);
    expect(() => decodeHdr(new TextEncoder().encode("#?NOPE\n\n-Y 1 +X 1\n"))).toThrow(/not a Radiance/);
    expect(() => decodeHdr(hdrFile(8, 2, () => [1, 1, 1], true, "+Y"))).toThrow(/order/);
    expect(() => decodeHdr(good.subarray(0, good.length - 3))).toThrow(/ends early/);
  });
});

describe("environment pictures", () => {
  const width = 64, height = 32;
  const file = hdrFile(width, height, (x, y) => sky(x, y, width, height), true);
  const picture = decodeHdr(file);

  it("look the way they face, round the seam, turned about +Z", () => {
    expect(pictureAt(picture, 1, 0, 0)[0]).toBeGreaterThan(20);
    expect(pictureAt(picture, -1, 0, 0)[0]).toBeLessThan(1);
    // Turned a quarter, the mark comes round to +Y.
    expect(pictureAt(picture, 0, 1, 0, Math.PI / 2)[0]).toBeGreaterThan(20);
  });

  it("make cube faces that three.js reads mirrored in X, so the mark shows on the +X horizon", () => {
    const cube = pictureCube(picture, 8, 0, 1);
    const centre = (face: number) => DataUtils.fromHalfFloat(((cube.images as DataTexture[])[face]!.image.data as Uint16Array)[(4 * 8 + 4) * 4]!);
    // Face 1 is -X in WebGL's order; three.js looks there for +X.
    expect([centre(1) > 20, centre(0) < 1]).toEqual([true, true]);
    cube.dispose();
  });

  it("choose ways by brightness: tables that end at 1, the sun's cell most likely, and a scale that keeps a bright sun within half floats", () => {
    const tables = pictureTables(picture);
    expect([tables.width, tables.height, tables.rows.at(-1), tables.columns[tables.width]]).toEqual([64, 32, expect.closeTo(1, 6), expect.closeTo(1, 6)]);
    const steps = Array.from({ length: tables.height }, (_, row) => tables.rows[row + 1]! - tables.rows[row]!);
    // The likeliest row lies in the sun's band, a third of the way down.
    expect(Math.abs(((steps.indexOf(Math.max(...steps)) + 0.5) / height) * Math.PI - Math.PI / 3)).toBeLessThan(0.1);
    expect([pictureScale(picture, 1) > 40, pictureScale({ width: 1, height: 1, data: new Float32Array([5, 5, 5]) }, 2)]).toEqual([true, 1]);
  });

  it("live in scenes and files: chosen in the environment, kept by its edits, carried in the scene file", async () => {
    const image: HdrImage = { name: "sky.hdr", sha256: hexDigest(await sha256(file)), bytes: file };
    let scene: Scene = setEnvironment(newScene(), { background: 0, ambient: 0, hdri: { image, rotation: 30, strength: 2 } });
    expect(scene.environment.hdri).toMatchObject({ rotation: 30, strength: 2 });
    expect(setEnvironment(scene, { ...scene.environment })).toBe(scene);
    expect(environmentPicture(scene)).toMatchObject({ turn: expect.closeTo(Math.PI / 6, 6), strength: 2, picture: hdrPicture(image) });
    const json = sceneToJson(scene);
    expect((json.environment as { hdri: unknown }).hdri).toEqual({ image: { name: "sky.hdr", sha256: image.sha256 }, rotation: 30, strength: 2 });
    expect(sceneFromJson(json).environment.hdri?.image.bytes).toBeUndefined();
    const compute = new ComputeClient();
    const opened = (await decodeSceneFile(await encodeSceneFile(scene, [], compute), compute)).scene;
    expect([opened.environment.hdri?.image.sha256, opened.environment.hdri?.image.bytes?.length]).toEqual([image.sha256, file.length]);
    scene = setEnvironment(scene, { background: 0, ambient: 0 });
    expect(scene.environment.hdri).toBeUndefined();
  });

  it("are refused when their picture is named in a malformed way", () => {
    const json = sceneToJson(newScene());
    expect(() => sceneFromJson({ ...json, environment: { hdri: { image: { name: "sky.hdr", sha256: "abc" } } } })).toThrow(/HDRI's picture/);
    expect(() => sceneFromJson({ ...json, environment: { hdri: { image: { name: "sky.hdr", sha256: "a".repeat(64) }, strength: -1 } } })).toThrow(/strength/);
  });
});
