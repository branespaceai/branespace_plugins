/**
 * The overlay for sub-object editing, drawn in every viewport whatever its shading: vertex ticks (selected ones
 * red), the mesh's edges with the selected ones red, or the selected polygons tinted red.
 */
import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, Group, LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial,
  Points, PointsMaterial, type Material, type Object3D,
} from "three";
import type { MeshNode } from "../document/nodes";
import { transformMatrix } from "../document/transforms";
import { edgeEnds, type SubLevel } from "../geometry/mesh/editing";
import { uniqueEdges, type PolyMesh } from "../geometry/mesh/polymesh";

export const OVERLAY_LAYER = 9;
const TICK = 0x2d55ff;
const PICKED = 0xff2a2a;
const EDGE = 0xc8c8c8;

export interface Overlay { readonly node: MeshNode; readonly level: SubLevel; readonly items: ReadonlySet<number> }

export class SubObjectOverlay {
  readonly root = new Group();
  #shown: Overlay | undefined;

  constructor() { this.root.matrixAutoUpdate = false; }

  /** Show `overlay`, or nothing; says whether the picture changed. */
  sync(overlay: Overlay | undefined): boolean {
    const shown = this.#shown;
    if (shown?.node === overlay?.node && shown?.level === overlay?.level && shown?.items === overlay?.items) return false;
    this.#shown = overlay;
    this.#clear();
    if (!overlay) return true;
    const { node, level, items } = overlay;
    transformMatrix(node.transform, this.root.matrix);
    this.root.matrixWorldNeedsUpdate = true;
    if (level === "vertex") this.#add(ticks(node.mesh, items));
    else if (level === "edge") this.#add(...edges(node.mesh, items));
    else this.#add(faces(node.mesh, items));
    return true;
  }

  dispose(): void { this.#clear(); }

  #add(...objects: Object3D[]): void {
    for (const object of objects) {
      object.layers.set(OVERLAY_LAYER);
      // Drawn after the objects, so ticks and edges show on top of the surfaces they belong to.
      object.renderOrder = 2;
      this.root.add(object);
    }
  }

  #clear(): void {
    for (const object of [...this.root.children] as (Mesh | LineSegments | Points)[]) {
      this.root.remove(object);
      object.geometry.dispose();
      (object.material as Material).dispose();
    }
  }
}

function ticks(mesh: PolyMesh, items: ReadonlySet<number>): Points {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  const colors = new Float32Array(mesh.positions.length);
  const tick = new Color(TICK), picked = new Color(PICKED);
  for (let vertex = 0; vertex < mesh.positions.length / 3; vertex += 1) (items.has(vertex) ? picked : tick).toArray(colors, vertex * 3);
  geometry.setAttribute("color", new BufferAttribute(colors, 3));
  return new Points(geometry, new PointsMaterial({ size: 5, sizeAttenuation: false, vertexColors: true, depthTest: false }));
}

function edges(mesh: PolyMesh, items: ReadonlySet<number>): LineSegments[] {
  const all = new BufferGeometry();
  all.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  all.setIndex(new BufferAttribute(uniqueEdges(mesh), 1));
  const chosen = new BufferGeometry();
  chosen.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  chosen.setIndex(new BufferAttribute(Uint32Array.from([...items].flatMap((key) => edgeEnds(key))), 1));
  return [
    new LineSegments(all, new LineBasicMaterial({ color: EDGE, depthTest: false, transparent: true, opacity: 0.5 })),
    new LineSegments(chosen, new LineBasicMaterial({ color: PICKED, depthTest: false })),
  ];
}

function faces(mesh: PolyMesh, items: ReadonlySet<number>): Mesh {
  const index: number[] = [];
  for (const face of items) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    for (let corner = start + 1; corner < end - 1; corner += 1) index.push(mesh.faceVertices[start]!, mesh.faceVertices[corner]!, mesh.faceVertices[corner + 1]!);
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  geometry.setIndex(new BufferAttribute(Uint32Array.from(index), 1));
  return new Mesh(geometry, new MeshBasicMaterial({
    color: PICKED, transparent: true, opacity: 0.45, side: DoubleSide, depthWrite: false,
    // Pulled towards the viewer, so the tint wins over the polygon it covers.
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  }));
}
