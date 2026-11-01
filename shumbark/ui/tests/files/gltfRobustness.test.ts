// @vitest-environment node
/** glTF files that cost the importer far more than their size, that it refused though it reads them, or that it wrote wrongly. */
import { describe, expect, it } from "vitest";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { gatherExport } from "../../src/files/exchange/formats";
import { readGltf } from "../../src/files/exchange/gltf";
import { gltfText } from "../../src/files/exchange/gltfWrite";
import { ExchangeError, placeModel } from "../../src/files/exchange/model";
import { Kit } from "../support/gltfKit";

const outcome = (bytes: Uint8Array): string => {
  try {
    readGltf(bytes, "test");
    return "read";
  } catch (error) {
    return error instanceof ExchangeError ? `refused: ${error.message}` : `crashed: ${String(error)}`;
  }
};
const triangleAt = (kit: Kit) => kit.floats([0, 0, 0, 1, 0, 0, 0, 1, 0], "VEC3", { min: [0, 0, 0], max: [1, 1, 0] });

describe("a small glTF file that declares a large model", () => {
  it("is refused at once when its accessors declare more elements without data than a model holds", () => {
    const bytes = new TextEncoder().encode(JSON.stringify({
      asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }],
      meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
      // No buffer view: sixty million zeros, which glTF allows (for sparse values to replace).
      accessors: [{ componentType: 5126, count: 60_000_000, type: "VEC3", min: [0, 0, 0], max: [0, 0, 0] }],
    }));
    const started = performance.now();
    expect(outcome(bytes)).toBe("refused: The file's accessors declare more elements without data than a model can hold.");
    expect(performance.now() - started).toBeLessThan(1000);
  });

  it("is refused when its nodes share a mesh into more objects than a scene holds", () => {
    const kit = new Kit(), position = triangleAt(kit);
    const nodes = Array.from({ length: 1001 }, () => ({ mesh: 0 }));
    const bytes = kit.bytes({
      scene: 0, scenes: [{ nodes: nodes.map((_, at) => at) }], nodes,
      meshes: [{ primitives: Array.from({ length: 100 }, () => ({ attributes: { POSITION: position } })) }],
    });
    expect(outcome(bytes)).toBe("refused: The file makes more than 100000 objects.");
  });
});

describe("placing a large model", () => {
  /** 20,000 nodes showing one triangle each, the first moving over `seconds` when given. */
  function model(seconds?: number) {
    const kit = new Kit(), position = triangleAt(kit);
    const nodes = Array.from({ length: 20000 }, (_, at) => ({ mesh: 0, translation: [at, 0, 0] }));
    const animations = seconds === undefined ? {} : {
      animations: [{ samplers: [{ input: kit.floats([0, seconds], "SCALAR", { min: [0], max: [seconds] }), output: kit.floats([0, 0, 0, 10, 0, 0], "VEC3") }],
        channels: [{ sampler: 0, target: { node: 0, path: "translation" } }] }],
    };
    return readGltf(kit.bytes({ scene: 0, scenes: [{ nodes: nodes.map((_, at) => at) }], nodes, meshes: [{ primitives: [{ attributes: { POSITION: position } }] }], ...animations }), "test");
  }
  const timed = (seconds?: number) => {
    const read = model(seconds), started = performance.now();
    placeModel(newScene(), read, { up: "y", scale: 1 });
    return (performance.now() - started) / 1000;
  };

  it("takes time in step with its objects, and places only what moves (and what it hangs from) at each frame", () => {
    const still = timed(), moving = timed(100);
    expect(still).toBeLessThan(2);
    expect(moving - still).toBeLessThan(1);
  }, 120_000);
});

describe("WebP textures without a fallback picture", () => {
  it("are read when the file lists their extension as required, as it must", () => {
    const kit = new Kit(), position = triangleAt(kit);
    // Bytes that open as a WebP picture by their signature, which the reader never decodes.
    const webp = Uint8Array.from([..."RIFF"].map((c) => c.charCodeAt(0)).concat([8, 0, 0, 0], [..."WEBPVP8 "].map((c) => c.charCodeAt(0))));
    const model = readGltf(kit.bytes({
      scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }],
      meshes: [{ primitives: [{ attributes: { POSITION: position, TEXCOORD_0: kit.floats([0, 0, 1, 0, 0, 1], "VEC2") }, material: 0 }] }],
      images: [{ bufferView: kit.view(webp), mimeType: "image/webp" }], textures: [{ extensions: { EXT_texture_webp: { source: 0 } } }],
      materials: [{ pbrMetallicRoughness: { baseColorTexture: { index: 0 } } }],
      extensionsUsed: ["EXT_texture_webp"], extensionsRequired: ["EXT_texture_webp"],
    }), "test");
    expect(model.materials[0]!.maps?.diffuse?.image?.mediaType).toBe("image/webp");
  });
});

describe("an exported animation", () => {
  it("is left out when nothing it would hold changes in glTF, such as a camera's scale", () => {
    const scene: Scene = {
      ...newScene(), time: { ...newScene().time, start: 0, end: 10 },
      nodes: [
        nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" }),
        nodeFromJson({ id: "n2", kind: "camera", name: "Camera001", transform: { position: [0, -100, 40] }, animation: { scale: [[0, [1, 1, 1]], [10, [2, 2, 2]]] } }),
      ],
    };
    const json = JSON.parse(gltfText(gatherExport(scene, { generator: "test", stored: scene }))) as { animations?: unknown[]; accessors: unknown[] };
    expect(json.animations).toBeUndefined();
    // Nor are its times written.
    expect(json.accessors.length).toBe(gltfAccessorsWithout(scene));
  });
});

/** The accessors the scene's export writes once its keys are gone. */
function gltfAccessorsWithout(scene: Scene): number {
  const still = { ...scene, nodes: scene.nodes.map((node) => ({ ...node, animation: undefined })) } as Scene;
  return (JSON.parse(gltfText(gatherExport(still, { generator: "test", stored: still }))) as { accessors: unknown[] }).accessors.length;
}
