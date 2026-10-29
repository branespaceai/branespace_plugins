/**
 * The .shumbark container: a 32-byte header followed by chunks, little-endian, payloads 8-byte aligned.
 *
 *   header  magic "SHUMBARK" (8) | major u16 | minor u16 | flags u32 (0) | chunk count u32 | reserved (12)
 *   chunk   id (4 ASCII A-Z0-9) | flags u32 | stored length u64 | raw length u64 | SHA-256 of raw (32)
 *           then the stored bytes, zero-padded to the next multiple of 8.
 *
 * Chunk flags: FLAG_DEFLATE marks a deflated payload; FLAG_ANCILLARY lets a reader that does not
 * know the id ignore it (otherwise it must refuse the file); FLAG_COPY_SAFE lets such a reader keep
 * it unchanged when the scene is edited (otherwise it is dropped on save). Stored bytes stay Blob
 * slices, so reading and rewriting a large chunk never copies it whole.
 */
import { KNOWN_FLAGS } from "./payload";

export const MAGIC = "SHUMBARK";
export const FORMAT_MAJOR = 1;
export const FORMAT_MINOR = 0;
export const HEADER_BYTES = 32;
export const CHUNK_HEADER_BYTES = 56;
export const MAX_CHUNKS = 4096;
const CHUNK_ID = /^[A-Z0-9]{4}$/;

export interface ContainerChunk {
  readonly id: string;
  readonly flags: number;
  readonly rawLength: number;
  readonly sha256: Uint8Array;
  readonly stored: Blob;
}

export interface Container {
  readonly major: number;
  readonly minor: number;
  readonly chunks: readonly ContainerChunk[];
}

export class ContainerError extends Error {}

const padding = (length: number) => (8 - (length % 8)) % 8;

export function writeContainer(chunks: readonly ContainerChunk[], minor = FORMAT_MINOR): Blob {
  if (chunks.length > MAX_CHUNKS) throw new ContainerError("The scene has too many chunks.");
  const header = new Uint8Array(HEADER_BYTES);
  const view = new DataView(header.buffer);
  header.set(new TextEncoder().encode(MAGIC), 0);
  view.setUint16(8, FORMAT_MAJOR, true);
  view.setUint16(10, minor, true);
  view.setUint32(16, chunks.length, true);
  const parts: BlobPart[] = [header];
  for (const chunk of chunks) {
    if (!CHUNK_ID.test(chunk.id)) throw new ContainerError(`Invalid chunk id ${JSON.stringify(chunk.id)}.`);
    if (chunk.sha256.byteLength !== 32) throw new ContainerError("A chunk digest must be 32 bytes.");
    const head = new Uint8Array(CHUNK_HEADER_BYTES);
    const fields = new DataView(head.buffer);
    head.set(new TextEncoder().encode(chunk.id), 0);
    fields.setUint32(4, chunk.flags >>> 0, true);
    fields.setBigUint64(8, BigInt(chunk.stored.size), true);
    fields.setBigUint64(16, BigInt(chunk.rawLength), true);
    head.set(chunk.sha256, 24);
    parts.push(head, chunk.stored, new Uint8Array(padding(chunk.stored.size)));
  }
  return new Blob(parts, { type: "application/octet-stream" });
}

export async function readContainer(file: Blob): Promise<Container> {
  if (file.size < HEADER_BYTES) throw new ContainerError("This is not a Shumbark scene file (it is too short).");
  const header = new Uint8Array(await file.slice(0, HEADER_BYTES).arrayBuffer());
  const view = new DataView(header.buffer);
  if (new TextDecoder().decode(header.subarray(0, 8)) !== MAGIC) throw new ContainerError("This is not a Shumbark scene file.");
  const major = view.getUint16(8, true);
  const minor = view.getUint16(10, true);
  if (major !== FORMAT_MAJOR) throw new ContainerError(`This file uses scene format ${major}, which this release cannot read.`);
  if (view.getUint32(12, true) !== 0) throw new ContainerError("This file uses header features this release cannot read.");
  const count = view.getUint32(16, true);
  if (count > MAX_CHUNKS) throw new ContainerError("This file declares too many chunks.");
  const chunks: ContainerChunk[] = [];
  let offset = HEADER_BYTES;
  for (let index = 0; index < count; index += 1) {
    if (offset + CHUNK_HEADER_BYTES > file.size) throw new ContainerError("The file ends inside a chunk header.");
    const head = new Uint8Array(await file.slice(offset, offset + CHUNK_HEADER_BYTES).arrayBuffer());
    const fields = new DataView(head.buffer);
    const id = String.fromCharCode(...head.subarray(0, 4));
    if (!CHUNK_ID.test(id)) throw new ContainerError("The file contains a malformed chunk id.");
    const flags = fields.getUint32(4, true);
    const storedLength = safeLength(fields.getBigUint64(8, true));
    const rawLength = safeLength(fields.getBigUint64(16, true));
    const start = offset + CHUNK_HEADER_BYTES;
    const end = start + storedLength;
    if (end > file.size) throw new ContainerError(`The file ends inside chunk ${id}.`);
    chunks.push({ id, flags, rawLength, sha256: head.slice(24, 56), stored: file.slice(start, end) });
    offset = end + padding(storedLength);
  }
  if (offset !== file.size) throw new ContainerError("The file has unexpected data after its last chunk.");
  return { major, minor, chunks };
}

/** True when the chunk's flags contain bits this release does not define. */
export function hasUnknownFlags(chunk: Pick<ContainerChunk, "flags">): boolean {
  return (chunk.flags & ~KNOWN_FLAGS) !== 0;
}

function safeLength(value: bigint): number {
  if (value > BigInt(Number.MAX_SAFE_INTEGER)) throw new ContainerError("The file declares an impossible chunk length.");
  return Number(value);
}
