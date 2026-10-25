/** Encode and decode whole .shumbark files: the SCNE scene chunk plus chunks kept for newer releases. */
import type { Compute } from "../compute/client";
import { sceneFromJson, sceneToJson, SceneError, type Scene } from "../document/scene";
import { hasUnknownFlags, readContainer, writeContainer, ContainerError, type ContainerChunk } from "./chunks";
import { FLAG_ANCILLARY, FLAG_COPY_SAFE, PayloadError } from "./payload";

export const SCENE_CHUNK = "SCNE";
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

export async function encodeSceneFile(scene: Scene, preserved: readonly ContainerChunk[], compute: Compute): Promise<Blob> {
  const raw = new TextEncoder().encode(JSON.stringify(sceneToJson(scene)));
  if (raw.byteLength > MAX_SCENE_JSON_BYTES) throw new SceneFileError("The scene is too large to save.");
  const payload = await compute.run("payload.encode", { raw, compress: true });
  const sceneChunk: ContainerChunk = {
    id: SCENE_CHUNK, flags: payload.flags, rawLength: payload.rawLength, sha256: payload.sha256,
    stored: new Blob([payload.stored as Uint8Array<ArrayBuffer>]),
  };
  return writeContainer([sceneChunk, ...preserved]);
}

export async function decodeSceneFile(file: Blob, compute: Compute): Promise<SceneFile> {
  try {
    const container = await readContainer(file);
    const sceneChunks = container.chunks.filter((chunk) => chunk.id === SCENE_CHUNK);
    if (sceneChunks.length !== 1) throw new SceneFileError("The file must contain exactly one scene.");
    const preserved: ContainerChunk[] = [];
    let dropped = 0;
    for (const chunk of container.chunks) {
      if (chunk.id === SCENE_CHUNK) continue;
      if (!(chunk.flags & FLAG_ANCILLARY)) {
        throw new SceneFileError(`The file needs a newer release of Shumbark Studio 3D (it contains ${chunk.id} data).`);
      }
      if (chunk.flags & FLAG_COPY_SAFE) preserved.push(chunk);
      else dropped += 1;
    }
    const sceneChunk = sceneChunks[0]!;
    if (hasUnknownFlags(sceneChunk)) throw new SceneFileError("The scene uses storage features this release cannot read.");
    const stored = new Uint8Array(await sceneChunk.stored.arrayBuffer());
    const raw = await compute.run("payload.decode", {
      stored, flags: sceneChunk.flags, rawLength: sceneChunk.rawLength,
      // The kernel may run in a worker; send a copy so the chunk keeps its own digest.
      sha256: sceneChunk.sha256.slice(), maxRawLength: MAX_SCENE_JSON_BYTES,
    });
    let json: unknown;
    try {
      json = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(raw));
    } catch {
      throw new SceneFileError("The scene data is not valid text.");
    }
    return { scene: sceneFromJson(json), preserved, dropped };
  } catch (error) {
    if (error instanceof SceneFileError) throw error;
    if (error instanceof ContainerError || error instanceof PayloadError || error instanceof SceneError) {
      throw new SceneFileError(error.message);
    }
    throw new SceneFileError(`The file could not be read${error instanceof Error && error.message ? `: ${error.message}` : "."}`);
  }
}

/** A file name ending in .shumbark, derived from the scene name when there is no file yet. */
export function sceneFileName(sceneName: string, current?: string): string {
  if (current && current.toLowerCase().endsWith(SCENE_EXTENSION)) return current;
  // Only a file name has an extension to replace; a scene name such as "Lamp v1.2" keeps its dots.
  const source = current ? current.replace(/\.[^.]*$/, "") : sceneName;
  const base = source.replace(/[\\/:*?"<>|\u0000-\u001f]/g, "").trim() || "scene";
  return `${base.slice(0, 120)}${SCENE_EXTENSION}`;
}
