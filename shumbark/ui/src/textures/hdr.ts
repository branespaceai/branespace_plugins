/**
 * High dynamic range pictures of a place (HDRIs) to light by and show behind the objects: Radiance .hdr files,
 * RGBE pixels in rows from the top, run-length encoded or flat, in the usual "-Y height +X width" order. A scene
 * file carries the bytes as it carries bitmaps, in an IMAG chunk named by their SHA-256; renders read them into
 * an environment picture, scaled down by whole steps to at most 2048 pixels across and 1024 down.
 */
import { sha256 } from "../files/scene/payload";
import type { EnvironmentPicture } from "./environment";
import { hexDigest, ImageError, imageName, MAX_IMAGE_BYTES } from "./images";

export const HDR_TYPE = "image/vnd.radiance";
/** The decoded picture is at most this many pixels across and down, an equirectangular picture's two to one. */
const MAX_WIDTH = 2048, MAX_HEIGHT = 1024;
/** The most pixels a file may hold, as every one is read to scale them down. */
const MAX_PIXELS = 8192 * 8192;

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
  const picture = decodeHdr(bytes);
  const image = { name: imageName(name), sha256: hexDigest(await sha256(bytes)), bytes };
  // Renders use the picture just read rather than decoding it again.
  remember(image.sha256, picture);
  return image;
}

const pictures = new Map<string, EnvironmentPicture>();
/** Pictures that did not decode, by digest: renders show none, as for a picture the scene file did not carry. */
const unreadable = new Set<string>();
function remember(digest: string, picture: EnvironmentPicture): void {
  pictures.set(digest, picture);
  if (pictures.size > 3) pictures.delete(pictures.keys().next().value!);
}

/** An HDRI's picture, decoded once per picture while the last few are kept; none when it cannot be read. */
export function hdrPicture(image: HdrImage): EnvironmentPicture | undefined {
  if (!image.bytes || unreadable.has(image.sha256)) return undefined;
  let picture = pictures.get(image.sha256);
  if (!picture) {
    try {
      picture = decodeHdr(image.bytes);
    } catch (error) {
      if (!(error instanceof ImageError)) throw error;
      unreadable.add(image.sha256);
      return undefined;
    }
    remember(image.sha256, picture);
  }
  return picture;
}

/** Whether a scene carries an HDRI that this release cannot read, such as a later release's or a damaged one. */
export const hdrUnreadable = (image: HdrImage): boolean => image.bytes !== undefined && hdrPicture(image) === undefined;

/** An .hdr file's pixels in linear light, scaled down by whole steps to at most 2048 across and 1024 down. */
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
  if (width * height > MAX_PIXELS) throw new ImageError("The .hdr picture has more pixels than this release reads (8192 by 8192).");
  const step = Math.max(Math.ceil(width / MAX_WIDTH), Math.ceil(height / MAX_HEIGHT));
  const outWidth = Math.max(1, Math.floor(width / step)), outHeight = Math.max(1, Math.floor(height / step));
  const data = new Float32Array(outWidth * outHeight * 3), row = new Uint8Array(width * 4), scale = 1 / (step * step);
  for (let y = 0; y < height; y += 1) {
    at = readRow(bytes, at, row, width);
    const outY = Math.floor(y / step);
    if (outY >= outHeight) continue;
    for (let x = 0; x < Math.min(width, outWidth * step); x += 1) {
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
