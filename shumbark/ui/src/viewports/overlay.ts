/**
 * The overlay for sub-object editing, drawn in every viewport whatever its shading: vertex ticks (selected ones
 * red), the mesh's edges with the selected ones red, or the selected polygons tinted red. A spline shows its
 * knots (each spline's first one larger, in white) with the handles of the selected Bezier knots in green, or its
 * segments with the selected segments or splines red. An FFD's control points show as vertex ticks joined by
 * its lattice in orange. What a click would pick under the pointer shows in yellow on top.
 */
import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, Group, LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial,
  Points, PointsMaterial, type Material, type Matrix4, type Object3D,
} from "three";
import type { MeshNode, SplineNode } from "../document/nodes";
import { transformMatrix } from "../document/transforms";
import { edgeEnds, type SubLevel } from "../geometry/mesh/editing";
import { uniqueEdges, type PolyMesh } from "../geometry/mesh/polymesh";
import type { SplineLevel } from "../geometry/shapes/editing";
import { splineStarts } from "../geometry/shapes/spline";
import { segmentRuns, type SegmentRun } from "../interaction/splines";

export const OVERLAY_LAYER = 9;
const TICK = 0x2d55ff;
const PICKED = 0xff2a2a;
const HOVER = 0xffd400;
const EDGE = 0xc8c8c8;
const HANDLE = 0x5fd35f;
const FIRST = 0xffffff;
const LATTICE = 0xff8c1a;

export interface MeshOverlay {
  readonly kind?: "mesh";
  readonly node: MeshNode;
  /** Where the mesh stands in the world; without it, where its own transform puts it. */
  readonly matrix?: Matrix4;
  readonly level: SubLevel;
  readonly items: ReadonlySet<number>;
  /** What a click would pick under the pointer. */
  readonly hovered?: ReadonlySet<number>;
  /** Lines between vertices, in pairs, drawn under the ticks: an FFD's lattice. */
  readonly wires?: Uint32Array;
}
export interface SplineOverlay {
  readonly kind: "spline";
  readonly node: SplineNode;
  readonly matrix?: Matrix4;
  readonly level: SplineLevel;
  readonly items: ReadonlySet<number>;
  readonly hovered?: ReadonlySet<number>;
}
export type Overlay = MeshOverlay | SplineOverlay;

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
      if (overlay.matrix) this.root.matrix.copy(overlay.matrix); else transformMatrix(overlay.node.transform, this.root.matrix);
      this.root.matrixWorldNeedsUpdate = true;
      if (overlay.kind === "spline") this.#add(...splineMarks(overlay.node, overlay.level, overlay.items));
      else {
        const { node, level, items, wires } = overlay;
        if (wires) this.#add(lines([...wires].flatMap((vertex) => [...node.mesh.positions.subarray(vertex * 3, vertex * 3 + 3)]), LATTICE));
        if (level === "vertex") this.#add(ticks(node.mesh, items));
        else if (level === "edge") this.#add(...edges(node.mesh, items));
        else this.#add(faces(node.mesh, items, PICKED, 0.45));
      }
    } else {
      this.#drop(this.#hover);
    }
    this.#hover = undefined;
    const hovered = overlay?.hovered;
    if (overlay && hovered && hovered.size > 0) {
      if (overlay.kind === "spline") this.#hover = splineHover(overlay.node, overlay.level, hovered);
      else {
        const { node, level } = overlay;
        this.#hover = level === "vertex" ? hoverTicks(node.mesh, hovered) : level === "edge" ? hoverEdges(node.mesh, hovered) : faces(node.mesh, hovered, HOVER, 0.35);
      }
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

const points = (positions: readonly number[], size: number, color: number) => {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(positions), 3));
  return new Points(geometry, new PointsMaterial({ size, sizeAttenuation: false, color, depthTest: false }));
};
const lines = (positions: readonly number[], color: number, opacity = 1) => {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(positions), 3));
  return new LineSegments(geometry, new LineBasicMaterial({ color, depthTest: false, ...(opacity < 1 ? { transparent: true, opacity } : {}) }));
};
/** A segment's polyline as line pieces, both ends of each. */
function pieces(run: SegmentRun, into: number[]): void {
  for (let index = 3; index < run.points.length; index += 3) into.push(...run.points.subarray(index - 3, index + 3));
}

/** What a spline level shows: its knots and the selected ones' handles, or its segments, the selected ones red. */
function splineMarks(node: SplineNode, level: SplineLevel, items: ReadonlySet<number>): (Points | LineSegments)[] {
  if (level !== "vertex") {
    const all: number[] = [], chosen: number[] = [];
    for (const run of segmentRuns(node)) pieces(run, items.has(level === "segment" ? run.knot : run.spline) ? chosen : level === "segment" ? all : []);
    return [...(all.length ? [lines(all, EDGE, 0.5)] : []), lines(chosen, PICKED)];
  }
  const starts = splineStarts(node.shape);
  const plain: number[] = [], picked: number[] = [], firsts: number[] = [], arms: number[] = [], ends: number[] = [];
  node.shape.splines.forEach((spline, index) => spline.knots.forEach((knot, at) => {
    const chosen = items.has(starts[index]! + at);
    (chosen ? picked : plain).push(...knot.point);
    if (at === 0) firsts.push(...knot.point);
    if (!chosen || (knot.type !== "bezier" && knot.type !== "bezier_corner")) return;
    for (const handle of [knot.in, knot.out]) {
      if (handle[0] === 0 && handle[1] === 0 && handle[2] === 0) continue;
      const end = [knot.point[0] + handle[0], knot.point[1] + handle[1], knot.point[2] + handle[2]];
      arms.push(...knot.point, ...end);
      ends.push(...end);
    }
  }));
  return [points(firsts, 9, FIRST), points(plain, 5, TICK), points(picked, 5, PICKED), lines(arms, HANDLE), points(ends, 6, HANDLE)];
}

function splineHover(node: SplineNode, level: SplineLevel, hovered: ReadonlySet<number>): Points | LineSegments {
  if (level === "vertex") {
    const starts = splineStarts(node.shape);
    const at: number[] = [];
    node.shape.splines.forEach((spline, index) => spline.knots.forEach((knot, position) => { if (hovered.has(starts[index]! + position)) at.push(...knot.point); }));
    return points(at, 9, HOVER);
  }
  const out: number[] = [];
  for (const run of segmentRuns(node)) if (hovered.has(level === "segment" ? run.knot : run.spline)) pieces(run, out);
  return lines(out, HOVER);
}
