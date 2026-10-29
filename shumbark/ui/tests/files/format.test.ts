// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { newScene, type Scene } from "../../src/document/scene";
import { CHUNK_HEADER_BYTES, HEADER_BYTES, readContainer, writeContainer, type ContainerChunk } from "../../src/files/scene/chunks";
import { FLAG_ANCILLARY, FLAG_COPY_SAFE, FLAG_DEFLATE, encodePayload, sha256 } from "../../src/files/scene/payload";
import { MATERIAL_PARAMS, type Material } from "../../src/document/materials";
import { nodeFromJson } from "../../src/document/nodeJson";
import { decodeSceneFile, encodeSceneFile, SceneFileError } from "../../src/files/scene/sceneFile";
import { defaults } from "../../src/geometry/objects/params";
import { hexDigest } from "../../src/textures/images";
import { newMap } from "../../src/textures/maps";

const compute = new ComputeClient();
const bytes = async (blob: Blob) => new Uint8Array(await blob.arrayBuffer());
const bigScene = (): Scene => ({
  ...newScene(), name: "Desk lamp",
  nodes: Array.from({ length: 60 }, (_, index) => {
    const raw = { id: `n${index}`, kind: "future_box", name: `Box ${index}`, params: { width: index } };
    return { type: "foreign" as const, id: raw.id, name: raw.name, kind: raw.kind, raw };
  }),
});

async function chunk(id: string, flags: number, text: string): Promise<ContainerChunk> {
  const raw = new TextEncoder().encode(text);
  return { id, flags, rawLength: raw.byteLength, sha256: await sha256(raw), stored: new Blob([raw]) };
}

describe(".shumbark files", () => {
  it("carry each picture once, in an IMAG chunk, for every map that shows it", async () => {
    const bytes = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 1, 2, 3, 4]);
    const image = { name: "a.png", mediaType: "image/png" as const, sha256: hexDigest(await sha256(bytes)), bytes };
    const bitmap = { ...newMap("bitmap"), image };
    const first: Material = { id: "mat1", name: "A", params: defaults(MATERIAL_PARAMS), maps: { diffuse: bitmap }, extraParams: {}, extra: {} };
    const second: Material = { ...first, id: "mat2", name: "B", maps: { bump: bitmap } };
    const wearing = (id: string, material: string) => nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70", material });
    const scene: Scene = { ...newScene(), nodes: [wearing("n1", "mat1"), wearing("n2", "mat2")], materials: [first, second] };
    const file = await encodeSceneFile(scene, [], compute);
    const container = await readContainer(file);
    expect(container.chunks.map((item) => [item.id, item.flags & ~FLAG_DEFLATE])).toEqual([["SCNE", 0], ["IMAG", FLAG_ANCILLARY | FLAG_COPY_SAFE]]);
    expect([container.chunks[1]!.rawLength, bytes.byteLength]).toEqual([8, 8]);
    const decoded = (await decodeSceneFile(file, compute)).scene;
    expect(decoded).toEqual(scene);
    expect(decoded.materials[0]!.maps!.diffuse!.image!.bytes).toBe(decoded.materials[1]!.maps!.bump!.image!.bytes);
    // Without its chunk a picture is kept by name and digest, and saved again as such.
    const bare = writeContainer(container.chunks.filter((item) => item.id === "SCNE"));
    const missing = (await decodeSceneFile(bare, compute)).scene;
    expect(missing.materials[0]!.maps!.diffuse!.image).toEqual({ name: "a.png", mediaType: "image/png", sha256: image.sha256 });
    expect((await readContainer(await encodeSceneFile(missing, [], compute))).chunks.map((item) => item.id)).toEqual(["SCNE"]);
  });

  it("round-trips a small scene uncompressed and a large one deflated", async () => {
    for (const scene of [newScene(), bigScene()]) {
      const file = await encodeSceneFile(scene, [], compute);
      const container = await readContainer(file);
      expect(container.chunks.map((item) => item.id)).toEqual(["SCNE"]);
      expect(Boolean(container.chunks[0]!.flags & FLAG_DEFLATE)).toBe(scene.nodes.length > 0);
      const decoded = await decodeSceneFile(file, compute);
      expect(decoded.scene).toEqual(scene);
      expect(decoded.preserved).toEqual([]);
      expect(decoded.dropped).toBe(0);
    }
  });

  it("aligns every payload to 8 bytes and records sizes in the header", async () => {
    const extra = await chunk("XTRA", FLAG_ANCILLARY | FLAG_COPY_SAFE, "odd");
    const file = await encodeSceneFile(bigScene(), [extra], compute);
    const view = new DataView((await bytes(file)).buffer);
    let offset = HEADER_BYTES;
    expect(view.getUint32(16, true)).toBe(2);
    for (let index = 0; index < 2; index += 1) {
      const stored = Number(view.getBigUint64(offset + 8, true));
      expect((offset + CHUNK_HEADER_BYTES) % 8).toBe(0);
      offset += CHUNK_HEADER_BYTES + stored + ((8 - (stored % 8)) % 8);
    }
    expect(offset).toBe(file.size);
  });

  it("keeps copy-safe chunks from newer releases byte for byte and drops the others", async () => {
    const keep = await chunk("PRVW", FLAG_ANCILLARY | FLAG_COPY_SAFE, "thumbnail bytes");
    const drop = await chunk("CACH", FLAG_ANCILLARY, "derived data");
    const opened = await decodeSceneFile(writeContainer([...(await readContainer(await encodeSceneFile(newScene(), [], compute))).chunks, keep, drop], 7), compute);
    expect(opened.dropped).toBe(1);
    expect(opened.preserved.map((item) => item.id)).toEqual(["PRVW"]);
    const saved = await readContainer(await encodeSceneFile(opened.scene, opened.preserved, compute));
    expect(saved.minor).toBe(0);
    expect(saved.chunks.map((item) => item.id)).toEqual(["SCNE", "PRVW"]);
    expect(await bytes(saved.chunks[1]!.stored)).toEqual(new TextEncoder().encode("thumbnail bytes"));
    expect(saved.chunks[1]!.sha256).toEqual(keep.sha256);
  });

  it("refuses critical data it does not understand", async () => {
    const scene = (await readContainer(await encodeSceneFile(newScene(), [], compute))).chunks;
    const file = writeContainer([...scene, await chunk("MATL", 0, "materials")]);
    await expect(decodeSceneFile(file, compute)).rejects.toThrow(/newer release/);
  });

  it("detects corruption, truncation, trailing data and foreign files", async () => {
    const good = await bytes(await encodeSceneFile(newScene(), [], compute));
    const corrupt = good.slice(); corrupt[HEADER_BYTES + CHUNK_HEADER_BYTES + 3]! ^= 0xff;
    await expect(decodeSceneFile(new Blob([corrupt]), compute)).rejects.toThrow(/integrity/);
    await expect(decodeSceneFile(new Blob([good.slice(0, good.length - 9)]), compute)).rejects.toThrow(/ends inside/);
    await expect(decodeSceneFile(new Blob([good, new Uint8Array(8)]), compute)).rejects.toThrow(/after its last chunk/);
    await expect(decodeSceneFile(new Blob(["PK\u0003\u0004 not a scene at all, but long enough"]), compute)).rejects.toThrow(/not a Shumbark scene/);
    await expect(decodeSceneFile(new Blob(["tiny"]), compute)).rejects.toBeInstanceOf(SceneFileError);
  });

  it("reads newer minor versions but refuses a newer major version", async () => {
    const good = await bytes(await encodeSceneFile(newScene(), [], compute));
    const minor = good.slice(); new DataView(minor.buffer).setUint16(10, 9, true);
    expect((await decodeSceneFile(new Blob([minor]), compute)).scene.name).toBe("Untitled");
    const major = good.slice(); new DataView(major.buffer).setUint16(8, 2, true);
    await expect(decodeSceneFile(new Blob([major]), compute)).rejects.toThrow(/format 2/);
  });

  it("stops inflating a chunk that expands beyond its declared length", async () => {
    const raw = new TextEncoder().encode(JSON.stringify({ ...newScene(), padding: "x".repeat(4000) }));
    const payload = await encodePayload(raw, true);
    expect(payload.flags & FLAG_DEFLATE).toBe(FLAG_DEFLATE);
    const lying: ContainerChunk = { id: "SCNE", flags: payload.flags, rawLength: 100, sha256: payload.sha256, stored: new Blob([payload.stored as Uint8Array<ArrayBuffer>]) };
    await expect(decodeSceneFile(writeContainer([lying]), compute)).rejects.toThrow(/expands beyond/);
  });

  it("keeps unknown scene fields and nodes from newer releases, and refuses a newer scene version", async () => {
    const encode = async (value: unknown) => {
      const raw = new TextEncoder().encode(JSON.stringify(value));
      const payload = await encodePayload(raw, false);
      return writeContainer([{ id: "SCNE", flags: 0, rawLength: payload.rawLength, sha256: payload.sha256, stored: new Blob([raw]) }]);
    };
    const future = { format: "shumbark.scene", version: 1, name: "Future", units: "meters", grid: { spacing: 1, major_every: 5 }, nodes: [{ id: "n9", kind: "torus_knot", name: "Knot", p: 3 }], lights: [{ kind: "sky" }] };
    const opened = await decodeSceneFile(await encode(future), compute);
    expect(opened.scene.extra).toEqual({ lights: [{ kind: "sky" }] });
    const again = await decodeSceneFile(await encodeSceneFile(opened.scene, [], compute), compute);
    expect(again.scene).toEqual(opened.scene);
    await expect(decodeSceneFile(await encode({ ...future, version: 4 }), compute)).rejects.toThrow(/newer release/);
    await expect(decodeSceneFile(await encode({ ...future, units: "parsecs" }), compute)).rejects.toThrow(/units/);
  });
});
