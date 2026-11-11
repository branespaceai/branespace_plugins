/**
 * Bitmap images: the picture files bitmap maps show. A scene file carries each image's bytes once, in an
 * IMAG chunk named by the bytes' SHA-256, and maps refer to it by that digest; the bytes are kept as chosen,
 * and only what the screen gets is scaled down. Images are told apart by their own bytes, never by a name.
 */
import { sha256 } from "../files/scene/payload";

/** Image files larger than this are refused; the bytes travel in the scene file. */
export const MAX_IMAGE_BYTES = 128 * 1024 * 1024;
/** Textures are at most this many pixels on a side, which every WebGL2 device can hold. */
export const MAX_TEXTURE_PIXELS = 4096;

export interface MapImage {
  /** The file name it was chosen as, for people. */
  readonly name: string;
  readonly mediaType: ImageType;
  /** Lowercase hex SHA-256 of the bytes, which names its IMAG chunk. */
  readonly sha256: string;
  /** Absent when the scene file did not carry the image; the map then shows none. */
  readonly bytes?: Uint8Array;
}

export const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif", "image/bmp", "image/avif"] as const;
export type ImageType = (typeof IMAGE_TYPES)[number];
export const isImageType = (value: unknown): value is ImageType => typeof value === "string" && (IMAGE_TYPES as readonly string[]).includes(value);

export class ImageError extends Error {}

const startsWith = (bytes: Uint8Array, at: number, text: string) => [...text].every((char, index) => bytes[at + index] === char.charCodeAt(0));

/** The picture format the bytes are in, from their signature, or undefined for anything else. */
export function imageType(bytes: Uint8Array): ImageType | undefined {
  if (bytes[0] === 0x89 && startsWith(bytes, 1, "PNG\r\n\u001a\n")) return "image/png";
  if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return "image/jpeg";
  if (startsWith(bytes, 0, "RIFF") && startsWith(bytes, 8, "WEBP")) return "image/webp";
  if (startsWith(bytes, 0, "GIF87a") || startsWith(bytes, 0, "GIF89a")) return "image/gif";
  if (startsWith(bytes, 0, "BM") && bytes.length > 26) return "image/bmp";
  if (startsWith(bytes, 4, "ftypavi")) return "image/avif";
  return undefined;
}

export const hexDigest = (digest: Uint8Array) => Array.from(digest, (value) => value.toString(16).padStart(2, "0")).join("");

/** Reads a chosen file as an image, refusing what is too large, not a picture, or one this browser cannot draw. */
export async function readImage(name: string, blob: Blob): Promise<MapImage> {
  if (blob.size > MAX_IMAGE_BYTES) throw new ImageError(`The image is larger than ${MAX_IMAGE_BYTES / 1024 / 1024} MiB.`);
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const mediaType = imageType(bytes);
  if (!mediaType) throw new ImageError("It is not a PNG, JPEG, WebP, GIF, BMP or AVIF picture.");
  const image: MapImage = { name: imageName(name), mediaType, sha256: hexDigest(await sha256(bytes)), bytes };
  // A picture that cannot be drawn would only ever show as nothing.
  (await decodeImage(image)).close();
  return image;
}

/** A file name fit to show: no folders, no control characters, at most 120 characters. */
export function imageName(name: string): string {
  const base = name.split(/[\\/]/).pop()!.replace(/[\u0000-\u001f\u007f]/g, "").trim();
  return (base || "image").slice(0, 120);
}

/**
 * The picture, upside down as textures read it and at most MAX_TEXTURE_PIXELS on a side; as `data` its values
 * as stored, without colour management, as levels and directions need.
 */
export async function decodeImage(image: MapImage, maxPixels = MAX_TEXTURE_PIXELS, data = false): Promise<ImageBitmap> {
  if (!image.bytes) throw new ImageError(`${image.name} is missing from the scene file.`);
  if (typeof createImageBitmap !== "function") throw new ImageError("This browser cannot draw pictures here.");
  const blob = new Blob([image.bytes as Uint8Array<ArrayBuffer>], { type: image.mediaType });
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(blob, { imageOrientation: "flipY", premultiplyAlpha: "none", ...(data ? { colorSpaceConversion: "none" as const } : {}) });
  } catch {
    throw new ImageError(`This browser cannot draw ${image.name}.`);
  }
  const scale = Math.min(1, maxPixels / Math.max(bitmap.width, bitmap.height));
  if (scale === 1) return bitmap;
  try {
    // Already upside down, so the smaller copy keeps the orientation as it is.
    return await createImageBitmap(bitmap, { resizeWidth: Math.max(1, Math.round(bitmap.width * scale)), resizeHeight: Math.max(1, Math.round(bitmap.height * scale)), resizeQuality: "high" });
  } finally {
    bitmap.close();
  }
}
