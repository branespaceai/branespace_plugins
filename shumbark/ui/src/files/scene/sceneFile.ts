/**
 * Encode and decode whole .shumbark files: the SCNE scene chunk, MESH chunks for editable meshes, IMAG chunks
 * for the pictures bitmap maps show (one per picture, its bytes as chosen, matched by their SHA-256), and
 * chunks kept for newer releases. MESH and IMAG chunks are ancillary and copy-safe, so an older release that
 * cannot show them still keeps them, with what refers to them, when it saves the file again.
 */
import type { Compute } from "../../platform/compute/client";
import { libraryImages } from "../../document/materials";
import { type SceneNode } from "../../document/nodes";
import { NodeError } from "../../document/nodeJson";
import { sceneFromJson, sceneToJson, SceneError, type Scene } from "../../document/scene";
import type { PolyMesh } from "../../geometry/mesh/polymesh";
import { hexDigest, MAX_IMAGE_BYTES } from "../../textures/images";
import { hasUnknownFlags, readContainer, writeContainer, ContainerError, type ContainerChunk } from "./chunks";
import { decodeMeshRecords, encodeMeshRecords, groupMeshRecords, MAX_MESH_CHUNK_BYTES, MESH_CHUNK, MeshDataError } from "./meshes";
import { FLAG_ANCILLARY, FLAG_COPY_SAFE, PayloadError } from "./payload";
import { sha256Portable } from "./sha256";

export const SCENE_CHUNK = "SCNE";
export const IMAGE_CHUNK = "IMAG";
export const SCENE_MEDIA_TYPE = "application/vnd.branespace.shumbark";
export const SCENE_EXTENSION = ".shumbark";
/** The scene JSON alone; meshes and textures will live in their own chunks. */
export const MAX_SCENE_JSON_BYTES = 64 * 1024 * 1024;

export interface SceneFile {
  readonly scene: Scene;
  /** Copy-safe ancillary chunks from a newer release, written back unchanged on save. */
  readonly preserved: readonly ContainerChunk[];
  /** Ancillary chunks that may not be copied after an edit, so the next save drops them. */
  readonly dropped: number;
}

/** Any reason a file cannot be opened, phrased for the person who chose it. */
export class SceneFileError extends Error {}

/** Keys for the scene's distinct meshes, in node order, booleans' operands included; copies that share a mesh share its record. */
function meshKeys(scene: Scene): Map<PolyMesh, string> {
  const keys = new Map<PolyMesh, string>();
  const visit = (node: SceneNode) => {
    if (node.type === "mesh" && !keys.has(node.mesh)) keys.set(node.mesh, `mesh${keys.size + 1}`);
    if (node.type === "boolean") node.operands.forEach(visit);
  };
  scene.nodes.forEach(visit);
  return keys;
}

export async function encodeSceneFile(scene: Scene, preserved: readonly ContainerChunk[], compute: Compute): Promise<Blob> {
  const keys = meshKeys(scene);
  const raw = new TextEncoder().encode(JSON.stringify(sceneToJson(scene, (mesh) => keys.get(mesh)!)));
  if (raw.byteLength > MAX_SCENE_JSON_BYTES) throw new SceneFileError("The scene is too large to save.");
  const chunk = async (id: string, bytes: Uint8Array, flags = 0, compress = true): Promise<ContainerChunk> => {
    const payload = await compute.run("payload.encode", { raw: bytes, compress });
    return { id, flags: payload.flags | flags, rawLength: payload.rawLength, sha256: payload.sha256, stored: new Blob([payload.stored as Uint8Array<ArrayBuffer>]) };
  };
  const chunks = [await chunk(SCENE_CHUNK, raw)];
  for (const group of groupMeshRecords([...keys].map(([mesh, key]) => [key, mesh] as const))) {
    chunks.push(await chunk(MESH_CHUNK, encodeMeshRecords(group), FLAG_ANCILLARY | FLAG_COPY_SAFE));
  }
  // Pictures are compressed already. The kernel may take the bytes it is given, so it gets a copy. An HDRI and light profiles travel as bitmaps do.
  const hdri = scene.environment.hdri?.image;
  const profiles = scene.nodes.flatMap((node) => (node.type === "light" && node.profile?.bytes ? [node.profile] : []));
  const pictures = [...libraryImages(scene.materials), ...(hdri?.bytes ? [hdri] : []), ...profiles].filter((image, index, all) => all.findIndex((other) => other.sha256 === image.sha256) === index);
  for (const image of pictures) chunks.push(await chunk(IMAGE_CHUNK, image.bytes!.slice(), FLAG_ANCILLARY | FLAG_COPY_SAFE, false));
  return writeContainer([...chunks, ...preserved]);
}

const meshDigests = new WeakMap<PolyMesh, Uint8Array>();
const revisions = new WeakMap<Scene, string>();

/**
 * A digest of what the scene is: the SHA-256 of its JSON and of its meshes' bytes, as the JSON only names a mesh.
 * What a change set says it was written against is compared with this.
 */
export function sceneRevision(scene: Scene): string {
  const known = revisions.get(scene);
  if (known) return known;
  const keys = meshKeys(scene);
  const json = new TextEncoder().encode(JSON.stringify(sceneToJson(scene, (mesh) => keys.get(mesh)!)));
  const digests = [...keys.keys()].map((mesh) => {
    let digest = meshDigests.get(mesh);
    if (!digest) { digest = sha256Portable(encodeMeshRecords([["mesh", mesh]])); meshDigests.set(mesh, digest); }
    return digest;
  });
  const all = new Uint8Array(json.byteLength + digests.length * 32);
  all.set(json);
  digests.forEach((digest, index) => all.set(digest, json.byteLength + index * 32));
  const revision = hexDigest(sha256Portable(all));
  revisions.set(scene, revision);
  return revision;
}

export async function decodeSceneFile(file: Blob, compute: Compute): Promise<SceneFile> {
  try {
    const container = await readContainer(file);
    const sceneChunks = container.chunks.filter((chunk) => chunk.id === SCENE_CHUNK);
    if (sceneChunks.length !== 1) throw new SceneFileError("The file must contain exactly one scene.");
    const preserved: ContainerChunk[] = [];
    const meshes = new Map<string, PolyMesh>();
    const images = new Map<string, Uint8Array>();
    let dropped = 0;
    for (const chunk of container.chunks) {
      if (chunk.id === SCENE_CHUNK) continue;
      if (chunk.id === MESH_CHUNK && !hasUnknownFlags(chunk)) {
        decodeMeshRecords(await readPayload(chunk, compute, MAX_MESH_CHUNK_BYTES), meshes);
        continue;
      }
      if (chunk.id === IMAGE_CHUNK && !hasUnknownFlags(chunk)) {
        images.set(hexDigest(chunk.sha256), await readPayload(chunk, compute, MAX_IMAGE_BYTES));
        continue;
      }
      if (!(chunk.flags & FLAG_ANCILLARY)) {
        throw new SceneFileError(`The file needs a newer release of Shumbark Studio 3D (it contains ${chunk.id} data).`);
      }
      if (chunk.flags & FLAG_COPY_SAFE) preserved.push(chunk);
      else dropped += 1;
    }
    const sceneChunk = sceneChunks[0]!;
    if (hasUnknownFlags(sceneChunk)) throw new SceneFileError("The scene uses storage features this release cannot read.");
    const raw = await readPayload(sceneChunk, compute, MAX_SCENE_JSON_BYTES);
    let json: unknown;
    try {
      json = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(raw));
    } catch {
      throw new SceneFileError("The scene data is not valid text.");
    }
    return { scene: sceneFromJson(json, meshes, images), preserved, dropped };
  } catch (error) {
    if (error instanceof SceneFileError) throw error;
    if (error instanceof ContainerError || error instanceof PayloadError || error instanceof SceneError || error instanceof MeshDataError || error instanceof NodeError) {
      throw new SceneFileError(error.message);
    }
    throw new SceneFileError(`The file could not be read${error instanceof Error && error.message ? `: ${error.message}` : "."}`);
  }
}

async function readPayload(chunk: ContainerChunk, compute: Compute, maxRawLength: number): Promise<Uint8Array> {
  const stored = new Uint8Array(await chunk.stored.arrayBuffer());
  return compute.run("payload.decode", {
    stored, flags: chunk.flags, rawLength: chunk.rawLength,
    // The kernel may run in a worker; send a copy so the chunk keeps its own digest.
    sha256: chunk.sha256.slice(), maxRawLength,
  });
}

/** A file name ending in .shumbark, derived from the scene name when there is no file yet. */
export function sceneFileName(sceneName: string, current?: string): string {
  if (current && current.toLowerCase().endsWith(SCENE_EXTENSION)) return current;
  // Only a file name has an extension to replace; a scene name such as "Lamp v1.2" keeps its dots.
  const source = current ? current.replace(/\.[^.]*$/, "") : sceneName;
  const base = source.replace(/[\\/:*?"<>|\u0000-\u001f]/g, "").trim() || "scene";
  return `${base.slice(0, 120)}${SCENE_EXTENSION}`;
}
