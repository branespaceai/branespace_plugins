/**
 * High dynamic range pictures of a place (HDRIs) to light by and show behind the objects: Radiance .hdr files,
 * RGBE pixels in rows from the top, run-length encoded or flat, in the usual "-Y height +X width" order. A scene
 * file carries the bytes as it carries bitmaps, in an IMAG chunk named by their SHA-256; renders read them into
 * an environment picture, scaled down by whole steps to at most 2048 pixels across.
 */
import { sha256 } from "../files/scene/payload";
import type { EnvironmentPicture } from "./environment";
import { hexDigest, ImageError, imageName, MAX_IMAGE_BYTES } from "./images";

export const HDR_TYPE = "image/vnd.radiance";
const MAX_WIDTH = 2048;

export interface HdrImage {
  /** The file name it was chosen as, for people. */
  readonly name: string;
  /** Lowercase hex SHA-256 of the bytes, which names its IMAG chunk. */
  readonly sha256: string;
  /** Absent when the scene file did not carry the picture; renders then show none. */
  readonly bytes?: Uint8Array;
}

const signed = (bytes: Uint8Array) => ["#?RADIANCE", "#?RGBE"].some((text) => [...text].every((char, index) => bytes[index] === char.charCodeAt(0)));

/** Reads a chosen file as an HDRI, refusing what is too large or no .hdr picture this release reads. */
export async function readHdr(name: string, blob: Blob): Promise<HdrImage> {
  if (blob.size > MAX_IMAGE_BYTES) throw new ImageError(`The picture is larger than ${MAX_IMAGE_BYTES / 1024 / 1024} MiB.`);
  const bytes = new Uint8Array(await blob.arrayBuffer());
  decodeHdr(bytes);
  return { name: imageName(name), sha256: hexDigest(await sha256(bytes)), bytes };
}

const pictures = new Map<string, EnvironmentPicture>();
/** An HDRI's picture, decoded once per picture while the last few are kept. */
export function hdrPicture(image: HdrImage): EnvironmentPicture | undefined {
  if (!image.bytes) return undefined;
  let picture = pictures.get(image.sha256);
  if (!picture) {
    picture = decodeHdr(image.bytes);
    pictures.set(image.sha256, picture);
    if (pictures.size > 3) pictures.delete(pictures.keys().next().value!);
  }
  return picture;
}

/** An .hdr file's pixels in linear light, scaled down by whole steps to at most 2048 across. */
export function decodeHdr(bytes: Uint8Array): EnvironmentPicture {
  if (!signed(bytes)) throw new ImageError("It is not a Radiance .hdr picture.");
  // The header's lines end at an empty one; the size line follows.
  let at = 0;
  const line = () => {
    const start = at;
    while (at < bytes.length && bytes[at] !== 10) at += 1;
    if (at >= bytes.length) throw new ImageError("The .hdr picture ends inside its header.");
    return String.fromCharCode(...bytes.subarray(start, at++));
  };
  for (let text = line(); text.trim() !== ""; text = line()) {
    if (text.startsWith("FORMAT=") && text.trim() !== "FORMAT=32-bit_rle_rgbe") throw new ImageError("The .hdr picture is not in RGBE colours.");
  }
  const size = /^-Y (\d+) \+X (\d+)\s*$/.exec(line());
  if (!size) throw new ImageError("The .hdr picture's rows are in an order this release does not read.");
  const height = Number(size[1]), width = Number(size[2]);
  if (width < 1 || height < 1 || width > 32768 || height > 32768) throw new ImageError("The .hdr picture's size is out of range.");
  const step = Math.ceil(width / MAX_WIDTH), outWidth = Math.floor(width / step), outHeight = Math.max(1, Math.floor(height / step));
  const data = new Float32Array(outWidth * outHeight * 3), row = new Uint8Array(width * 4), scale = 1 / (step * step);
  for (let y = 0; y < height; y += 1) {
    at = readRow(bytes, at, row, width);
    const outY = Math.floor(y / step);
    if (outY >= outHeight) continue;
    for (let x = 0; x < outWidth * step; x += 1) {
      const exponent = row[x * 4 + 3]!;
      if (exponent === 0) continue;
      const factor = 2 ** (exponent - 136) * scale, out = (outY * outWidth + Math.floor(x / step)) * 3;
      for (let channel = 0; channel < 3; channel += 1) data[out + channel] += (row[x * 4 + channel]! + 0.5) * factor;
    }
  }
  return { width: outWidth, height: outHeight, data };
}

/** One row's RGBE pixels into `row`, from `at`; where the next row starts. */
function readRow(bytes: Uint8Array, at: number, row: Uint8Array, width: number): number {
  const runs = width >= 8 && width < 32768 && bytes[at] === 2 && bytes[at + 1] === 2 && (bytes[at + 2]! << 8 | bytes[at + 3]!) === width;
  if (!runs) {
    if (at + width * 4 > bytes.length) throw new ImageError("The .hdr picture ends early.");
    row.set(bytes.subarray(at, at + width * 4));
    return at + width * 4;
  }
  at += 4;
  // Each channel's row is runs of one byte repeated, or of bytes as they are.
  for (let channel = 0; channel < 4; channel += 1) {
    for (let x = 0; x < width;) {
      if (at >= bytes.length) throw new ImageError("The .hdr picture ends early.");
      let count = bytes[at++]!;
      if (count > 128) {
        count -= 128;
        if (x + count > width) throw new ImageError("The .hdr picture's rows are malformed.");
        for (let index = 0; index < count; index += 1) row[(x + index) * 4 + channel] = bytes[at]!;
        at += 1;
      } else {
        if (count === 0 || x + count > width || at + count > bytes.length) throw new ImageError("The .hdr picture's rows are malformed.");
        for (let index = 0; index < count; index += 1) row[(x + index) * 4 + channel] = bytes[at + index]!;
        at += count;
      }
      x += count;
    }
  }
  return at;
}
