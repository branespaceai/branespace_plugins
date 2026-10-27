/**
 * The overlay for sub-object editing, drawn in every viewport whatever its shading: vertex ticks (selected ones
 * red), the mesh's edges with the selected ones red, or the selected polygons tinted red. What a click would
 * pick under the pointer shows in yellow on top.
 */
import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, Group, LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial,
  Points, PointsMaterial, type Material, type Matrix4, type Object3D,
} from "three";
import type { MeshNode } from "../document/nodes";
import { transformMatrix } from "../document/transforms";
import { edgeEnds, type SubLevel } from "../geometry/mesh/editing";
import { uniqueEdges, type PolyMesh } from "../geometry/mesh/polymesh";

export const OVERLAY_LAYER = 9;
const TICK = 0x2d55ff;
const PICKED = 0xff2a2a;
const HOVER = 0xffd400;
const EDGE = 0xc8c8c8;

export interface Overlay {
  readonly node: MeshNode;
  /** Where the mesh stands in the world; without it, where its own transform puts it. */
  readonly matrix?: Matrix4;
  readonly level: SubLevel;
  readonly items: ReadonlySet<number>;
  /** What a click would pick under the pointer. */
  readonly hovered?: ReadonlySet<number>;
}

export class SubObjectOverlay {
  readonly root = new Group();
  #shown: Overlay | undefined;
  /** The highlight of what is under the pointer, rebuilt alone as the pointer moves. */
  #hover: Mesh | LineSegments | Points | undefined;

  constructor() { this.root.matrixAutoUpdate = false; }

  /** Show `overlay`, or nothing; says whether the picture changed. */
  sync(overlay: Overlay | undefined): boolean {
    const shown = this.#shown;
    const sameBase = shown?.node === overlay?.node && shown?.matrix === overlay?.matrix && shown?.level === overlay?.level && shown?.items === overlay?.items;
    if (sameBase && shown?.hovered === overlay?.hovered) return false;
    this.#shown = overlay;
    if (!sameBase) {
      this.#clear();
      if (!overlay) return true;
      const { node, level, items } = overlay;
      if (overlay.matrix) this.root.matrix.copy(overlay.matrix); else transformMatrix(node.transform, this.root.matrix);
      this.root.matrixWorldNeedsUpdate = true;
      if (level === "vertex") this.#add(ticks(node.mesh, items));
      else if (level === "edge") this.#add(...edges(node.mesh, items));
      else this.#add(faces(node.mesh, items, PICKED, 0.45));
    } else {
      this.#drop(this.#hover);
    }
    this.#hover = undefined;
    const hovered = overlay?.hovered;
    if (overlay && hovered && hovered.size > 0) {
      const { node, level } = overlay;
      this.#hover = level === "vertex" ? hoverTicks(node.mesh, hovered) : level === "edge" ? hoverEdges(node.mesh, hovered) : faces(node.mesh, hovered, HOVER, 0.35);
      this.#add(this.#hover);
      this.#hover.renderOrder = 3;
    }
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

  #drop(object: Mesh | LineSegments | Points | undefined): void {
    if (!object) return;
    this.root.remove(object);
    object.geometry.dispose();
    (object.material as Material).dispose();
  }

  #clear(): void {
    for (const object of [...this.root.children] as (Mesh | LineSegments | Points)[]) this.#drop(object);
    this.#hover = undefined;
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

/** The hovered vertices as larger yellow ticks. */
function hoverTicks(mesh: PolyMesh, items: ReadonlySet<number>): Points {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  geometry.setIndex(new BufferAttribute(Uint32Array.from(items), 1));
  return new Points(geometry, new PointsMaterial({ size: 9, sizeAttenuation: false, color: HOVER, depthTest: false }));
}

function hoverEdges(mesh: PolyMesh, items: ReadonlySet<number>): LineSegments {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  geometry.setIndex(new BufferAttribute(Uint32Array.from([...items].flatMap((key) => edgeEnds(key))), 1));
  return new LineSegments(geometry, new LineBasicMaterial({ color: HOVER, depthTest: false }));
}

function faces(mesh: PolyMesh, items: ReadonlySet<number>, color: number, opacity: number): Mesh {
  const index: number[] = [];
  for (const face of items) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    for (let corner = start + 1; corner < end - 1; corner += 1) index.push(mesh.faceVertices[start]!, mesh.faceVertices[corner]!, mesh.faceVertices[corner + 1]!);
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  geometry.setIndex(new BufferAttribute(Uint32Array.from(index), 1));
  return new Mesh(geometry, new MeshBasicMaterial({
    color, transparent: true, opacity, side: DoubleSide, depthWrite: false,
    // Pulled towards the viewer, so the tint wins over the polygon it covers.
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  }));
}
