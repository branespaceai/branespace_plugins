/**
 * Scene nodes as three.js objects, updated incrementally. Each shown node is a group holding a smooth and
 * a faceted shaded mesh, its polygon wireframe, darker edges for Edged Faces and selection brackets, each
 * on its own layer, so every viewport draws what its shading mode asks for from one shared scene. Shaded
 * objects show their material, approximated with Phong shading, or else their wire colour.
 */
import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, Group, LineBasicMaterial, LineSegments, Mesh, MeshPhongMaterial, Vector3,
} from "three";
import { nodeMesh } from "../document/evaluate";
import { physical, type Material } from "../document/materials";
import { isGeometry, type GeometryNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import { transformMatrix } from "../document/transforms";
import { cornerNormals, meshBounds, triangulateCorners, uniqueEdges, type Bounds, type PolyMesh } from "../geometry/mesh/polymesh";
import type { ViewDisplay } from "./views";

export const OBJECT_LAYERS = { smooth: 4, facets: 5, wire: 6, edges: 7, brackets: 8 } as const;
/** Selected wireframes and brackets are white; frozen objects are drawn in a flat dark grey. */
export const SELECTION_COLOR = 0xffffff;
export const FROZEN_COLOR = 0x585858;
const EDGE_SHADE = 0.45;

interface Entry {
  node: GeometryNode;
  /** The material it wears, or none. */
  material: Material | undefined;
  selected: boolean;
  bounds: Bounds;
  /** Distance from the origin to the far side of the object's bounding sphere. */
  reach: number;
  readonly group: Group;
  readonly smooth: Mesh<BufferGeometry, MeshPhongMaterial>;
  readonly facets: Mesh<BufferGeometry, MeshPhongMaterial>;
  readonly wire: LineSegments<BufferGeometry, LineBasicMaterial>;
  readonly edges: LineSegments<BufferGeometry, LineBasicMaterial>;
  readonly brackets: LineSegments<BufferGeometry, LineBasicMaterial>;
}

/** The object layers a viewport draws in its shading mode. */
export function objectLayers(display: ViewDisplay): number[] {
  if (display.wireframe) return [OBJECT_LAYERS.wire];
  const shaded = display.shaded === "smooth" ? OBJECT_LAYERS.smooth : OBJECT_LAYERS.facets;
  return display.edgedFaces ? [shaded, OBJECT_LAYERS.brackets, OBJECT_LAYERS.edges] : [shaded, OBJECT_LAYERS.brackets];
}

const center = new Vector3();

export class SceneObjects {
  readonly root = new Group();
  readonly #entries = new Map<string, Entry>();
  readonly #bracketMaterial = new LineBasicMaterial({ color: SELECTION_COLOR });
  #reach = 0;

  /** How far from the origin the shown objects extend. */
  get reach(): number { return this.#reach; }
  get size(): number { return this.#entries.size; }

  /** Brings the objects in line with the scene and says whether anything changed; an unchanged node costs one comparison. */
  sync(scene: Scene, selection: readonly string[]): boolean {
    const selected = new Set(selection);
    const materials = new Map(scene.materials.map((material) => [material.id, material]));
    const shown = new Set<string>();
    let changed = false;
    for (const node of scene.nodes) {
      if (!isGeometry(node) || node.hidden) continue;
      shown.add(node.id);
      const isSelected = selected.has(node.id);
      const material = node.material === undefined ? undefined : materials.get(node.material);
      const entry = this.#entries.get(node.id);
      if (!entry) {
        this.#entries.set(node.id, this.#create(node, material, isSelected));
        changed = true;
        continue;
      }
      if (entry.node === node && entry.selected === isSelected && entry.material === material) continue;
      const previous = entry.node;
      entry.node = node;
      entry.selected = isSelected;
      entry.material = material;
      if (!sameBase(previous, node) || previous.modifiers !== node.modifiers) this.#setGeometry(entry);
      if (previous.transform !== node.transform) this.#setMatrix(entry);
      this.#setColors(entry);
      changed = true;
    }
    for (const [id, entry] of this.#entries) {
      if (shown.has(id)) continue;
      this.#dispose(entry);
      this.#entries.delete(id);
      changed = true;
    }
    if (changed) {
      this.#reach = 0;
      for (const entry of this.#entries.values()) this.#reach = Math.max(this.#reach, entry.reach);
    }
    return changed;
  }

  dispose(): void {
    for (const entry of this.#entries.values()) this.#dispose(entry);
    this.#entries.clear();
    this.#bracketMaterial.dispose();
  }

  #create(node: GeometryNode, material: Material | undefined, selected: boolean): Entry {
    const phong = (flatShading: boolean) => new MeshPhongMaterial({
      side: DoubleSide, flatShading, shininess: 30, specular: 0x2a2a2a,
      // Pushed back a little, so wire edges drawn over the faces win the depth test.
      polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
    });
    const shaded = new BufferGeometry();
    const lines = new BufferGeometry();
    const group = new Group();
    group.matrixAutoUpdate = false;
    const entry: Entry = {
      node, material, selected, bounds: { min: [0, 0, 0], max: [0, 0, 0] }, reach: 0, group,
      smooth: new Mesh(shaded, phong(false)), facets: new Mesh(shaded, phong(true)),
      wire: new LineSegments(lines, new LineBasicMaterial()), edges: new LineSegments(lines, new LineBasicMaterial()),
      brackets: new LineSegments(new BufferGeometry(), this.#bracketMaterial),
    };
    entry.smooth.layers.set(OBJECT_LAYERS.smooth);
    entry.facets.layers.set(OBJECT_LAYERS.facets);
    entry.wire.layers.set(OBJECT_LAYERS.wire);
    entry.edges.layers.set(OBJECT_LAYERS.edges);
    entry.brackets.layers.set(OBJECT_LAYERS.brackets);
    group.add(entry.smooth, entry.facets, entry.wire, entry.edges, entry.brackets);
    this.#setGeometry(entry);
    this.#setMatrix(entry);
    this.#setColors(entry);
    this.root.add(group);
    return entry;
  }

  /** New geometries rather than resized attributes, as three.js keeps buffers per attribute object. */
  #setGeometry(entry: Entry): void {
    const mesh = nodeMesh(entry.node);
    const shaded = shadedGeometry(mesh);
    entry.smooth.geometry.dispose();
    entry.smooth.geometry = shaded;
    entry.facets.geometry = shaded;
    const lines = lineGeometry(mesh);
    entry.wire.geometry.dispose();
    entry.wire.geometry = lines;
    entry.edges.geometry = lines;
    entry.bounds = meshBounds(mesh);
    entry.brackets.geometry.dispose();
    entry.brackets.geometry = bracketGeometry(entry.bounds);
    this.#measure(entry);
  }

  #setMatrix(entry: Entry): void {
    transformMatrix(entry.node.transform, entry.group.matrix);
    entry.group.matrixWorldNeedsUpdate = true;
    this.#measure(entry);
  }

  #setColors(entry: Entry): void {
    const { node, selected } = entry;
    const color = node.frozen ? FROZEN_COLOR : node.color;
    const surface = node.frozen ? undefined : entry.material;
    for (const shaded of [entry.smooth.material, entry.facets.material]) {
      if (surface) phongLook(surface, shaded);
      else plainLook(color, shaded);
    }
    entry.wire.material.color.setHex(selected ? SELECTION_COLOR : color);
    if (selected) entry.edges.material.color.setHex(SELECTION_COLOR);
    else entry.edges.material.color.setHex(color).multiplyScalar(EDGE_SHADE);
    entry.brackets.visible = selected;
  }

  #measure(entry: Entry): void {
    const { min, max } = entry.bounds;
    center.set((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2).applyMatrix4(entry.group.matrix);
    const radius = (Math.hypot(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2) * entry.group.matrix.getMaxScaleOnAxis();
    entry.reach = center.length() + radius;
  }

  #dispose(entry: Entry): void {
    this.root.remove(entry.group);
    entry.smooth.geometry.dispose();
    entry.wire.geometry.dispose();
    entry.brackets.geometry.dispose();
    for (const material of [entry.smooth.material, entry.facets.material, entry.wire.material, entry.edges.material]) material.dispose();
  }
}

const PLAIN = { shininess: 30, specular: 0x2a2a2a } as const;

/** An object without a material: its wire colour with a soft highlight. */
function plainLook(color: number, target: MeshPhongMaterial): void {
  target.color.setHex(color);
  target.specular.setHex(PLAIN.specular);
  target.shininess = PLAIN.shininess;
  target.emissive.setHex(0);
  setOpacity(target, 1);
}

const diffuse = new Color();

/** A Phong approximation of a material: metals lose diffuse colour and tint their highlights. */
export function phongLook(material: Material, target: MeshPhongMaterial): void {
  const look = physical(material.params);
  diffuse.setHex(look.color);
  target.color.copy(diffuse).multiplyScalar(1 - look.metalness * 0.8);
  target.specular.setScalar(look.specularIntensity * 0.5).lerp(diffuse.clone().multiplyScalar(look.specularIntensity), look.metalness);
  // The Blinn exponent that matches a GGX roughness, within what Phong shading shows well.
  target.shininess = Math.min(1000, Math.max(1, 2 / look.roughness ** 4 - 2));
  target.emissive.copy(diffuse).multiplyScalar(look.emissive);
  setOpacity(target, look.opacity);
}

function setOpacity(target: MeshPhongMaterial, opacity: number): void {
  const transparent = opacity < 1;
  if (target.transparent !== transparent) {
    target.transparent = transparent;
    // Transparent surfaces must not hide what lies behind them.
    target.depthWrite = !transparent;
    target.needsUpdate = true;
  }
  target.opacity = opacity;
}

/** Whether two versions of a node start their stacks from the same geometry. */
function sameBase(a: GeometryNode, b: GeometryNode): boolean {
  if (a.type === "mesh") return b.type === "mesh" && a.mesh === b.mesh;
  return b.type === "primitive" && a.kind === b.kind && a.params === b.params;
}

/** One vertex per face corner, so smoothing groups can give a shared position different normals. */
export function shadedGeometry(mesh: PolyMesh): BufferGeometry {
  const corners = mesh.faceVertices.length;
  const positions = new Float32Array(corners * 3);
  for (let corner = 0; corner < corners; corner += 1) {
    const vertex = mesh.faceVertices[corner]! * 3;
    positions[corner * 3] = mesh.positions[vertex]!;
    positions[corner * 3 + 1] = mesh.positions[vertex + 1]!;
    positions[corner * 3 + 2] = mesh.positions[vertex + 2]!;
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(positions, 3));
  geometry.setAttribute("normal", new BufferAttribute(cornerNormals(mesh), 3));
  geometry.setIndex(new BufferAttribute(triangulateCorners(mesh), 1));
  geometry.computeBoundingSphere();
  return geometry;
}

function lineGeometry(mesh: PolyMesh): BufferGeometry {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(mesh.positions, 3));
  geometry.setIndex(new BufferAttribute(uniqueEdges(mesh), 1));
  geometry.computeBoundingSphere();
  return geometry;
}

/** Corner brackets a quarter of each side long, set slightly outside the object's box. */
export function bracketPositions(bounds: Bounds): Float32Array {
  const size = [0, 1, 2].map((axis) => bounds.max[axis]! - bounds.min[axis]!);
  const pad = Math.max(...size) * 0.02;
  const low = bounds.min.map((value) => value - pad);
  const high = bounds.max.map((value) => value + pad);
  const out: number[] = [];
  for (let index = 0; index < 8; index += 1) {
    const corner = [0, 1, 2].map((axis) => ((index >> axis) & 1 ? high[axis]! : low[axis]!));
    for (let axis = 0; axis < 3; axis += 1) {
      const arm = ((high[axis]! - low[axis]!) / 4) * ((index >> axis) & 1 ? -1 : 1);
      if (arm === 0) continue;
      const end = corner.slice();
      end[axis]! += arm;
      out.push(...corner, ...end);
    }
  }
  return new Float32Array(out);
}

function bracketGeometry(bounds: Bounds): BufferGeometry {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(bracketPositions(bounds), 3));
  geometry.computeBoundingSphere();
  return geometry;
}
