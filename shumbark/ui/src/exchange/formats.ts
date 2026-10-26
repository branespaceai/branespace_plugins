/**
 * Import and export by format. A file's format is told by its first bytes where it has a signature (glTF
 * binary, binary STL, .3ds), else by its name, else by its text. Exports gather the shown objects, or the
 * shown selected ones, with their evaluated meshes, materials and cameras.
 */
import { nodeMesh } from "../document/evaluate";
import { isGeometry } from "../document/nodes";
import type { Scene } from "../document/scene";
import { num } from "../geometry/objects/params";
import { isGlb, readGltf } from "./gltf";
import { gltfText, writeGltf } from "./gltfWrite";
import { ExchangeError, type ExportScene, type ImportedModel, type UpAxis } from "./model";
import { readObj, writeObj } from "./obj";
import { isBinaryStl, readStl, writeStl } from "./stl";
import { is3ds, read3ds } from "./tds";

/** The largest file an import reads; models this big already strain a browser tab. */
export const MAX_IMPORT_BYTES = 128 * 1024 * 1024;
/** The most text Copy to Clipboard hands over; more is better exported as a file. */
export const MAX_CLIPBOARD_CHARACTERS = 16 * 1024 * 1024;

export type ImportFormat = "glb" | "gltf" | "obj" | "stl" | "3ds";

export function detectFormat(name: string, bytes: Uint8Array): ImportFormat | undefined {
  if (isGlb(bytes)) return "glb";
  if (is3ds(bytes) && /\.3ds$/i.test(name)) return "3ds";
  if (isBinaryStl(bytes)) return "stl";
  const extension = /\.([a-z0-9]+)$/i.exec(name)?.[1]?.toLowerCase();
  if (extension === "obj" || extension === "stl" || extension === "gltf") return extension;
  if (extension === "glb") return "glb";
  if (extension === "3ds" || is3ds(bytes)) return "3ds";
  const start = new TextDecoder().decode(bytes.subarray(0, 512)).trimStart();
  if (start.startsWith("{")) return "gltf";
  if (/^solid\b/.test(start)) return "stl";
  if (/^(#|v |vn |vt |o |g |mtllib )/m.test(start)) return "obj";
  return undefined;
}

/** Reads a model file; throws an ExchangeError saying what is wrong with it. */
export function readModel(name: string, bytes: Uint8Array): ImportedModel {
  if (bytes.length > MAX_IMPORT_BYTES) throw new ExchangeError(`The file is larger than ${MAX_IMPORT_BYTES / 1024 / 1024} MiB.`);
  if (bytes.length === 0) throw new ExchangeError("The file is empty.");
  const base = name.replace(/\.[^.]*$/, "") || "Object";
  switch (detectFormat(name, bytes)) {
    case "glb": case "gltf": return readGltf(bytes, base);
    case "obj": return readObj(new TextDecoder().decode(bytes), base);
    case "stl": return readStl(bytes, base);
    case "3ds": return read3ds(bytes, base);
    default: throw new ExchangeError("The file is not one of the formats this release imports: OBJ, STL, glTF (.gltf or .glb) or .3ds.");
  }
}

export type ExportFormat = "glb" | "gltf" | "obj" | "stl";

export interface ExportFormatInfo {
  readonly label: string;
  readonly extension: string;
  readonly mediaType: string;
  /** Text formats can also go to the clipboard. */
  readonly text: boolean;
  readonly note: string;
}

export const EXPORT_FORMATS: Readonly<Record<ExportFormat, ExportFormatInfo>> = {
  glb: {
    label: "glTF binary (.glb)", extension: ".glb", mediaType: "model/gltf-binary", text: false,
    note: "Objects keep their transforms, materials and cameras; one scene unit becomes one meter, and Y is up.",
  },
  gltf: {
    label: "glTF text (.gltf)", extension: ".gltf", mediaType: "model/gltf+json", text: true,
    note: "As glTF binary, with the data inside the text, so the file stands alone.",
  },
  obj: {
    label: "OBJ (.obj)", extension: ".obj", mediaType: "model/obj", text: true,
    note: "Polygons with normals and smoothing groups, in scene space; material names only, as OBJ keeps materials apart.",
  },
  stl: {
    label: "STL binary (.stl)", extension: ".stl", mediaType: "model/stl", text: false,
    note: "Triangles only, in scene units with Z up, as 3D printing expects.",
  },
};

/** What an export holds: the shown objects, or the shown ones among `only`. */
export function gatherExport(scene: Scene, options: { only?: ReadonlySet<string>; generator: string }): ExportScene {
  const materials = new Map(scene.materials.map((material) => [material.id, material]));
  const shown = scene.nodes.filter((node) => node.type !== "foreign" && !node.hidden && (!options.only || options.only.has(node.id)));
  const meshes = shown.filter(isGeometry).map((node) => {
    const material = node.material === undefined ? undefined : materials.get(node.material);
    return { name: node.name, mesh: nodeMesh(node), transform: node.transform, color: node.color, ...(material ? { material } : {}) };
  });
  const cameras = shown.flatMap((node) => node.type === "camera"
    ? [{ name: node.name, transform: node.transform, fov: num(node.params, "fov"), targetDistance: num(node.params, "target_distance") }] : []);
  return { name: scene.name, meshes, cameras, aspect: scene.render.width / scene.render.height, generator: options.generator };
}

export function exportBlob(scene: ExportScene, format: ExportFormat, up: UpAxis): Blob {
  switch (format) {
    case "glb": return writeGltf(scene, true);
    case "gltf": return writeGltf(scene, false);
    case "obj": return new Blob(writeObj(scene, up), { type: "model/obj" });
    case "stl": return writeStl(scene);
  }
}

/** The export as text, for Copy to Clipboard (made at once, as the copy must happen within the click); undefined for binary formats. */
export function exportText(scene: ExportScene, format: ExportFormat, up: UpAxis): string | undefined {
  if (!EXPORT_FORMATS[format].text) return undefined;
  return format === "obj" ? writeObj(scene, up).join("") : gltfText(scene);
}

export const polygonCount = (scene: ExportScene) => scene.meshes.reduce((total, object) => total + object.mesh.faceStarts.length - 1, 0);
