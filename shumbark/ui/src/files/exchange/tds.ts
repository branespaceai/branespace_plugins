/**
 * Binary .3ds files: chunks of a 16-bit id and a 32-bit length. Read are the named objects (triangle meshes
 * with smoothing groups and their local frames, omni and spot lights, cameras) and the materials' colours,
 * shininess, transparency and self-illumination. Vertices are stored in world space; an object's local
 * frame becomes its transform. Z is up. Each object keeps the material most of its faces use; texture maps
 * and the keyframer's animation and hierarchy are left out.
 */
import { Matrix4, Vector3 } from "three";
import type { ParamValues } from "../../geometry/objects/params";
import { ExchangeError, MeshAssembler, type ImportedMaterial, type ImportedModel, type ImportedObject } from "./model";

const MAIN = 0x4d4d, EDITOR = 0x3d3d, OBJECT = 0x4000, MESH = 0x4100, POINTS = 0x4110, FACES = 0x4120, FACE_MATERIAL = 0x4130;
const SMOOTHING = 0x4150, FRAME = 0x4160, LIGHT = 0x4600, SPOT = 0x4610, LIGHT_OFF = 0x4620, LIGHT_MULTIPLIER = 0x465b, CAMERA = 0x4700;
const MATERIAL = 0xafff, MATERIAL_NAME = 0xa000, DIFFUSE = 0xa020, SHININESS = 0xa040, SHINE_STRENGTH = 0xa041, TRANSPARENCY = 0xa050;
const SELF_ILLUMINATION = 0xa084, TEXTURE_MAP = 0xa200;
const COLOR_FLOAT = 0x0010, COLOR_24 = 0x0011, LINEAR_24 = 0x0012, LINEAR_FLOAT = 0x0013, PERCENT_INT = 0x0030, PERCENT_FLOAT = 0x0031;
const MAX_DEPTH = 32;

interface Chunk { readonly id: number; readonly start: number; readonly end: number; readonly data: number }

/** Whether the bytes start like a .3ds file: a main chunk no longer than the file. */
export function is3ds(bytes: Uint8Array): boolean {
  if (bytes.length < 6) return false;
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  return view.getUint16(0, true) === MAIN && view.getUint32(2, true) >= 6 && view.getUint32(2, true) <= bytes.length;
}

export function read3ds(bytes: Uint8Array, fallbackName: string): ImportedModel {
  if (!is3ds(bytes)) throw new ExchangeError("The file is not a .3ds file.");
  return new TdsReader(new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)).read(fallbackName);
}

class TdsReader {
  readonly #objects: ImportedObject[] = [];
  readonly #materials: ImportedMaterial[] = [];
  readonly #materialIndex = new Map<string, number>();
  readonly #notes = new Set<string>();
  #mixed = 0;

  constructor(private readonly view: DataView) {}

  read(fallbackName: string): ImportedModel {
    const main = this.#chunks(0, this.view.getUint32(2, true), 0)[0]!;
    for (const editor of this.#chunks(main.data, main.end, 1)) {
      if (editor.id !== EDITOR) continue;
      // Materials first, so objects can find theirs by name wherever they come in the file.
      for (const chunk of this.#chunks(editor.data, editor.end, 2)) if (chunk.id === MATERIAL) this.#material(chunk);
      for (const chunk of this.#chunks(editor.data, editor.end, 2)) if (chunk.id === OBJECT) this.#object(chunk, fallbackName);
    }
    if (this.#mixed > 0) this.#notes.add(`${this.#mixed} object${this.#mixed === 1 ? " uses" : "s use"} several materials; each keeps the one most of its faces use.`);
    if (this.#objects.length === 0) throw new ExchangeError("The file has no objects to import.");
    return { format: ".3ds", objects: this.#objects, materials: this.#materials, up: "z", notes: [...this.#notes] };
  }

  #chunks(start: number, end: number, depth: number): Chunk[] {
    if (depth > MAX_DEPTH) throw new ExchangeError("The file's chunks are nested too deeply.");
    const out: Chunk[] = [];
    for (let at = start; at + 6 <= end;) {
      const id = this.view.getUint16(at, true), length = this.view.getUint32(at + 2, true);
      if (length < 6 || at + length > end) throw new ExchangeError("The file is cut short or damaged.");
      out.push({ id, start: at, end: at + length, data: at + 6 });
      at += length;
    }
    return out;
  }

  /** A zero-terminated name and where the data after it starts. */
  #name(at: number, end: number): { name: string; next: number } {
    let stop = at;
    while (stop < end && this.view.getUint8(stop) !== 0) stop += 1;
    if (stop >= end) throw new ExchangeError("A name runs past the end of its chunk.");
    const name = new TextDecoder("latin1").decode(new Uint8Array(this.view.buffer, this.view.byteOffset + at, stop - at));
    return { name, next: stop + 1 };
  }

  #floats(at: number, count: number, end: number): number[] {
    if (at + count * 4 > end) throw new ExchangeError("A chunk is shorter than its data.");
    return Array.from({ length: count }, (_, index) => {
      const value = this.view.getFloat32(at + index * 4, true);
      if (!Number.isFinite(value)) throw new ExchangeError("A value in the file is not a number.");
      return value;
    });
  }

  #object(chunk: Chunk, fallbackName: string): void {
    const { name, next } = this.#name(chunk.data, chunk.end);
    const label = name || fallbackName;
    for (const part of this.#chunks(next, chunk.end, 3)) {
      if (part.id === MESH) this.#mesh(part, label);
      else if (part.id === LIGHT) this.#light(part, label);
      else if (part.id === CAMERA) this.#camera(part, label);
    }
  }

  #mesh(chunk: Chunk, name: string): void {
    let points: number[] = [];
    let faces: number[] = [];
    let smoothing: number[] = [];
    const usage = new Map<string, number>();
    let frame: Matrix4 | undefined;
    for (const part of this.#chunks(chunk.data, chunk.end, 4)) {
      if (part.id === POINTS) {
        const count = this.#u16(part.data, part.end);
        points = this.#floats(part.data + 2, count * 3, part.end);
      } else if (part.id === FACES) {
        const count = this.#u16(part.data, part.end);
        if (part.data + 2 + count * 8 > part.end) throw new ExchangeError(`The faces of ${name} are cut short.`);
        faces = Array.from({ length: count * 3 }, (_, index) => this.view.getUint16(part.data + 2 + Math.floor(index / 3) * 8 + (index % 3) * 2, true));
        // Material groups and smoothing groups follow the face list inside the same chunk.
        for (const sub of this.#chunks(part.data + 2 + count * 8, part.end, 5)) {
          if (sub.id === FACE_MATERIAL) {
            const { name: material, next } = this.#name(sub.data, sub.end);
            usage.set(material, (usage.get(material) ?? 0) + this.#u16(next, sub.end));
          } else if (sub.id === SMOOTHING) {
            if (sub.data + count * 4 > sub.end) throw new ExchangeError(`The smoothing groups of ${name} are cut short.`);
            smoothing = Array.from({ length: count }, (_, index) => this.view.getUint32(sub.data + index * 4, true));
          }
        }
      } else if (part.id === FRAME) {
        // Three axes and an origin: the object's local frame in world space.
        const values = this.#floats(part.data, 12, part.end);
        frame = new Matrix4().set(values[0]!, values[3]!, values[6]!, values[9]!, values[1]!, values[4]!, values[7]!, values[10]!,
          values[2]!, values[5]!, values[8]!, values[11]!, 0, 0, 0, 1);
      }
    }
    const vertices = points.length / 3;
    if (vertices === 0 || faces.length === 0) return;
    // Vertices are in world space; the local frame takes them into the object's own, when it can be inverted.
    const toLocal = frame && Math.abs(frame.determinant()) > 1e-12 ? frame.clone().invert() : undefined;
    const mesh = new MeshAssembler(name);
    const point = new Vector3();
    for (let vertex = 0; vertex < vertices; vertex += 1) {
      point.fromArray(points, vertex * 3);
      if (toLocal) point.applyMatrix4(toLocal);
      mesh.vertex(point.x, point.y, point.z);
    }
    for (let face = 0; face < faces.length / 3; face += 1) {
      const corners = faces.slice(face * 3, face * 3 + 3);
      if (corners.some((vertex) => vertex >= vertices)) throw new ExchangeError(`A face of ${name} refers to a vertex it does not have.`);
      mesh.face(corners, 3, smoothing[face] ?? 0);
    }
    if (mesh.faces === 0) return;
    if (usage.size > 1) this.#mixed += 1;
    const main = [...usage].sort((a, b) => b[1] - a[1])[0]?.[0];
    const material = main === undefined ? undefined : this.#materialNamed(main);
    this.#objects.push({ kind: "mesh", name, mesh: mesh.build(), ...(toLocal ? { matrix: frame! } : {}), ...(material === undefined ? {} : { material }) });
  }

  #light(chunk: Chunk, name: string): void {
    const [x, y, z] = this.#floats(chunk.data, 3, chunk.end) as [number, number, number];
    const params: Record<string, number | string | boolean> = { on: true };
    let target: Vector3 | undefined;
    for (const part of this.#chunks(chunk.data + 12, chunk.end, 4)) {
      const color = this.#color(part);
      if (color) params.color = color;
      else if (part.id === SPOT) {
        const [tx, ty, tz, hotspot, falloff] = this.#floats(part.data, 5, part.end) as [number, number, number, number, number];
        target = new Vector3(tx, ty, tz);
        Object.assign(params, { hotspot, falloff });
      } else if (part.id === LIGHT_OFF) params.on = false;
      else if (part.id === LIGHT_MULTIPLIER) params.multiplier = this.#floats(part.data, 1, part.end)[0]!;
    }
    const position = new Vector3(x, y, z);
    this.#objects.push({ kind: "light", name, light: target ? "spot" : "omni", params, matrix: aim(position, target) });
  }

  #camera(chunk: Chunk, name: string): void {
    const [x, y, z, tx, ty, tz, bank, lens] = this.#floats(chunk.data, 8, chunk.end) as [number, number, number, number, number, number, number, number];
    const position = new Vector3(x, y, z), target = new Vector3(tx, ty, tz);
    const distance = position.distanceTo(target);
    // A lens in millimetres on 36 mm wide film gives the horizontal field of view.
    const fov = lens > 0 ? (2 * Math.atan(18 / lens) * 180) / Math.PI : 45;
    this.#objects.push({ kind: "camera", name, params: { fov, ...(distance > 0 ? { target_distance: distance } : {}) }, matrix: aim(position, target, bank) });
  }

  #material(chunk: Chunk): void {
    let name = "";
    const params: Record<string, number | string> = {};
    for (const part of this.#chunks(chunk.data, chunk.end, 3)) {
      if (part.id === MATERIAL_NAME) name = this.#name(part.data, part.end).name;
      else if (part.id === DIFFUSE) {
        const color = this.#chunks(part.data, part.end, 4).map((sub) => this.#color(sub)).find((value) => value !== undefined);
        if (color) params.diffuse = color;
      } else if (part.id === SHININESS) this.#percent(part, (value) => { params.glossiness = value; });
      else if (part.id === SHINE_STRENGTH) this.#percent(part, (value) => { params.specular_level = value; });
      else if (part.id === TRANSPARENCY) this.#percent(part, (value) => { params.opacity = 100 - value; });
      else if (part.id === SELF_ILLUMINATION) this.#percent(part, (value) => { params.self_illumination = value; });
      else if (part.id === TEXTURE_MAP) this.#notes.add("Texture maps were left out; materials keep their colours.");
    }
    if (!this.#materialIndex.has(name)) {
      this.#materialIndex.set(name, this.#materials.length);
      this.#materials.push({ name, params: params as ParamValues });
    }
  }

  #materialNamed(name: string): number {
    let index = this.#materialIndex.get(name);
    if (index === undefined) {
      // A material the file names but does not describe gets the default values.
      index = this.#materials.length;
      this.#materialIndex.set(name, index);
      this.#materials.push({ name, params: {} });
    }
    return index;
  }

  /** A colour chunk as "#rrggbb"; gamma-corrected 24-bit colours are preferred by coming first in most files. */
  #color(chunk: Chunk): string | undefined {
    if (chunk.id === COLOR_24 || chunk.id === LINEAR_24) {
      if (chunk.data + 3 > chunk.end) throw new ExchangeError("A colour is cut short.");
      return hexColor([0, 1, 2].map((index) => this.view.getUint8(chunk.data + index) / 255));
    }
    if (chunk.id === COLOR_FLOAT || chunk.id === LINEAR_FLOAT) return hexColor(this.#floats(chunk.data, 3, chunk.end));
    return undefined;
  }

  #percent(chunk: Chunk, take: (value: number) => void): void {
    for (const sub of this.#chunks(chunk.data, chunk.end, 4)) {
      if (sub.id === PERCENT_INT && sub.data + 2 <= sub.end) take(Math.min(100, Math.max(0, this.view.getInt16(sub.data, true))));
      else if (sub.id === PERCENT_FLOAT) take(Math.min(100, Math.max(0, this.#floats(sub.data, 1, sub.end)[0]!)));
      else continue;
      return;
    }
  }

  #u16(at: number, end: number): number {
    if (at + 2 > end) throw new ExchangeError("A chunk is shorter than its data.");
    return this.view.getUint16(at, true);
  }
}

function hexColor(rgb: readonly number[]): string {
  return `#${rgb.map((value) => Math.round(Math.min(1, Math.max(0, value)) * 255).toString(16).padStart(2, "0")).join("")}`;
}

/**
 * A light's or camera's matrix: at `position`, looking along local -Z towards `target` with world Z up,
 * rolled by `bank` degrees about the view; without a target it simply stands there.
 */
export function aim(position: Vector3, target: Vector3 | undefined, bank = 0): Matrix4 {
  const matrix = new Matrix4().makeTranslation(position.x, position.y, position.z);
  if (!target || target.distanceTo(position) === 0) return matrix;
  const back = position.clone().sub(target).normalize();
  const up = Math.abs(back.z) > 0.9999 ? new Vector3(0, 1, 0) : new Vector3(0, 0, 1);
  const right = up.clone().cross(back).normalize();
  const top = back.clone().cross(right);
  const turn = new Matrix4().makeBasis(right, top, back);
  if (bank !== 0) turn.multiply(new Matrix4().makeRotationZ((-bank * Math.PI) / 180));
  return matrix.multiply(turn);
}
