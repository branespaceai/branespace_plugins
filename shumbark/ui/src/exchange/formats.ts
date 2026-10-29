/**
 * Import and export by format. A file's format is told by its first bytes where it has a signature (glTF
 * binary, binary STL, .3ds), else by its name, else by its text. Exports gather the shown objects, or the
 * shown selected ones, with their evaluated meshes, materials and cameras. A shape exports as a mesh once a
 * modifier made one of it, or as its tubes with Renderable on; otherwise it is an empty node of the tree.
 */
import { renderMesh } from "../document/evaluate";
import { lookSlot, materialLooks, type Material } from "../document/materials";
import { isGeometry, isObject } from "../document/nodes";
import type { Scene } from "../document/scene";
import { matrixTransform, transformMatrix } from "../document/transforms";
import { compact } from "../geometry/mesh/editing";
import { faceCount, materialId, type PolyMesh } from "../geometry/mesh/polymesh";
import { num } from "../geometry/objects/params";
import { ancestorsOf, geometryMatrix, treeOrder, worldMatrix } from "../hierarchy/links";
import { worldMesh } from "../hierarchy/world";
import { isGlb, readGltf } from "./gltf";
import { gltfText, writeGltf } from "./gltfWrite";
import { ExchangeError, type ExportCamera, type ExportMesh, type ExportNode, type ExportScene, type ImportedModel, type UpAxis } from "./model";
import { readObj, writeObj } from "./obj";
import { isBinaryStl, readStl, writeStl } from "./stl";
import { isSvgText, readSvg } from "./svg";
import { is3ds, read3ds } from "./tds";

/** The largest file an import reads; models this big already strain a browser tab. */
export const MAX_IMPORT_BYTES = 128 * 1024 * 1024;
/** The most text Copy to Clipboard hands over; more is better exported as a file. */
export const MAX_CLIPBOARD_CHARACTERS = 16 * 1024 * 1024;

export type ImportFormat = "glb" | "gltf" | "obj" | "stl" | "3ds" | "svg";

export function detectFormat(name: string, bytes: Uint8Array): ImportFormat | undefined {
  if (isGlb(bytes)) return "glb";
  if (is3ds(bytes) && /\.3ds$/i.test(name)) return "3ds";
  if (isBinaryStl(bytes)) return "stl";
  const extension = /\.([a-z0-9]+)$/i.exec(name)?.[1]?.toLowerCase();
  if (extension === "obj" || extension === "stl" || extension === "gltf" || extension === "svg") return extension;
  if (extension === "glb") return "glb";
  if (extension === "3ds" || is3ds(bytes)) return "3ds";
  const start = new TextDecoder().decode(bytes.subarray(0, 512)).trimStart();
  if (start.startsWith("{")) return "gltf";
  if (isSvgText(start)) return "svg";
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
    case "svg": return readSvg(new TextDecoder().decode(bytes));
    default: throw new ExchangeError("The file is not one of the formats this release imports: OBJ, STL, glTF (.gltf or .glb), .3ds or SVG.");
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
    note: "Objects keep their transforms, links, materials and cameras; one scene unit becomes one meter, and Y is up.",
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

/**
 * What an export holds: the shown objects, or the shown ones among `only`, with the tree they hang in. An
 * object whose parent is left out hangs from the nearest exported object above it, or from the world.
 */
export function gatherExport(scene: Scene, options: { only?: ReadonlySet<string>; generator: string }): ExportScene {
  const materials = new Map(scene.materials.map((material) => [material.id, material]));
  const meshes: ExportMesh[] = [], cameras: ExportCamera[] = [], nodes: ExportNode[] = [];
  const exported = new Map<string, number>();
  for (const { node } of treeOrder(scene)) {
    // Lights stay out: glTF lights fade with distance and Studio lights do not.
    if (!isObject(node) || node.hidden || node.type === "light" || (options.only && !options.only.has(node.id))) continue;
    const above = ancestorsOf(scene, node.id).find((id) => exported.has(id));
    const world = worldMatrix(scene, node.id);
    const transform = matrixTransform(above === undefined ? world : worldMatrix(scene, above).clone().invert().multiply(world), node.transform.rotation);
    let entry: ExportNode = { name: node.name, transform, ...(above === undefined ? {} : { parent: exported.get(above)! }) };
    const own = isGeometry(node) ? renderMesh(node) : undefined;
    const shown = own && isGeometry(node) ? worldMesh(scene, node, own) : undefined;
    // A Multi/Sub-Object material leaves as one part per sub-material: the first is the node's, the others its children.
    let parts: { mesh: PolyMesh; material: Material | undefined }[] = [];
    if (isGeometry(node) && shown) {
      const looks = materialLooks(node.material === undefined ? undefined : materials.get(node.material), materials);
      parts = looks.length === 1 ? [{ mesh: shown, material: looks[0] }]
        : looks.map((look, slot) => ({ mesh: facesWhere(shown, (face) => lookSlot(materialId(shown, face), looks.length) === slot), material: look }))
          .filter((part) => faceCount(part.mesh) > 0);
    }
    const offset = isGeometry(node) && node.offset ? { offset: transformMatrix(node.offset) } : {};
    const partOf = (part: (typeof parts)[number], name: string) => {
      meshes.push({ name, mesh: part.mesh, matrix: geometryMatrix(scene, node.id), color: isGeometry(node) ? node.color : 0, ...(part.material ? { material: part.material } : {}) });
      return meshes.length - 1;
    };
    if (isGeometry(node) && parts.length) {
      entry = { ...entry, mesh: partOf(parts[0]!, node.name), ...offset };
    } else if (node.type === "camera") {
      cameras.push({ name: node.name, fov: num(node.params, "fov"), targetDistance: num(node.params, "target_distance") });
      entry = { ...entry, camera: cameras.length - 1 };
    }
    exported.set(node.id, nodes.length);
    nodes.push(entry);
    const at = nodes.length - 1;
    parts.slice(1).forEach((part, index) => nodes.push({
      name: `${node.name} ${index + 2}`, transform: { position: [0, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1] }, parent: at, mesh: partOf(part, `${node.name} ${index + 2}`), ...offset,
    }));
  }
  return { name: scene.name, meshes, cameras, nodes, aspect: scene.render.width / scene.render.height, generator: options.generator };
}

/** The faces of `mesh` that `keep` names, with their corners' mapping and IDs, without the vertices they leave unused. */
function facesWhere(mesh: PolyMesh, keep: (face: number) => boolean): PolyMesh {
  const starts = [0], vertices: number[] = [], smoothing: number[] = [], ids: number[] = [], uvs: number[] = [];
  for (let face = 0; face < faceCount(mesh); face += 1) {
    if (!keep(face)) continue;
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    vertices.push(...mesh.faceVertices.subarray(start, end));
    starts.push(vertices.length);
    smoothing.push(mesh.smoothing[face]!);
    ids.push(materialId(mesh, face));
    if (mesh.uvs) uvs.push(...mesh.uvs.subarray(start * 2, end * 2));
  }
  return compact({
    positions: mesh.positions, faceStarts: Uint32Array.from(starts), faceVertices: Uint32Array.from(vertices), smoothing: Uint32Array.from(smoothing),
    materialIds: Uint32Array.from(ids), ...(mesh.uvs ? { uvs: Float32Array.from(uvs) } : {}),
  });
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
