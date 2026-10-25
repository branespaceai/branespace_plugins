/** Chunk payload codec: optional deflate plus a SHA-256 over the raw bytes. Runs in the compute worker or in-thread. */
import { sha256Portable } from "./sha256";

/** Chunk flag bits (see chunks.ts for the container layout). */
export const FLAG_DEFLATE = 1;
export const FLAG_ANCILLARY = 2;
export const FLAG_COPY_SAFE = 4;
export const KNOWN_FLAGS = FLAG_DEFLATE | FLAG_ANCILLARY | FLAG_COPY_SAFE;
/** Payloads below this size are stored uncompressed: deflate cannot pay for itself. */
export const COMPRESSION_THRESHOLD = 512;

export interface EncodedPayload {
  readonly stored: Uint8Array;
  readonly flags: number;
  readonly rawLength: number;
  readonly sha256: Uint8Array;
}

export class PayloadError extends Error {}

/** WebCrypto where it exists; the portable code in workers that are not secure contexts. */
export async function sha256(bytes: Uint8Array): Promise<Uint8Array> {
  const subtle = globalThis.crypto?.subtle;
  if (!subtle) return sha256Portable(bytes);
  return new Uint8Array(await subtle.digest("SHA-256", bytes as Uint8Array<ArrayBuffer>));
}

/** Encode raw bytes; compression is kept only when it makes the payload smaller. */
export async function encodePayload(raw: Uint8Array, compress: boolean): Promise<EncodedPayload> {
  const digest = await sha256(raw);
  if (compress && raw.byteLength >= COMPRESSION_THRESHOLD) {
    const deflated = await pipe(raw, new CompressionStream("deflate"), Number.MAX_SAFE_INTEGER);
    if (deflated.byteLength < raw.byteLength) return { stored: deflated, flags: FLAG_DEFLATE, rawLength: raw.byteLength, sha256: digest };
  }
  return { stored: raw, flags: 0, rawLength: raw.byteLength, sha256: digest };
}

/** Decode a stored payload, refusing anything that does not reproduce the declared length and digest. */
export async function decodePayload(stored: Uint8Array, flags: number, rawLength: number, expected: Uint8Array, maxRawLength: number): Promise<Uint8Array> {
  if (!Number.isSafeInteger(rawLength) || rawLength < 0 || rawLength > maxRawLength) throw new PayloadError("The chunk is larger than this release can read.");
  if (expected.byteLength !== 32) throw new PayloadError("The chunk digest is malformed.");
  let raw: Uint8Array;
  if (flags & FLAG_DEFLATE) {
    raw = await pipe(stored, new DecompressionStream("deflate"), rawLength);
  } else {
    raw = stored;
  }
  if (raw.byteLength !== rawLength) throw new PayloadError("The chunk length does not match its header.");
  const actual = await sha256(raw);
  if (!actual.every((value, index) => value === expected[index])) throw new PayloadError("The chunk failed its integrity check.");
  return raw;
}

/** Stream bytes through a transform, stopping as soon as the output exceeds `limit` (a decompression guard). */
async function pipe(bytes: Uint8Array, transform: ReadableWritablePair<Uint8Array, BufferSource>, limit: number): Promise<Uint8Array> {
  const source = new ReadableStream<BufferSource>({ start(controller) { controller.enqueue(bytes as Uint8Array<ArrayBuffer>); controller.close(); } });
  const reader = source.pipeThrough(transform).getReader();
  const parts: Uint8Array[] = [];
  let total = 0;
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > limit) throw new PayloadError("The chunk expands beyond its declared length.");
      parts.push(value);
    }
  } catch (error) {
    await reader.cancel().catch(() => undefined);
    if (error instanceof PayloadError) throw error;
    throw new PayloadError("The chunk could not be decompressed.");
  }
  const output = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) { output.set(part, offset); offset += part.byteLength; }
  return output;
}
