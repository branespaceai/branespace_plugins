// @vitest-environment node
import { describe, expect, it } from "vitest";
import { assignMaterial } from "../../src/document/edits";
import { evaluateNode } from "../../src/document/evaluate";
import { MATERIAL_PARAMS, type Material } from "../../src/document/materials";
import type { MeshNode, Modifier } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { exportText, gatherExport } from "../../src/files/exchange/formats";
import { readGltf } from "../../src/files/exchange/gltf";
import { gltfText } from "../../src/files/exchange/gltfWrite";
import { placeModel } from "../../src/files/exchange/model";
import { sha256Portable } from "../../src/files/scene/sha256";
import { faceCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { defaults } from "../../src/geometry/objects/params";
import { shownMesh } from "../../src/hierarchy/world";
import { hexDigest, type MapImage } from "../../src/textures/images";
import { newMap, type MaterialMap } from "../../src/textures/maps";
import { Kit } from "../support/gltfKit";

type Json = Record<string, unknown>;

/** Bytes that open as a PNG picture (its signature and the start of its header), which the reader never decodes. */
const png = (mark: number) => Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0, 0, 13, 0x49, 0x48, 0x44, 0x52, mark]);
const digest = (bytes: Uint8Array) => hexDigest(sha256Portable(bytes));
/** Each corner's mapping coordinates by where it stands and which way its face looks, whatever the faces' split into triangles. */
function cornerUvs(mesh: PolyMesh): [string, string][] {
  const out = new Map<string, string>(), key = (values: number[]) => values.map((value) => Math.round(value * 1e3) / 1e3 + 0).join(",");
  const at = (corner: number) => Array.from(mesh.positions.subarray(mesh.faceVertices[corner]! * 3, mesh.faceVertices[corner]! * 3 + 3));
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    const [a, b, c] = [at(start), at(start + 1), at(start + 2)];
    const u = b.map((value, axis) => value - a[axis]!), v = c.map((value, axis) => value - a[axis]!);
    const n = [u[1]! * v[2]! - u[2]! * v[1]!, u[2]! * v[0]! - u[0]! * v[2]!, u[0]! * v[1]! - u[1]! * v[0]!], size = Math.hypot(...n);
    for (let corner = start; corner < end; corner += 1) out.set(`${key(at(corner))}|${key(n.map((value) => value / size))}`, key([mesh.uvs![corner * 2]!, mesh.uvs![corner * 2 + 1]!]));
  }
  return [...out].sort(([x], [y]) => (x < y ? -1 : 1));
}

/** One textured triangle in a file whose material uses every texture and extension the reader takes. */
function texturedFile(material: Json = {}, images?: Json[]): Uint8Array {
  const kit = new Kit();
  const position = kit.floats([0, 0, 0, 1, 0, 0, 0, 1, 0], "VEC3", { min: [0, 0, 0], max: [1, 1, 0] });
  const uv = kit.floats([0, 0, 1, 0.25, 0.5, 1], "VEC2");
  const color = kit.view(png(1)), packed = kit.view(png(2));
  return kit.bytes({
    scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }], meshes: [{ primitives: [{ attributes: { POSITION: position, TEXCOORD_0: uv }, material: 0 }] }],
    images: images ?? [{ bufferView: color, mimeType: "image/png", name: "color.png" }, { bufferView: packed, mimeType: "image/png" }],
    textures: [{ source: 0 }, { source: 1 }],
    materials: [{
      name: "Textured", alphaMode: "MASK", alphaCutoff: 0.3, emissiveFactor: [0.5, 0.4, 0.2],
      pbrMetallicRoughness: { baseColorTexture: { index: 0, extensions: { KHR_texture_transform: { scale: [2, 3] } } }, metallicRoughnessTexture: { index: 1 }, metallicFactor: 0.8, roughnessFactor: 0.6 },
      normalTexture: { index: 1, scale: 0.5 }, emissiveTexture: { index: 0 }, occlusionTexture: { index: 1 },
      extensions: {
        KHR_materials_clearcoat: { clearcoatFactor: 0.9, clearcoatRoughnessFactor: 0.1 }, KHR_materials_sheen: { sheenColorFactor: [1, 0, 0], sheenRoughnessFactor: 0.4 },
        KHR_materials_transmission: { transmissionFactor: 1 }, KHR_materials_volume: { thicknessFactor: 1, attenuationColor: [1, 1, 1], attenuationDistance: 2 }, KHR_materials_ior: { ior: 1.4 },
      },
      ...material,
    }],
  });
}

describe("glTF textures in", () => {
  it("become bitmap maps with their factors folded into the amounts, and the extensions material values", () => {
    const model = readGltf(texturedFile(), "test");
    const { params, maps } = model.materials[0]!;
    expect([maps?.diffuse?.image?.name, maps?.diffuse?.image?.sha256, maps?.diffuse?.params.u_tile, maps?.diffuse?.params.v_tile]).toEqual(["color.png", digest(png(1)), 2, 3]);
    // Roughness is green times its factor, metalness blue times its own; the mask cuts at its cutoff.
    expect([maps?.glossiness?.params, maps?.metalness?.params, maps?.glossiness?.image?.sha256]).toEqual([
      expect.objectContaining({ mono: "green", invert: true }), expect.objectContaining({ mono: "blue", invert: false }), digest(png(2)),
    ]);
    expect([maps?.opacity?.params.mono, maps?.normal?.image?.sha256, maps?.self_illumination?.image?.sha256]).toEqual(["alpha", digest(png(2)), digest(png(1))]);
    expect(params).toMatchObject({
      glossiness: 100, glossiness_amount: expect.closeTo(60, 4), metalness: 0, metalness_amount: expect.closeTo(80, 4), normal_amount: 50,
      opacity_amount: expect.closeTo(50 / 0.7, 4), self_illumination: 0, self_illumination_amount: 50,
      coat: expect.closeTo(90, 4), coat_glossiness: expect.closeTo(90, 4), sheen: 100, sheen_color: "#ff0000", sheen_glossiness: expect.closeTo(60, 4),
      refraction: 100, ior: expect.closeTo(1.4, 6), absorption_color: "#ffffff", absorption_depth: 2,
    });
    expect(model.notes).toContain("Ambient occlusion textures were left out.");
  });

  it("bring their texture coordinates on an Unwrap UVW, v turned up, and scale an absorption depth with the model", () => {
    const model = readGltf(texturedFile(), "test");
    const placed = placeModel(newScene(), model, { up: "y", scale: 10 }).scene;
    const node = placed.nodes[0] as MeshNode;
    const unwrap = node.modifiers[0] as Modifier;
    expect([unwrap.kind, Array.from(unwrap.uvs!), "uvs" in node.mesh]).toEqual(["unwrap", [0, 1, 1, 0.75, 0.5, 0], false]);
    expect(Array.from(evaluateNode(node).mesh.uvs!)).toEqual([0, 1, 1, 0.75, 0.5, 0]);
    expect([placed.materials[0]!.params.absorption_depth, placed.materials[0]!.maps?.diffuse?.image?.bytes?.length]).toEqual([20, png(1).length]);
  });

  it("leave out pictures kept in separate files and textures on a second set of coordinates, saying so", () => {
    const external = readGltf(texturedFile({}, [{ uri: "color.png" }, { uri: "packed.png" }]), "test");
    expect([external.materials[0]!.maps, external.notes.some((note) => /separate files/.test(note))]).toEqual([undefined, true]);
    const second = readGltf(texturedFile({ pbrMetallicRoughness: { baseColorTexture: { index: 0, texCoord: 1 } }, normalTexture: undefined, emissiveTexture: undefined }), "test");
    expect([second.materials[0]!.maps?.diffuse, second.notes.some((note) => /second set/.test(note))]).toEqual([undefined, true]);
  });
});

describe("glTF textures out", () => {
  const image = (mark: number): MapImage => ({ name: `picture${mark}.png`, mediaType: "image/png", sha256: digest(png(mark)), bytes: png(mark) });
  const bitmap = (picture: MapImage, params: Json = {}): MaterialMap => ({ ...newMap("bitmap"), params: { ...newMap("bitmap").params, ...params } as MaterialMap["params"], image: picture });

  it("go as textures glTF reads as they are, with texture coordinates, and the extensions, and come back as they were", () => {
    const color = image(1), packed = image(2);
    const material: Material = {
      id: "mat1", name: "Varnish", extraParams: {}, extra: {},
      params: { ...defaults(MATERIAL_PARAMS), glossiness: 100, glossiness_amount: 60, metalness: 0, metalness_amount: 80, normal_amount: 50, coat: 90, sheen: 50, refraction: 100, absorption_depth: 2, ior: 1.4 },
      maps: {
        diffuse: bitmap(color, { u_tile: 2, v_tile: 3 }), glossiness: bitmap(packed, { mono: "green", invert: true }), metalness: bitmap(packed, { mono: "blue" }),
        normal: bitmap(packed), bump: newMap("noise"),
      },
    };
    const scene: Scene = assignMaterial({ ...newScene(), nodes: [nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" })] }, ["n1"], material);
    const json = JSON.parse(exportText(gatherExport(scene, { generator: "test" }), "gltf", "z")!) as Json & { materials: Json[]; meshes: { primitives: { attributes: Json }[] }[]; images: Json[] };
    const written = json.materials[0] as Json & { pbrMetallicRoughness: Json; extensions: Json };
    expect([json.images.map((item) => item.mimeType), (json.textures as Json[]).length]).toEqual([["image/png", "image/png"], 2]);
    expect(written.pbrMetallicRoughness).toMatchObject({
      baseColorFactor: [1, 1, 1, 1], baseColorTexture: { index: 0, extensions: { KHR_texture_transform: { scale: [2, 3] } } }, metallicRoughnessTexture: { index: 1 },
      metallicFactor: 0.8, roughnessFactor: 0.6,
    });
    expect([written.normalTexture, Object.keys(written.extensions).sort()]).toEqual([{ index: 1, scale: 0.5 }, [
      "KHR_materials_clearcoat", "KHR_materials_ior", "KHR_materials_sheen", "KHR_materials_specular", "KHR_materials_transmission", "KHR_materials_volume",
    ]]);
    // Half the box's smallest side, as the renderers take a refractive object's thickness.
    expect((written.extensions.KHR_materials_volume as Json).thicknessFactor).toBeGreaterThan(0);
    expect(json.extensionsUsed).toContain("KHR_texture_transform");
    expect(json.meshes[0]!.primitives[0]!.attributes.TEXCOORD_0).toBeTypeOf("number");
    // Read back: the same pictures by their digests, the same factors, and the box's own mapping coordinates.
    const back = readGltf(new TextEncoder().encode(JSON.stringify(json)), "back");
    const maps = back.materials[0]!.maps!;
    expect([maps.diffuse?.image?.sha256, maps.glossiness?.image?.sha256, maps.normal?.image?.sha256, maps.bump]).toEqual([color.sha256, packed.sha256, packed.sha256, undefined]);
    expect(back.materials[0]!.params).toMatchObject({ glossiness_amount: expect.closeTo(60, 4), metalness_amount: expect.closeTo(80, 4), normal_amount: 50, coat: expect.closeTo(90, 4) });
    const placed = placeModel(newScene(), back, { up: "z", scale: 1 }).scene;
    const box = scene.nodes[0]!, imported = placed.nodes.find((node) => node.type === "mesh") as MeshNode;
    expect(cornerUvs(evaluateNode(imported).mesh)).toEqual(cornerUvs(shownMesh(scene, box as never)!));
  });
});

describe("morph targets on a textured model", () => {
  it("come in with the Unwrap UVW under the Morph, and go out again as targets with their coordinates", () => {
    const kit = new Kit();
    const position = kit.floats([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0], "VEC3", { min: [0, 0, 0], max: [1, 1, 0] });
    const uv = kit.floats([0, 1, 1, 1, 1, 0, 0, 0], "VEC2");
    const lift = kit.floats([0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1], "VEC3", { min: [0, 0, 0], max: [0, 0, 1] });
    const indices = new Uint16Array([0, 1, 2, 0, 2, 3]);
    kit.accessors.push({ bufferView: kit.view(new Uint8Array(indices.buffer)), componentType: 5123, count: 6, type: "SCALAR" });
    const model = readGltf(kit.bytes({
      scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0, name: "Face" }],
      meshes: [{ weights: [0.5], extras: { targetNames: ["Lift"] }, primitives: [{ attributes: { POSITION: position, TEXCOORD_0: uv }, indices: 3, targets: [{ POSITION: lift }], material: 0 }] }],
      images: [{ bufferView: kit.view(png(1)), mimeType: "image/png" }], textures: [{ source: 0 }],
      materials: [{ pbrMetallicRoughness: { baseColorTexture: { index: 0 } } }],
    }), "test");
    const scene = placeModel(newScene(), model, { up: model.up, scale: 1 }).scene;
    expect((scene.nodes[0] as MeshNode).modifiers.map((entry) => entry.kind)).toEqual(["unwrap", "morph"]);
    const json = JSON.parse(gltfText(gatherExport(scene, { generator: "test", stored: scene }))) as { meshes: { primitives: { attributes: Json; targets?: unknown[] }[]; weights?: number[] }[] };
    const [primitive] = json.meshes[0]!.primitives;
    expect(primitive!.targets?.length).toBe(1);
    expect(primitive!.attributes.TEXCOORD_0).toBeDefined();
    expect(json.meshes[0]!.weights).toEqual([0.5]);
  });
});

describe("tiling across glTF's v, which runs down its pictures", () => {
  const frac = (value: number) => value - Math.floor(value);
  /** How far apart two rows of a repeating picture are. */
  const apart = (a: number, b: number) => Math.min(frac(a - b), frac(b - a));
  // Rows from the picture's top: glTF samples at v times the scale plus the offset; the Studio counts its tiles from the bottom.
  const gltfRow = (v: number, scale: number, offset: number) => frac(v * scale + offset);
  const studioRow = (v: number, tile: number) => 1 - frac(v * tile);

  it("goes out with the offset that shows the Studio's rows, and comes back as the same tiling without a note", () => {
    const bytes = png(2);
    const material: Material = {
      id: "mat1", name: "Tiled", extraParams: {}, extra: {}, params: defaults(MATERIAL_PARAMS),
      maps: { diffuse: { ...newMap("bitmap"), params: { ...newMap("bitmap").params, v_tile: 0.5 }, image: { name: "p.png", mediaType: "image/png", sha256: digest(bytes), bytes } } },
    };
    const scene: Scene = assignMaterial({ ...newScene(), nodes: [nodeFromJson({ id: "n1", kind: "plane", name: "Plane001", color: "#1a9a70" })] }, ["n1"], material);
    const text = gltfText(gatherExport(scene, { generator: "test" }));
    const transform = JSON.parse(text).materials[0].pbrMetallicRoughness.baseColorTexture.extensions.KHR_texture_transform as { scale: number[]; offset?: number[] };
    expect(transform).toEqual({ offset: [0, 0.5], scale: [1, 0.5] });
    const uvs = shownMesh(scene, scene.nodes[0] as never)!.uvs!;
    // The file holds 1 - v for each corner.
    for (let corner = 0; corner < uvs.length / 2; corner += 1) expect(apart(studioRow(uvs[corner * 2 + 1]!, 0.5), gltfRow(1 - uvs[corner * 2 + 1]!, 0.5, 0.5))).toBeLessThan(1e-6);
    const back = readGltf(new TextEncoder().encode(text), "test");
    expect(back.notes.filter((note) => note.startsWith("Texture offsets"))).toEqual([]);
    expect(back.materials[0]!.maps?.diffuse?.params).toMatchObject({ u_tile: 1, v_tile: 0.5 });
  });

  it("says so when a file tiles part of a picture in v without that offset, whose rows then fall elsewhere", () => {
    const kit = new Kit();
    const position = kit.floats([0, 0, 0, 1, 0, 0, 0, 1, 0], "VEC3", { min: [0, 0, 0], max: [1, 1, 0] });
    const model = readGltf(kit.bytes({
      scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }],
      meshes: [{ primitives: [{ attributes: { POSITION: position, TEXCOORD_0: kit.floats([0, 0.5, 1, 0.2, 0, 0.9], "VEC2") }, material: 0 }] }],
      images: [{ bufferView: kit.view(png(3)), mimeType: "image/png" }], textures: [{ source: 0 }],
      materials: [{ pbrMetallicRoughness: { baseColorTexture: { index: 0, extensions: { KHR_texture_transform: { scale: [1, 0.5] } } } } }],
      extensionsUsed: ["KHR_texture_transform"],
    }), "test");
    expect(model.notes).toContain("Texture offsets, turns and mirroring were left out, and tiling by part of a picture in v may show it shifted.");
  });
});
