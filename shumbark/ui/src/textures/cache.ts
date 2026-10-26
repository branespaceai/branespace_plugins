/**
 * Textures for materials' maps, made once per map and look and shared by every object that wears them. Each
 * renderer keeps its own. Procedural maps bake at once; a bitmap's texture exists once its picture has
 * decoded, so a texture never changes size, and `onReady` says when one arrives. A Diffuse Color map below
 * full amount is blended over the diffuse colour as it is made; Bump maps hold brightness.
 */
import { DataTexture, LinearMipmapLinearFilter, NoColorSpace, RepeatWrapping, SRGBColorSpace, Texture } from "three";
import { MAP_AMOUNTS, type Material } from "../document/materials";
import { hex, num } from "../geometry/objects/params";
import { decodeImage } from "./images";
import type { MapSlot, MaterialMap } from "./maps";
import { bakeMap } from "./procedural";

interface Look {
  readonly map: MaterialMap;
  readonly height: boolean;
  /** The diffuse colour and how much of the map covers it, below full amount only. */
  readonly over?: { readonly color: number; readonly amount: number };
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
  if (slot === "bump") return { map, height: true };
  const amount = num(material.params, MAP_AMOUNTS.diffuse.key) / 100;
  return amount >= 1 ? { map, height: false } : { map, height: false, over: { color: hex(material.params, "diffuse"), amount } };
}

const keyOf = (look: Look) => JSON.stringify([look.map.type, look.map.params, look.map.image?.sha256 ?? null, look.height, look.over ?? null]);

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
      const data = new Uint8Array(bakeMap(map, { size, height: look.height, ...(look.over ? { over: look.over } : {}) }).buffer);
      entry.texture = this.#finish(new DataTexture(data, size, size), look);
      return;
    }
    const image = map.image;
    if (!image?.bytes) return;
    entry.pending = (async () => {
      try {
        const bitmap = await decodeImage(image);
        const source = look.height || look.over ? paint(bitmap, look) : bitmap;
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
    texture.colorSpace = look.height ? NoColorSpace : SRGBColorSpace;
    texture.needsUpdate = true;
    return texture;
  }
}

/** A picture drawn over the diffuse colour by the map's amount, or as its brightness for bumps. */
function paint(bitmap: ImageBitmap, look: Look): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  const context = canvas.getContext("2d", { willReadFrequently: look.height });
  if (!context) throw new Error("No 2D canvas.");
  if (look.over) {
    context.fillStyle = `#${look.over.color.toString(16).padStart(6, "0")}`;
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.globalAlpha = look.over.amount;
  }
  context.drawImage(bitmap, 0, 0);
  if (look.height) {
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
    const data = pixels.data;
    for (let at = 0; at < data.length; at += 4) {
      const light = 0.2126 * data[at]! + 0.7152 * data[at + 1]! + 0.0722 * data[at + 2]!;
      data[at] = data[at + 1] = data[at + 2] = light;
    }
    context.putImageData(pixels, 0, 0);
  }
  return canvas;
}

