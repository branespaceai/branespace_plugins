/**
 * Scene nodes as three.js objects, updated incrementally. Each shown node is a group holding a smooth and
 * a faceted shaded mesh, its polygon wireframe, darker edges for Edged Faces and selection brackets, each
 * on its own layer, so every viewport draws what its shading mode asks for from one shared scene. Shaded
 * objects show their material, approximated with Phong shading and its maps, or else their wire colour; a
 * Multi/Sub-Object material draws each face with the sub-material its material ID picks.
 * Reflective materials mirror the scene's sky or, without one, a neutral studio gradient; refractive ones
 * are shown see-through. Shapes are lines in every shading mode, white while selected, without brackets.
 */
import {
  BufferAttribute, BufferGeometry, Color, DataTexture, DoubleSide, Group, LineBasicMaterial, LineSegments, Mesh, MeshPhongMaterial, MixOperation, NearestFilter,
  RepeatWrapping, RGBAFormat, SRGBColorSpace, Vector3, type CubeTexture, type Matrix4, type Texture,
} from "three";
import { evaluateNode, nodeBounds } from "../document/evaluate";
import { lookSlot, MAP_AMOUNTS, materialLooks, NORMAL_FLIP, physical, type Material } from "../document/materials";
import { isGeometry, type GeometryNode } from "../document/nodes";
import { sameSky, type Scene, type Sky } from "../document/scene";
import { geometryMatrix } from "../hierarchy/links";
import { actedOn, worldMesh } from "../hierarchy/world";
import { cornerNormals, faceCount, materialId, meshBounds, triangulateCorners, uniqueEdges, vertexCount, type Bounds, type PolyMesh } from "../geometry/mesh/polymesh";
import { bool, num } from "../geometry/objects/params";
import { linePairs } from "../geometry/shapes/spline";
import { MapTextures } from "../textures/cache";
import { skyCube, STUDIO_SKY } from "../textures/environment";
import { MAP_SLOTS } from "../textures/maps";
import type { ViewDisplay } from "./views";

export const OBJECT_LAYERS = { smooth: 4, facets: 5, wire: 6, edges: 7, brackets: 8, lines: 12 } as const;
/** Selected wireframes and brackets are white; frozen objects are drawn in a flat dark grey. */
export const SELECTION_COLOR = 0xffffff;
export const FROZEN_COLOR = 0x585858;
const EDGE_SHADE = 0.45;
/** Procedural maps in viewports, pixels a side, as the classic viewports kept their textures small. */
export const VIEWPORT_MAP_SIZE = 256;
/** three.js bump scale at a Bump amount of 100. */
export const BUMP_SCALE = 12;
/** How much of what lies behind a fully refractive surface shows through it in a viewport. */
const SEE_THROUGH = 0.75;

interface Entry {
  node: GeometryNode;
  /** What a skinned mesh looks like as its bones stand; undefined without a skin. */
  drawn?: PolyMesh;
  /** Where its geometry stands in the world, as the scene's links place it; shared, so never changed here. */
  matrix: Matrix4;
  /** What each slot of the material it wears shows: one look for a plain material (or none), one per sub-material. */
  looks: readonly (Material | undefined)[];
  /** The map textures its look uses. */
  textures: string[];
  selected: boolean;
  bounds: Bounds;
  /** Whether its stack ends in a shape, drawn as lines alone. */
  shaped: boolean;
  /** Distance from the origin to the far side of the object's bounding sphere. */
  reach: number;
  readonly group: Group;
  readonly smooth: Mesh<BufferGeometry, MeshPhongMaterial[]>;
  readonly facets: Mesh<BufferGeometry, MeshPhongMaterial[]>;
  readonly wire: LineSegments<BufferGeometry, LineBasicMaterial>;
  readonly edges: LineSegments<BufferGeometry, LineBasicMaterial>;
  readonly brackets: LineSegments<BufferGeometry, LineBasicMaterial>;
  /** A shape's lines, drawn whatever the shading. */
  readonly lines: LineSegments<BufferGeometry, LineBasicMaterial>;
  /** Whether it shows the checker of Checker in Viewports. */
  checkered: boolean;
}

/**
 * The object layers a viewport draws in its shading mode; shapes' lines show in all of them. Path Traced shades
 * smoothly until its picture shows, and over the picture draws only the brackets, the lines and Edged Faces.
 */
export function objectLayers(display: ViewDisplay, overPicture = false): number[] {
  if (display.wireframe) return [OBJECT_LAYERS.wire, OBJECT_LAYERS.lines];
  const shaded = overPicture ? [] : [display.shaded === "facets" ? OBJECT_LAYERS.facets : OBJECT_LAYERS.smooth];
  return display.edgedFaces ? [...shaded, OBJECT_LAYERS.brackets, OBJECT_LAYERS.edges, OBJECT_LAYERS.lines] : [...shaded, OBJECT_LAYERS.brackets, OBJECT_LAYERS.lines];
}

const center = new Vector3();
const sameLooks = (a: readonly (Material | undefined)[], b: readonly (Material | undefined)[]) => a.length === b.length && a.every((look, index) => look === b[index]);
const phong = (flatShading: boolean) => new MeshPhongMaterial({
  side: DoubleSide, flatShading, shininess: 30, specular: 0x2a2a2a, combine: MixOperation,
  // Pushed back a little, so wire edges drawn over the faces win the depth test.
  polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
});

export class SceneObjects {
  readonly root = new Group();
  readonly #entries = new Map<string, Entry>();
  readonly #bracketMaterial = new LineBasicMaterial({ color: SELECTION_COLOR });
  readonly #textures: MapTextures;
  /** The scene's sky that #environment shows, or none for the studio gradient. */
  #sky: Sky | undefined;
  #environment = skyCube(STUDIO_SKY);
  #reach = 0;

  /** `onChange` runs when something changed by itself, as when a picture has decoded. */
  constructor(onChange?: () => void) {
    this.#textures = new MapTextures({ size: VIEWPORT_MAP_SIZE, onReady: () => {
      for (const entry of this.#entries.values()) this.#setColors(entry);
      onChange?.();
    } });
  }

  /** How far from the origin the shown objects extend. */
  get reach(): number { return this.#reach; }
  get size(): number { return this.#entries.size; }

  /**
   * Brings the objects in line with the scene and says whether anything changed; an unchanged node costs one
   * comparison. The objects in `checker` show a checker in place of their materials.
   */
  sync(scene: Scene, selection: readonly string[], checker: ReadonlySet<string> = NONE): boolean {
    const selected = new Set(selection);
    const materials = new Map(scene.materials.map((material) => [material.id, material]));
    const shown = new Set<string>();
    let changed = false;
    if (!sameSky(scene.environment.sky, this.#sky)) {
      this.#sky = scene.environment.sky;
      this.#environment.dispose();
      this.#environment = skyCube(this.#sky ?? STUDIO_SKY);
      for (const entry of this.#entries.values()) this.#setColors(entry);
      changed = true;
    }
    for (const node of scene.nodes) {
      if (!isGeometry(node) || node.hidden) continue;
      shown.add(node.id);
      const isSelected = selected.has(node.id);
      const looks = materialLooks(node.material === undefined ? undefined : materials.get(node.material), materials);
      // An object whose parent moved keeps its node but not its matrix.
      const matrix = geometryMatrix(scene, node.id);
      const entry = this.#entries.get(node.id);
      // A skinned or warped mesh, or a particle system, changes as the scene does, whether or not its own node changed.
      const drawn = actedOn(node) ? worldMesh(scene, node, evaluateNode(node).mesh) : undefined;
      if (!entry) {
        this.#entries.set(node.id, this.#create(node, matrix, looks, isSelected, drawn, checker.has(node.id)));
        changed = true;
        continue;
      }
      const checkered = checker.has(node.id);
      if (entry.node === node && entry.matrix === matrix && entry.selected === isSelected && sameLooks(entry.looks, looks) && entry.drawn === drawn && entry.checkered === checkered) continue;
      const previous = entry.node, regroup = entry.looks.length !== looks.length;
      entry.node = node;
      entry.selected = isSelected;
      entry.checkered = checkered;
      entry.looks = looks;
      if (!sameBase(previous, node) || previous.modifiers !== node.modifiers || entry.drawn !== drawn || regroup) { entry.drawn = drawn; this.#setGeometry(entry); }
      if (entry.matrix !== matrix) {
        entry.matrix = matrix;
        this.#setMatrix(entry);
      }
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
      this.#textures.keep(new Set([...this.#entries.values()].flatMap((entry) => entry.textures)));
    }
    return changed;
  }

  dispose(): void {
    for (const entry of this.#entries.values()) this.#dispose(entry);
    this.#entries.clear();
    this.#bracketMaterial.dispose();
    this.#textures.dispose();
    this.#environment.dispose();
  }

  #create(node: GeometryNode, matrix: Matrix4, looks: readonly (Material | undefined)[], selected: boolean, drawn: PolyMesh | undefined, checkered: boolean): Entry {
    const shaded = new BufferGeometry();
    const lines = new BufferGeometry();
    const group = new Group();
    group.matrixAutoUpdate = false;
    const entry: Entry = {
      node, drawn, matrix, looks, textures: [], selected, checkered, bounds: { min: [0, 0, 0], max: [0, 0, 0] }, shaped: false, reach: 0, group,
      smooth: new Mesh(shaded, [phong(false)]), facets: new Mesh(shaded, [phong(true)]),
      wire: new LineSegments(lines, new LineBasicMaterial()), edges: new LineSegments(lines, new LineBasicMaterial()),
      brackets: new LineSegments(new BufferGeometry(), this.#bracketMaterial),
      lines: new LineSegments(new BufferGeometry(), new LineBasicMaterial()),
    };
    entry.smooth.layers.set(OBJECT_LAYERS.smooth);
    entry.facets.layers.set(OBJECT_LAYERS.facets);
    entry.wire.layers.set(OBJECT_LAYERS.wire);
    entry.edges.layers.set(OBJECT_LAYERS.edges);
    entry.brackets.layers.set(OBJECT_LAYERS.brackets);
    entry.lines.layers.set(OBJECT_LAYERS.lines);
    group.add(entry.smooth, entry.facets, entry.wire, entry.edges, entry.brackets, entry.lines);
    this.#setGeometry(entry);
    this.#setMatrix(entry);
    this.#setColors(entry);
    this.root.add(group);
    return entry;
  }

  /** New geometries rather than resized attributes, as three.js keeps buffers per attribute object. */
  #setGeometry(entry: Entry): void {
    const evaluation = evaluateNode(entry.node);
    const mesh = entry.drawn ?? evaluation.mesh;
    const shaded = shadedGeometry(mesh, entry.looks.length);
    entry.smooth.geometry.dispose();
    entry.smooth.geometry = shaded;
    entry.facets.geometry = shaded;
    const lines = lineGeometry(mesh);
    entry.wire.geometry.dispose();
    entry.wire.geometry = lines;
    entry.edges.geometry = lines;
    entry.lines.geometry.dispose();
    entry.lines.geometry = new BufferGeometry();
    if (evaluation.shape) entry.lines.geometry.setAttribute("position", new BufferAttribute(linePairs(evaluation.shape.lines), 3));
    entry.lines.geometry.computeBoundingSphere();
    entry.shaped = evaluation.shape !== undefined;
    // A skinned mesh's or a particle system's brackets go round what the scene makes of it, as drawn.
    const drawnBounds = entry.drawn && vertexCount(entry.drawn) > 0 ? meshBounds(entry.drawn) : undefined;
    entry.bounds = (entry.drawn ? drawnBounds : nodeBounds(entry.node)) ?? { min: [0, 0, 0], max: [0, 0, 0] };
    entry.brackets.geometry.dispose();
    entry.brackets.geometry = bracketGeometry(entry.bounds);
    this.#measure(entry);
  }

  #setMatrix(entry: Entry): void {
    entry.group.matrix.copy(entry.matrix);
    entry.group.matrixWorldNeedsUpdate = true;
    this.#measure(entry);
  }

  #setColors(entry: Entry): void {
    const { node, selected } = entry;
    const color = node.frozen ? FROZEN_COLOR : node.color;
    // One Phong material per look, the faces of each drawn with it (see shadedGeometry's groups).
    for (const [list, flat] of [[entry.smooth.material, false], [entry.facets.material, true]] as const) {
      while (list.length > entry.looks.length) list.pop()!.dispose();
      while (list.length < entry.looks.length) list.push(phong(flat));
      entry.looks.forEach((look, index) => {
        const surface = node.frozen || entry.checkered ? undefined : look;
        if (surface) phongLook(surface, list[index]!, this.#textures, this.#environment);
        else plainLook(entry.checkered && !node.frozen ? 0xffffff : color, list[index]!);
        if (entry.checkered && !node.frozen) setTexture(list[index]!, "map", checkerTexture());
      });
    }
    entry.textures = node.frozen || entry.checkered ? [] : entry.looks.flatMap((surface) => (surface ? MAP_SLOTS.flatMap((slot) => this.#textures.key(surface, slot) ?? []) : []));
    entry.wire.material.color.setHex(selected ? SELECTION_COLOR : color);
    entry.lines.material.color.setHex(selected ? SELECTION_COLOR : color);
    if (selected) entry.edges.material.color.setHex(SELECTION_COLOR);
    else entry.edges.material.color.setHex(color).multiplyScalar(EDGE_SHADE);
    entry.brackets.visible = selected && !entry.shaped;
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
    entry.lines.geometry.dispose();
    for (const material of [...entry.smooth.material, ...entry.facets.material, entry.wire.material, entry.edges.material, entry.lines.material]) material.dispose();
  }
}

const PLAIN = { shininess: 30, specular: 0x2a2a2a } as const;

/** An object without a material: its wire colour with a soft highlight. */
const NONE: ReadonlySet<string> = new Set();
let checker: DataTexture | undefined;
/** The checker of Checker in Viewports: eight dark and light squares a side over the 0-1 square, made once. */
function checkerTexture(): DataTexture {
  if (checker) return checker;
  const data = new Uint8Array(16);
  [0, 1, 1, 0].forEach((light, at) => data.set(light ? [235, 235, 235, 255] : [64, 64, 64, 255], at * 4));
  checker = new DataTexture(data, 2, 2, RGBAFormat);
  checker.magFilter = NearestFilter;
  checker.minFilter = NearestFilter;
  checker.wrapS = checker.wrapT = RepeatWrapping;
  checker.repeat.set(4, 4);
  checker.colorSpace = SRGBColorSpace;
  checker.needsUpdate = true;
  return checker;
}

function plainLook(color: number, target: MeshPhongMaterial): void {
  target.color.setHex(color);
  target.specular.setHex(PLAIN.specular);
  target.shininess = PLAIN.shininess;
  target.emissive.setHex(0);
  for (const slot of TEXTURE_SLOTS) setTexture(target, slot, undefined);
  setOpacity(target, 1);
  target.alphaTest = 0;
}

const diffuse = new Color();
const WHITE = new Color(0xffffff);
const TEXTURE_SLOTS = ["map", "emissiveMap", "bumpMap", "normalMap", "alphaMap", "envMap"] as const;

/** three.js bump scale for a material's Bump amount. */
export const bumpScale = (material: Material) => (num(material.params, MAP_AMOUNTS.bump.key) / 100) * BUMP_SCALE;

/**
 * A Phong approximation of a material: metals lose diffuse colour and tint their highlights; maps come from
 * `textures` (all but Glossiness and Metalness, which only renders show), and reflections mirror `environment`.
 */
export function phongLook(material: Material, target: MeshPhongMaterial, textures?: MapTextures, environment?: CubeTexture): void {
  const look = physical(material.params);
  const map = textures?.channel(material, "diffuse"), glow = textures?.channel(material, "self_illumination");
  const normal = textures?.channel(material, "normal"), cut = textures?.channel(material, "opacity");
  diffuse.setHex(look.color);
  // A Diffuse Color map already holds the colour under it.
  const base = map ? WHITE : diffuse;
  target.color.copy(base).multiplyScalar(1 - look.metalness * 0.8);
  target.specular.setScalar(look.specularIntensity * 0.5).lerp(diffuse.clone().multiplyScalar(look.specularIntensity), look.metalness);
  // The Blinn exponent that matches a GGX roughness, within what Phong shading shows well.
  target.shininess = Math.min(1000, Math.max(1, 2 / look.roughness ** 4 - 2));
  // A Self-Illumination map gives the glow its colour; a Diffuse Color map tints the diffuse colour's.
  if (glow) target.emissive.copy(WHITE);
  else target.emissive.copy(base).multiplyScalar(look.emissive);
  setTexture(target, "map", map);
  setTexture(target, "emissiveMap", glow ?? (look.emissive > 0 ? map : undefined));
  setTexture(target, "bumpMap", textures?.channel(material, "bump"));
  target.bumpScale = bumpScale(material);
  setTexture(target, "normalMap", normal);
  const strength = num(material.params, MAP_AMOUNTS.normal.key) / 100;
  target.normalScale.set(strength, bool(material.params, NORMAL_FLIP.key) ? -strength : strength);
  setTexture(target, "envMap", look.reflection > 0 ? environment : undefined);
  target.reflectivity = look.reflection;
  const opacity = look.opacity * (1 - SEE_THROUGH * look.refraction);
  setOpacity(target, opacity);
  // An Opacity map cuts the surface away where it is darker than half.
  setTexture(target, "alphaMap", cut);
  target.alphaTest = cut ? opacity / 2 : 0;
}

function setTexture(target: MeshPhongMaterial, slot: (typeof TEXTURE_SLOTS)[number], texture: Texture | undefined): void {
  const next = texture ?? null;
  if (target[slot] === next) return;
  // Gaining or losing a map changes the shader three.js compiles.
  if ((target[slot] === null) !== (next === null)) target.needsUpdate = true;
  (target[slot] as Texture | null) = next;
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
  if (a.type === "spline") return b.type === "spline" && a.shape === b.shape && a.params === b.params;
  if (a.type === "loft") return b.type === "loft" && a.path === b.path && a.sections === b.sections && a.deformations === b.deformations && a.params === b.params;
  if (a.type === "boolean") return b.type === "boolean" && a.operands === b.operands && a.params === b.params;
  if (a.type === "particles") return b.type === "particles" && a.kind === b.kind && a.params === b.params;
  return b.type === a.type && (b.type === "primitive" || b.type === "shape") && a.kind === b.kind && a.params === b.params;
}

/**
 * One vertex per face corner, so smoothing groups can give a shared position different normals. With several
 * looks (a Multi/Sub-Object material's slots), the triangles are ordered by the slot each face's material ID
 * picks, one draw group per slot, so each draws with its own material.
 */
export function shadedGeometry(mesh: PolyMesh, looks = 1): BufferGeometry {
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
  if (mesh.uvs && mesh.uvs.length === corners * 2) geometry.setAttribute("uv", new BufferAttribute(mesh.uvs, 2));
  const triangles = triangulateCorners(mesh);
  if (looks <= 1) {
    geometry.setIndex(new BufferAttribute(triangles, 1));
    geometry.addGroup(0, triangles.length, 0);
  } else {
    // Each face has as many triangles as corners less two, in face order.
    const buckets: number[][] = Array.from({ length: looks }, () => []);
    let at = 0;
    for (let face = 0; face < faceCount(mesh); face += 1) {
      const bucket = buckets[lookSlot(materialId(mesh, face), looks)]!;
      const end = at + (mesh.faceStarts[face + 1]! - mesh.faceStarts[face]! - 2) * 3;
      for (; at < end; at += 1) bucket.push(triangles[at]!);
    }
    const sorted = new Uint32Array(triangles.length);
    let start = 0;
    buckets.forEach((bucket, slot) => { sorted.set(bucket, start); geometry.addGroup(start, bucket.length, slot); start += bucket.length; });
    geometry.setIndex(new BufferAttribute(sorted, 1));
  }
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
