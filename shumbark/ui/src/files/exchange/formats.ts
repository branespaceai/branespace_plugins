/**
 * Import and export by format. A file's format is told by its first bytes where it has a signature (glTF
 * binary, binary STL, .3ds), else by its name, else by its text. Exports gather the shown objects, or the
 * shown selected ones, with their evaluated meshes, materials and cameras. A shape exports as a mesh once a
 * modifier made one of it, or as its tubes with Renderable on; otherwise it is an empty node of the tree.
 */
import { Matrix4 } from "three";
import { sceneAt } from "../../document/animation";
import { evaluateNode, stackInput } from "../../document/evaluate";
import { lookSlot, materialLooks, type Material } from "../../document/materials";
import { isGeometry, isObject, type GeometryNode, type Modifier, type Transform, type Vec3 } from "../../document/nodes";
import type { Scene } from "../../document/scene";
import { matrixTransform, transformMatrix } from "../../document/transforms";
import { compact } from "../../geometry/mesh/editing";
import { faceCount, materialId, type PolyMesh } from "../../geometry/mesh/polymesh";
import { channelKey, type MorphChannel } from "../../geometry/modifiers/morph";
import { num } from "../../geometry/objects/params";
import { ancestorsOf, geometryMatrix, treeOrder, worldMatrix } from "../../hierarchy/links";
import { skinWeights } from "../../hierarchy/skin";
import { shownMesh } from "../../hierarchy/world";
import { isGlb, readGltf } from "./gltf";
import { gltfText, writeGltf } from "./gltfWrite";
import {
  ExchangeError, type ExportAnimation, type ExportCamera, type ExportMesh, type ExportMorph, type ExportNode, type ExportScene, type ExportSkin, type ImportedModel,
  type UpAxis,
} from "./model";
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
    note: "Objects keep their transforms, links, materials and cameras, how they move over the time segment, their skins and their Morph targets; one scene unit becomes one meter, and Y is up.",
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

/** The most frames an export samples the time segment at; a longer segment is sampled every few frames. */
export const MAX_EXPORT_FRAMES = 10000;

/** A Morph at the top of an object's stack: the mesh it receives and its channels that fit that mesh. */
interface Morphed { readonly entry: Modifier; readonly base: PolyMesh; readonly channels: readonly MorphChannel[] }

/**
 * The Morph glTF can keep as morph targets: one at the top of the stack, on and with channels, of an object no space
 * warp bends after its stack.
 */
function morphOf(node: GeometryNode): Morphed | undefined {
  const entry = node.modifiers.at(-1);
  if (node.type === "particles" || node.warps?.length || entry?.type !== "modifier" || entry.kind !== "morph" || !entry.enabled) return undefined;
  const base = stackInput(node, entry.id);
  const channels = (entry.channels ?? []).filter((channel) => channel.deltas.length === base.positions.length);
  return channels.length ? { entry, base, channels } : undefined;
}

const morphExport = ({ entry, base, channels }: Morphed): ExportMorph => ({
  base, names: channels.map((channel) => channel.name), deltas: channels.map((channel) => channel.deltas),
  weights: channels.map((channel) => num(entry.params, channelKey(channel.slot)) / 100),
});

/**
 * What an export holds: the shown objects, or the shown ones among `only`, with the tree they hang in. An
 * object whose parent is left out hangs from the nearest exported object above it, or from the world. Given the
 * `stored` scene (with its keys), the export also says how the objects move over the time segment, and which
 * meshes their skins bend, for formats that keep animation.
 */
export function gatherExport(scene: Scene, options: { only?: ReadonlySet<string>; generator: string; stored?: Scene }): ExportScene {
  const materials = new Map(scene.materials.map((material) => [material.id, material]));
  const meshes: ExportMesh[] = [], cameras: ExportCamera[] = [], nodes: ExportNode[] = [];
  const exported = new Map<string, number>();
  const placed: Placed[] = [];
  const skinned: { node: GeometryNode; index: number; morph?: Morphed }[] = [];
  for (const { node } of treeOrder(scene)) {
    // Lights stay out: glTF lights fade with distance and Studio lights do not.
    if (!isObject(node) || node.hidden || node.type === "light" || (options.only && !options.only.has(node.id))) continue;
    const above = ancestorsOf(scene, node.id).find((id) => exported.has(id));
    const world = worldMatrix(scene, node.id);
    const transform = matrixTransform(above === undefined ? world : worldMatrix(scene, above).clone().invert().multiply(world), node.transform.rotation);
    let entry: ExportNode = { name: node.name, transform, ...(above === undefined ? {} : { parent: exported.get(above)! }) };
    const shown = isGeometry(node) ? shownMesh(scene, node) : undefined;
    // A Multi/Sub-Object material leaves as one part per sub-material: the first is the node's, the others its children.
    let parts: { mesh: PolyMesh; material: Material | undefined }[] = [];
    if (isGeometry(node) && shown) {
      const looks = materialLooks(node.material === undefined ? undefined : materials.get(node.material), materials);
      parts = looks.length === 1 ? [{ mesh: shown, material: looks[0] }]
        : looks.map((look, slot) => ({ mesh: facesWhere(shown, (face) => lookSlot(materialId(shown, face), looks.length) === slot), material: look }))
          .filter((part) => faceCount(part.mesh) > 0);
    }
    const offset = isGeometry(node) && node.offset ? { offset: transformMatrix(node.offset) } : {};
    // An object split by its Multi/Sub-Object material leaves as the mesh its Morph makes now.
    const morph = isGeometry(node) && parts.length === 1 ? morphOf(node) : undefined;
    const partOf = (part: (typeof parts)[number], name: string, morphed?: Morphed) => {
      meshes.push({ name, mesh: part.mesh, matrix: geometryMatrix(scene, node.id), color: isGeometry(node) ? node.color : 0,
        ...(part.material ? { material: part.material } : {}), ...(morphed ? { morph: morphExport(morphed) } : {}) });
      return meshes.length - 1;
    };
    if (isGeometry(node) && parts.length) {
      entry = { ...entry, mesh: partOf(parts[0]!, node.name, morph), ...offset };
    } else if (node.type === "camera") {
      cameras.push({ name: node.name, fov: num(node.params, "fov"), targetDistance: num(node.params, "target_distance") });
      entry = { ...entry, camera: cameras.length - 1 };
    }
    exported.set(node.id, nodes.length);
    nodes.push(entry);
    const at = nodes.length - 1;
    placed.push({ id: node.id, ...(above === undefined ? {} : { above }), index: at, rotation: transform.rotation,
      ...(morph ? { morph: { modifier: morph.entry.id, slots: morph.channels.map((channel) => channel.slot) } } : {}) });
    // A skin goes as one; an object split by its Multi/Sub-Object material leaves as the mesh its bones bend now.
    if (isGeometry(node) && node.type !== "particles" && node.skin?.bones.length && parts.length === 1) skinned.push({ node, index: at, ...(morph ? { morph } : {}) });
    parts.slice(1).forEach((part, index) => nodes.push({
      name: `${node.name} ${index + 2}`, transform: { position: [0, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1] }, parent: at, mesh: partOf(part, `${node.name} ${index + 2}`), ...offset,
    }));
  }
  const animation = options.stored && exportAnimation(options.stored, placed);
  const skins = options.stored ? exportSkins(scene, skinned, exported) : [];
  return {
    name: scene.name, meshes, cameras, nodes, aspect: scene.render.width / scene.render.height, generator: options.generator,
    ...(animation ? { animation } : {}), ...(skins.length ? { skins } : {}),
  };
}

/** An exported object of the scene: its id, the nearest exported object above it, its node, how it is turned, and its exported Morph's channels. */
interface Placed { readonly id: string; readonly above?: string; readonly index: number; readonly rotation: Vec3; readonly morph?: { readonly modifier: string; readonly slots: readonly number[] } }

const sameTransform = (a: Transform, b: Transform) =>
  (["position", "rotation", "scale"] as const).every((channel) => a[channel].every((value, axis) => Math.abs(value - b[channel][axis]!) <= 1e-6 * Math.max(1, Math.abs(value))));

/**
 * The exported objects' transforms at each frame of the stored scene's time segment (every few frames for one of
 * more than MAX_EXPORT_FRAMES), and the weights of exported Morphs whose amounts are keyed; undefined when nothing moves.
 */
function exportAnimation(stored: Scene, placed: readonly Placed[]): ExportAnimation | undefined {
  if (!stored.nodes.some((node) => isObject(node) && node.animation !== undefined)) return undefined;
  const { fps, start, end } = stored.time;
  const count = end - start + 1;
  if (count < 2) return undefined;
  const stride = Math.ceil(count / MAX_EXPORT_FRAMES);
  const frames = Array.from({ length: Math.ceil(count / stride) }, (_, at) => start + at * stride);
  if (frames.at(-1) !== end) frames.push(end);
  const keyed = placed.map((entry) => {
    const node = entry.morph && stored.nodes.find((item) => item.id === entry.id);
    const tracks = node && isObject(node) ? node.animation?.modifiers?.[entry.morph!.modifier] : undefined;
    return entry.morph?.slots.some((slot) => (tracks?.[channelKey(slot)]?.length ?? 0) > 0) ?? false;
  });
  const series = placed.map((): Transform[] => []), weights = placed.map((): number[] => []);
  for (const frame of frames) {
    const shown = sceneAt(stored, frame);
    placed.forEach((entry, at) => {
      const world = worldMatrix(shown, entry.id);
      const local = entry.above === undefined ? world : worldMatrix(shown, entry.above).clone().invert().multiply(world);
      // Each frame's angles nearest the last frame's, so a turn goes on the way it went.
      series[at]!.push(matrixTransform(local, series[at]!.at(-1)?.rotation ?? entry.rotation));
      if (!keyed[at]) return;
      const node = shown.nodes.find((item) => item.id === entry.id);
      const morph = node && isGeometry(node) ? node.modifiers.find((item) => item.id === entry.morph!.modifier) : undefined;
      for (const slot of entry.morph!.slots) weights[at]!.push(morph?.type === "modifier" ? num(morph.params, channelKey(slot)) / 100 : 0);
    });
  }
  const tracks = placed.flatMap((entry, at) => (series[at]!.some((transform) => !sameTransform(transform, series[at]![0]!)) ? [{ node: entry.index, transforms: series[at]! }] : []));
  const moved = placed.flatMap((entry, at) => (keyed[at] ? [{ node: entry.index, values: Float32Array.from(weights[at]!) }] : []));
  return tracks.length || moved.length ? { times: frames.map((frame) => (frame - start) / fps), tracks, ...(moved.length ? { weights: moved } : {}) } : undefined;
}

/**
 * The skins of `skinned` whose bones are all exported: each mesh as its stack makes it, and per vertex the four
 * bones that move it most (as many as there are when fewer), their shares adding up to 1.
 */
function exportSkins(scene: Scene, skinned: readonly { node: GeometryNode; index: number; morph?: Morphed }[], exported: ReadonlyMap<string, number>): ExportSkin[] {
  return skinned.flatMap(({ node, index, morph }) => {
    const skin = node.skin!;
    const joints = skin.bones.map((bone) => exported.get(bone.node));
    // With morph targets, the mesh before its Morph: viewers morph it, then bend it.
    const mesh = morph?.base ?? evaluateNode(node).mesh;
    if (joints.some((joint) => joint === undefined) || faceCount(mesh) === 0) return [];
    const dense = skinWeights(scene, mesh, skin), count = mesh.positions.length / 3, total = skin.bones.length;
    const bones = new Uint16Array(count * 4), weights = new Float32Array(count * 4);
    for (let vertex = 0; vertex < count; vertex += 1) {
      const share = (bone: number) => dense[vertex * total + bone]!;
      // The four largest shares, largest first; slots of no share stay bone 0, as glTF asks.
      const top: number[] = [];
      for (let bone = 0; bone < total; bone += 1) {
        if (!(share(bone) > 0)) continue;
        let at = top.length;
        while (at > 0 && share(top[at - 1]!) < share(bone)) at -= 1;
        if (at < 4) { top.splice(at, 0, bone); if (top.length > 4) top.pop(); }
      }
      let sum = 0;
      for (const bone of top) sum += share(bone);
      if (sum <= 0) { weights[vertex * 4] = 1; continue; }
      top.forEach((bone, slot) => { bones[vertex * 4 + slot] = bone; weights[vertex * 4 + slot] = share(bone) / sum; });
    }
    return [{ node: index, mesh, bind: new Matrix4().fromArray(skin.bind), joints: joints as number[], binds: skin.bones.map((bone) => new Matrix4().fromArray(bone.bind)), bones, weights }];
  });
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
