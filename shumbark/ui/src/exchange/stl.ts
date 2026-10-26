/**
 * STL files, binary or text: triangles only, with no transforms, materials or shared vertices. Reading joins
 * exactly equal positions so the result is a connected mesh, one object per solid; its faces stay flat.
 * Writing puts every exported object, transformed into the scene's space and triangulated, into one binary
 * file, Z up, as 3D printing expects.
 */
import { Vector3 } from "three";
import { transformMatrix } from "../document/transforms";
import { triangulateCorners } from "../geometry/mesh/polymesh";
import { ExchangeError, MeshAssembler, VertexWelder, type ExportScene, type ImportedMesh, type ImportedModel } from "./model";

const HEADER = 80;
const TRIANGLE = 50;

/** Binary when the byte count matches the triangle count in the header, which text files never do by chance. */
export function isBinaryStl(bytes: Uint8Array): boolean {
  if (bytes.length < HEADER + 4) return false;
  const count = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength).getUint32(HEADER, true);
  return bytes.length === HEADER + 4 + count * TRIANGLE;
}

export function readStl(bytes: Uint8Array, fallbackName: string): ImportedModel {
  const objects = isBinaryStl(bytes) ? [readBinary(bytes, fallbackName)] : readText(new TextDecoder().decode(bytes), fallbackName);
  const meshes = objects.filter((object) => object.mesh.faceStarts.length > 1);
  if (meshes.length === 0) throw new ExchangeError("The file has no triangles to import.");
  return { format: "STL", objects: meshes, materials: [], up: "z", notes: [] };
}

function readBinary(bytes: Uint8Array, name: string): ImportedMesh {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const count = view.getUint32(HEADER, true);
  const mesh = new MeshAssembler(name);
  const welder = new VertexWelder(mesh);
  const corners = [0, 0, 0];
  for (let triangle = 0; triangle < count; triangle += 1) {
    const at = HEADER + 4 + triangle * TRIANGLE + 12;
    for (let corner = 0; corner < 3; corner += 1) {
      const x = view.getFloat32(at + corner * 12, true), y = view.getFloat32(at + corner * 12 + 4, true), z = view.getFloat32(at + corner * 12 + 8, true);
      if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) throw new ExchangeError(`Triangle ${triangle + 1} has a coordinate that is not a number.`);
      corners[corner] = welder.index(x, y, z);
    }
    mesh.face(corners, 3, 0);
  }
  return { kind: "mesh", name, mesh: mesh.build() };
}

/** Text STL: one object per `solid`; a facet's loop may hold more than three vertices, which makes a polygon. */
function readText(text: string, fallbackName: string): ImportedMesh[] {
  if (!/^\s*solid\b/.test(text)) throw new ExchangeError("The file is neither a binary STL nor an STL text file.");
  const objects: ImportedMesh[] = [];
  let mesh: MeshAssembler | undefined;
  let welder: VertexWelder | undefined;
  const loop: number[] = [];
  const lines = text.split(/\r\n|\r|\n/);
  const finish = () => {
    if (mesh && mesh.faces > 0) objects.push({ kind: "mesh", name: mesh.name, mesh: mesh.build() });
    mesh = undefined;
    welder = undefined;
  };
  lines.forEach((raw, index) => {
    const parts = raw.trim().split(/\s+/);
    switch (parts[0]) {
      case "solid":
        finish();
        mesh = new MeshAssembler(parts.slice(1).join(" ") || fallbackName);
        welder = new VertexWelder(mesh);
        break;
      case "outer": loop.length = 0; break;
      case "vertex": {
        if (!welder) throw new ExchangeError(`Line ${index + 1}: a vertex outside a solid.`);
        const [x, y, z] = [1, 2, 3].map((at) => Number(parts[at]));
        if (![x, y, z].every((value) => Number.isFinite(value))) throw new ExchangeError(`Line ${index + 1}: a coordinate is missing or not a number.`);
        loop.push(welder.index(x!, y!, z!));
        break;
      }
      case "endloop": if (mesh) mesh.face(loop, loop.length, 0); loop.length = 0; break;
      case "endsolid": finish(); break;
      default: break;
    }
  });
  finish();
  return objects;
}

/** A binary STL of every exported object in scene space; the header never starts with "solid", so no reader takes it for text. */
export function writeStl(scene: ExportScene): Blob {
  const triangles = scene.meshes.map((object) => triangulateCorners(object.mesh));
  const count = triangles.reduce((total, list) => total + list.length / 3, 0);
  const buffer = new ArrayBuffer(HEADER + 4 + count * TRIANGLE);
  const bytes = new Uint8Array(buffer);
  bytes.fill(0x20, 0, HEADER);
  bytes.set(new TextEncoder().encode(`${scene.generator} binary STL`.slice(0, HEADER)), 0);
  const view = new DataView(buffer);
  view.setUint32(HEADER, count, true);
  let at = HEADER + 4;
  const a = new Vector3(), b = new Vector3(), c = new Vector3(), normal = new Vector3(), edge = new Vector3();
  scene.meshes.forEach((object, index) => {
    const { mesh } = object;
    const world = transformMatrix(object.transform);
    const mirrored = world.determinant() < 0;
    const list = triangles[index]!;
    for (let triangle = 0; triangle < list.length; triangle += 3) {
      const corner = (step: number) => mesh.faceVertices[list[triangle + step]!]! * 3;
      a.fromArray(mesh.positions, corner(0)).applyMatrix4(world);
      b.fromArray(mesh.positions, corner(mirrored ? 2 : 1)).applyMatrix4(world);
      c.fromArray(mesh.positions, corner(mirrored ? 1 : 2)).applyMatrix4(world);
      normal.subVectors(b, a).cross(edge.subVectors(c, a)).normalize();
      for (const vector of [normal, a, b, c]) {
        view.setFloat32(at, vector.x, true); view.setFloat32(at + 4, vector.y, true); view.setFloat32(at + 8, vector.z, true);
        at += 12;
      }
      at += 2;
    }
  });
  return new Blob([buffer], { type: "model/stl" });
}
