/**
 * OBJ text files. Reading keeps polygons as polygons and splits objects at `o` lines (or at `g` lines in
 * files without any `o`); smoothing comes from `s` lines, or else from the vertex normals. OBJ keeps no
 * transforms, so objects arrive with their vertices where the file has them. Writing bakes each object's
 * transform into its vertices and writes normals and smoothing groups; materials are named but not written,
 * as OBJ keeps them in a separate .mtl file.
 */
import { Matrix3, Matrix4, Vector3 } from "three";
import { transformMatrix } from "../document/transforms";
import { cornerNormals, faceCount, vertexCount } from "../geometry/mesh/polymesh";
import { decimal, ExchangeError, follows, MeshAssembler, type ExportScene, type ImportedMesh, type ImportedModel, type UpAxis } from "./model";

const MATERIAL_NOTE = "Materials were left out: OBJ keeps them in a separate .mtl file, which an import cannot reach.";

/** Growable list of 32-bit integers. */
class IntList {
  #data = new Int32Array(4096);
  length = 0;
  push(value: number): void {
    if (this.length === this.#data.length) {
      const next = new Int32Array(this.#data.length * 2);
      next.set(this.#data);
      this.#data = next;
    }
    this.#data[this.length++] = value;
  }
  at(index: number): number { return this.#data[index]!; }
}

export function readObj(text: string, fallbackName: string): ImportedModel {
  const positions: number[] = [];
  const normals: number[] = [];
  // Per face: its corner count and smoothing, then a vertex and a normal (or -1) per corner.
  const faces = new IntList();
  const segments: { at: number; object: string; group: string }[] = [{ at: 0, object: "", group: "" }];
  const notes = new Set<string>();
  let object = "", group = "", smoothing = 0, sawSmoothing = false, sawObject = false, skipped = 0;
  const mark = () => {
    const last = segments[segments.length - 1]!;
    if (last.at === faces.length) Object.assign(last, { object, group });
    else segments.push({ at: faces.length, object, group });
  };
  const lines = text.split(/\r\n|\r|\n/);
  for (let index = 0; index < lines.length; index += 1) {
    const number = index + 1;
    let line = lines[index]!;
    while (line.endsWith("\\") && index + 1 < lines.length) line = `${line.slice(0, -1)} ${lines[++index]}`;
    const comment = line.indexOf("#");
    if (comment >= 0) line = line.slice(0, comment);
    line = line.trim();
    if (line === "") continue;
    const parts = line.split(/\s+/);
    switch (parts[0]) {
      case "v": positions.push(coordinate(parts[1], number), coordinate(parts[2], number), coordinate(parts[3], number)); break;
      case "vn": normals.push(coordinate(parts[1], number), coordinate(parts[2], number), coordinate(parts[3], number)); break;
      case "f": {
        const count = parts.length - 1;
        if (count < 3) { skipped += 1; break; }
        faces.push(count);
        faces.push(smoothing);
        for (let corner = 1; corner <= count; corner += 1) {
          // vertex, vertex/texture, vertex//normal or vertex/texture/normal
          const [vertex, , normal] = parts[corner]!.split("/");
          faces.push(reference(vertex, positions.length / 3, number, "vertex"));
          faces.push(normal ? reference(normal, normals.length / 3, number, "normal") : -1);
        }
        break;
      }
      case "o": object = line.slice(1).trim(); sawObject = true; mark(); break;
      case "g": group = parts.slice(1).join(" "); mark(); break;
      case "s": smoothing = smoothingGroup(parts[1]); sawSmoothing = true; break;
      case "usemtl": case "mtllib": notes.add(MATERIAL_NOTE); break;
      case "l": case "p": notes.add("Lines and points were left out."); break;
      case "curv": case "curv2": case "surf": notes.add("Curves and surfaces were left out."); break;
      default: break;
    }
  }
  if (skipped > 0) notes.add(`${skipped} face${skipped === 1 ? "" : "s"} with fewer than three corners were left out.`);
  const vertexTotal = positions.length / 3, normalTotal = normals.length / 3;
  // Objects by name, in the order they first appear; a name that returns adds to its object.
  const ranges = new Map<string, [number, number][]>();
  segments.forEach((segment, at) => {
    const end = segments[at + 1]?.at ?? faces.length;
    if (end <= segment.at) return;
    const key = sawObject ? segment.object : segment.group;
    ranges.set(key, [...(ranges.get(key) ?? []), [segment.at, end]]);
  });
  const objects: ImportedMesh[] = [];
  const local = new Int32Array(vertexTotal).fill(-1);
  const corners: number[] = [];
  for (const [key, spans] of ranges) {
    const name = key || (ranges.size === 1 ? fallbackName : "Object");
    const mesh = new MeshAssembler(name);
    const touched: number[] = [];
    for (const [start, end] of spans) {
      for (let at = start; at < end;) {
        const count = faces.at(at), group = faces.at(at + 1);
        corners.length = 0;
        let fx = 0, fy = 0, fz = 0;
        for (let corner = 0; corner < count; corner += 1) {
          const vertex = faces.at(at + 2 + corner * 2);
          if (vertex >= vertexTotal) throw new ExchangeError(`${name} refers to vertex ${vertex + 1}, but the file has only ${vertexTotal}.`);
          if (local[vertex]! < 0) {
            local[vertex] = mesh.vertex(positions[vertex * 3]!, positions[vertex * 3 + 1]!, positions[vertex * 3 + 2]!);
            touched.push(vertex);
          }
          corners.push(local[vertex]!);
          // Newell's method over the file's positions, for the face's own normal.
          const next = faces.at(at + 2 + ((corner + 1) % count) * 2);
          const a = vertex * 3, b = Math.min(next, vertexTotal - 1) * 3;
          fx += (positions[a + 1]! - positions[b + 1]!) * (positions[a + 2]! + positions[b + 2]!);
          fy += (positions[a + 2]! - positions[b + 2]!) * (positions[a]! + positions[b]!);
          fz += (positions[a]! - positions[b]!) * (positions[a + 1]! + positions[b + 1]!);
        }
        let flat = true;
        for (let corner = 0; corner < count && !sawSmoothing; corner += 1) {
          const normal = faces.at(at + 3 + corner * 2);
          // A normal the file does not define counts as no normal.
          if (normal >= 0 && normal < normalTotal && !follows(fx, fy, fz, normals[normal * 3]!, normals[normal * 3 + 1]!, normals[normal * 3 + 2]!)) flat = false;
        }
        mesh.face(corners, corners.length, sawSmoothing ? group : flat ? 0 : 1);
        at += 2 + count * 2;
      }
    }
    for (const vertex of touched) local[vertex] = -1;
    if (mesh.faces > 0) objects.push({ kind: "mesh", name, mesh: mesh.build() });
  }
  if (objects.length === 0) throw new ExchangeError("The file has no polygons to import.");
  return { format: "OBJ", objects, materials: [], up: "y", notes: [...notes] };
}

function coordinate(token: string | undefined, line: number): number {
  const value = token === undefined ? NaN : Number(token);
  if (!Number.isFinite(value)) throw new ExchangeError(`Line ${line}: a coordinate is missing or not a number.`);
  return value;
}

/** A 1-based index, or a negative one counting back from the last definition so far, as a 0-based index. */
function reference(token: string | undefined, defined: number, line: number, what: string): number {
  if (token === undefined || !/^-?\d+$/.test(token)) throw new ExchangeError(`Line ${line}: a face has an invalid ${what} index.`);
  const value = Number(token);
  if (value === 0 || (value < 0 && -value > defined)) throw new ExchangeError(`Line ${line}: a face refers to ${what} ${token}, which is not defined.`);
  return value > 0 ? value - 1 : defined + value;
}

/** `s 3` puts a face in smoothing group 3 (bit 2); `s off` and `s 0` leave it flat. */
function smoothingGroup(token: string | undefined): number {
  const value = token === undefined || token === "off" ? 0 : Number(token);
  return Number.isSafeInteger(value) && value > 0 ? (1 << ((value - 1) % 32)) >>> 0 : 0;
}

/** Text parts of an OBJ file: world-space vertices in the chosen up axis, normals per corner, smoothing groups and material names. */
export function writeObj(scene: ExportScene, up: UpAxis): string[] {
  const parts: string[] = [`# ${scene.generator}\n# ${scene.name}, ${up.toUpperCase()} up\n`];
  const axis = up === "y" ? new Matrix4().makeRotationX(-Math.PI / 2) : new Matrix4();
  let vertexBase = 0, normalBase = 0;
  const point = new Vector3(), normal = new Vector3();
  for (const object of scene.meshes) {
    const { mesh } = object;
    const world = axis.clone().multiply(transformMatrix(object.transform));
    const turn = new Matrix3().getNormalMatrix(world);
    const mirrored = new Matrix3().setFromMatrix4(world).determinant() < 0;
    const lines: string[] = [`o ${object.name}`];
    if (object.material) lines.push(`usemtl ${object.material.name.replace(/\s+/g, "_")}`);
    for (let vertex = 0; vertex < vertexCount(mesh); vertex += 1) {
      point.fromArray(mesh.positions, vertex * 3).applyMatrix4(world);
      lines.push(`v ${decimal(point.x)} ${decimal(point.y)} ${decimal(point.z)}`);
    }
    const cornerNormal = cornerNormals(mesh);
    const normalIndex = new Map<string, number>();
    const cornerIndex = new Uint32Array(mesh.faceVertices.length);
    for (let corner = 0; corner < cornerIndex.length; corner += 1) {
      normal.fromArray(cornerNormal, corner * 3).applyMatrix3(turn).normalize();
      const text = `${decimal(normal.x, 5)} ${decimal(normal.y, 5)} ${decimal(normal.z, 5)}`;
      let index = normalIndex.get(text);
      if (index === undefined) {
        index = normalIndex.size;
        normalIndex.set(text, index);
        lines.push(`vn ${text}`);
      }
      cornerIndex[corner] = index;
    }
    let current = -1;
    for (let face = 0; face < faceCount(mesh); face += 1) {
      const bits = mesh.smoothing[face]!;
      const group = bits === 0 ? 0 : 32 - Math.clz32(bits & -bits);
      if (group !== current) { lines.push(group === 0 ? "s off" : `s ${group}`); current = group; }
      const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
      const refs: string[] = [];
      for (let step = 0; step < end - start; step += 1) {
        // A mirroring transform turns faces inside out unless their corners go the other way round.
        const corner = mirrored ? end - 1 - step : start + step;
        refs.push(`${vertexBase + mesh.faceVertices[corner]! + 1}//${normalBase + cornerIndex[corner]! + 1}`);
      }
      lines.push(`f ${refs.join(" ")}`);
    }
    vertexBase += vertexCount(mesh);
    normalBase += normalIndex.size;
    parts.push(`${lines.join("\n")}\n`);
  }
  return parts;
}
