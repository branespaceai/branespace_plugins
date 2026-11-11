/**
 * Textures for materials' maps, made once per map and look and shared by every object that wears them. Each
 * renderer keeps its own. Procedural maps bake at once; a bitmap's texture exists once its picture has
 * decoded, so a texture never changes size, and `onReady` says when one arrives. Colour channels (Diffuse
 * Color, Self-Illumination) hold sRGB colours, blended over the material's own colour below full amount.
 * Channels that read levels hold one level a pixel in all three channels, as the material's parameter blended
 * with the map below full amount: Glossiness as roughness, which three.js reads from green, Metalness (blue),
 * Opacity (green) and Bump. A Normal map holds its picture's values as they are.
 */
import { DataTexture, LinearMipmapLinearFilter, NoColorSpace, RepeatWrapping, SRGBColorSpace, Texture } from "three";
import { MAP_AMOUNTS, type Material } from "../document/materials";
import { bool, hex, num, text } from "../geometry/objects/params";
import { decodeImage } from "./images";
import type { MapSlot, MaterialMap, MonoChannel } from "./maps";
import { bakeMap, levelOf, type Levels } from "./procedural";

interface Look {
  readonly map: MaterialMap;
  /** sRGB colours, one level a point, or data kept as it is (a Normal map's directions). */
  readonly kind: "color" | "levels" | "data";
  /** A colour channel's own colour and how much of the map covers it, below full amount only. */
  readonly over?: { readonly color: number; readonly amount: number };
  readonly levels?: Levels;
}

interface Entry {
  texture?: Texture;
  /** Set while a bitmap decodes. */
  pending?: Promise<void>;
}

/** What a material's channel shows, or undefined when it has no map there. */
function lookOf(material: Material, slot: MapSlot): Look | undefined {
  const map = material.maps?.[slot];
  if (!map) return undefined;
  const { params } = material;
  const amount = num(params, MAP_AMOUNTS[slot].key) / 100;
  const color = (under: number): Look => (amount < 1 ? { map, kind: "color", over: { color: under, amount } } : { map, kind: "color" });
  switch (slot) {
    case "diffuse": return color(hex(params, "diffuse"));
    // Below full amount the map's glow is blended over the one the diffuse colour gives at the Self-Illumination.
    case "self_illumination": return color(dimmed(hex(params, "diffuse"), num(params, "self_illumination") / 100));
    case "normal": return { map, kind: "data" };
    default: return {
      map, kind: "levels", levels: {
        ...(map.type === "bitmap" ? { mono: text(map.params, "mono") as MonoChannel, invert: bool(map.params, "invert") } : {}),
        // An Opacity map cuts the surface away where its level is under half, so below full amount it blends over opaque.
        ...(amount < 1 && slot !== "bump" ? { blend: { from: slot === "opacity" ? 1 : num(params, slot) / 100, amount } } : {}),
        ...(slot === "glossiness" ? { rough: true } : {}),
      },
    };
  }
}

const dimmed = (color: number, share: number) => [16, 8, 0].reduce((total, shift) => total | (Math.round(((color >> shift) & 255) * share) << shift), 0);
const keyOf = (look: Look) => JSON.stringify([look.map.type, look.map.params, look.map.image?.sha256 ?? null, look.kind, look.over ?? null, look.levels ?? null]);

export class MapTextures {
  readonly #entries = new Map<string, Entry>();
  #disposed = false;

  /** `size` is a procedural map's pixels a side; `onReady` runs when a bitmap's texture has arrived. */
  constructor(private readonly options: { readonly size: number; readonly anisotropy?: number; readonly onReady?: () => void }) {}

  /** Names what a material's channel shows; equal keys share one texture. */
  key(material: Material, slot: MapSlot): string | undefined {
    const look = lookOf(material, slot);
    return look ? keyOf(look) : undefined;
  }

  /** The texture for a material's channel; undefined without a map there, or while its picture decodes. */
  channel(material: Material, slot: MapSlot): Texture | undefined {
    const look = lookOf(material, slot);
    if (!look) return undefined;
    const key = keyOf(look);
    let entry = this.#entries.get(key);
    if (!entry) {
      entry = {};
      this.#entries.set(key, entry);
      this.#make(key, entry, look);
    }
    return entry.texture;
  }

  /** Waits until every picture asked for so far has decoded or failed. */
  async ready(): Promise<void> {
    await Promise.all([...this.#entries.values()].map((entry) => entry.pending));
  }

  /** Disposes the textures no key in `keys` names. */
  keep(keys: ReadonlySet<string>): void {
    for (const [key, entry] of this.#entries) {
      if (keys.has(key)) continue;
      entry.texture?.dispose();
      this.#entries.delete(key);
    }
  }

  dispose(): void {
    this.#disposed = true;
    this.keep(new Set());
  }

  #make(key: string, entry: Entry, look: Look): void {
    const { map } = look;
    if (map.type !== "bitmap") {
      const size = this.options.size;
      const data = new Uint8Array(bakeMap(map, { size, ...(look.levels ? { levels: look.levels } : {}), ...(look.over ? { over: look.over } : {}) }).buffer);
      entry.texture = this.#finish(new DataTexture(data, size, size), look);
      return;
    }
    const image = map.image;
    if (!image?.bytes) return;
    entry.pending = (async () => {
      try {
        // Levels and directions are data: the picture's values as stored, without colour management.
        const bitmap = await decodeImage(image, undefined, look.kind !== "color");
        const source = look.levels || look.over ? paint(bitmap, look) : bitmap;
        if (source !== bitmap) bitmap.close();
        // Kept only while this very entry is still wanted.
        if (this.#disposed || this.#entries.get(key) !== entry) {
          if (source instanceof ImageBitmap) source.close();
          return;
        }
        const texture = new Texture(source);
        // Decoded pictures are upside down already, as textures read them.
        texture.flipY = false;
        entry.texture = this.#finish(texture, look);
        this.options.onReady?.();
      } catch {
        // A picture this browser cannot draw shows nothing; the Material Editor names it.
      } finally {
        entry.pending = undefined;
      }
    })();
  }

  #finish(texture: Texture, look: Look): Texture {
    texture.wrapS = texture.wrapT = RepeatWrapping;
    texture.repeat.set(num(look.map.params, "u_tile"), num(look.map.params, "v_tile"));
    texture.minFilter = LinearMipmapLinearFilter;
    texture.generateMipmaps = true;
    texture.anisotropy = this.options.anisotropy ?? 4;
    texture.colorSpace = look.kind === "color" ? SRGBColorSpace : NoColorSpace;
    texture.needsUpdate = true;
    return texture;
  }
}

/** A picture drawn over a colour by the map's amount, or as its levels. */
function paint(bitmap: ImageBitmap, look: Look): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  const levels = look.levels;
  const context = canvas.getContext("2d", { willReadFrequently: levels !== undefined });
  if (!context) throw new Error("No 2D canvas.");
  if (look.over) {
    context.fillStyle = `#${look.over.color.toString(16).padStart(6, "0")}`;
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.globalAlpha = look.over.amount;
  }
  context.drawImage(bitmap, 0, 0);
  if (levels) {
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
    const data = pixels.data;
    for (let at = 0; at < data.length; at += 4) {
      data[at] = data[at + 1] = data[at + 2] = levelOf(data[at]!, data[at + 1]!, data[at + 2]!, data[at + 3]!, levels);
      data[at + 3] = 255;
    }
    context.putImageData(pixels, 0, 0);
  }
  return canvas;
}

