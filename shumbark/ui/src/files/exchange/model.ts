/**
 * What the importers read, and how it joins a scene. A reader turns a file into an ImportedModel in the
 * file's own axes and units; placing it turns the axes and scale into the scene's, gives each object an
 * id, a name, a wire colour and its material, and keeps each object's transform where the file has one,
 * and its link to the object it hangs from where the file keeps a tree. Imported files are untrusted:
 * readers check every count and index, and placed meshes pass the same checks a scene file's meshes do.
 */
import { Matrix4, Quaternion, Vector3 } from "three";
import { CAMERA_PARAMS, DUMMY_PARAMS, keepSpotCone, LIGHT_PARAMS, type LightKind } from "../../document/lights";
import { MAX_MATERIALS, MATERIAL_PARAMS, nextMaterialId, nextMaterialName, type Material } from "../../document/materials";
import {
  COORDINATE_LIMIT, fileCoordinate, fileScale, IDENTITY, MAX_NODES, nextNodeId, nextNodeName, SCALE_RANGE, tidy, WIRE_COLORS,
  MAX_SPLINE_KNOTS, isObject, type CameraNode, type DummyNode, type LightNode, type MeshNode, type SceneNode, type SplineNode, type Transform, type Vec3,
} from "../../document/nodes";
import type { NodeAnimation, Track } from "../../document/animation";
import type { Scene } from "../../document/scene";
import { matrixTransform, rotationDegrees, transformMatrix } from "../../document/transforms";
import { DEFAULT_ENVELOPE, MAX_SKIN_BONES } from "../../hierarchy/skin";
import { checkMesh, MAX_MESH_CORNERS, MAX_MESH_VERTICES, MeshDataError } from "../scene/meshes";
import { defaults, fitParam, type ParamSpec, type ParamValues } from "../../geometry/objects/params";
import { faceCount, meshBounds, transformMesh, type PolyMesh } from "../../geometry/mesh/polymesh";
import { SHAPE_PARAMS } from "../../geometry/shapes/parametric";
import { knotCount, linesBounds, shapePolylines, transformShape, type Shape } from "../../geometry/shapes/spline";

export class ExchangeError extends Error {}

export type UpAxis = "y" | "z";

/** Where an animated object stands in file space at a moment of the file's animation, in seconds. */
export type MovingMatrix = (seconds: number) => Matrix4;
/**
 * A mesh the file's bones bend: its bones, as objects of the model, each with its inverse bind matrix (file space
 * to the bone's own space where the mesh was bound), and for each vertex four bones (by their place) and their shares.
 */
export interface ImportedSkin { readonly joints: readonly number[]; readonly inverse: readonly Matrix4[]; readonly bones: Uint16Array; readonly amounts: Float32Array }
export interface ImportedMesh {
  readonly kind: "mesh";
  readonly name: string;
  readonly mesh: PolyMesh;
  /** Object to file space; absent when the file stores no transforms, as OBJ and STL do not. */
  readonly matrix?: Matrix4;
  /** Into the model's materials. */
  readonly material?: number;
  /** The earlier object it hangs from, by index, where the file keeps a tree. */
  readonly parent?: number;
  readonly worldAt?: MovingMatrix;
  readonly skin?: ImportedSkin;
}
/** A light shines, and a camera looks, along the local -Z axis of its matrix. */
export interface ImportedLight { readonly kind: "light"; readonly name: string; readonly light: LightKind; readonly params: ParamValues; readonly matrix: Matrix4; readonly parent?: number; readonly worldAt?: MovingMatrix }
export interface ImportedCamera { readonly kind: "camera"; readonly name: string; readonly params: ParamValues; readonly matrix: Matrix4; readonly parent?: number; readonly worldAt?: MovingMatrix }
/** A node of the file's tree with nothing of its own to show, which others hang from (or a bone a skin bends with): it becomes a dummy. */
export interface ImportedDummy { readonly kind: "dummy"; readonly name: string; readonly matrix: Matrix4; readonly parent?: number; readonly worldAt?: MovingMatrix }
/** A drawing's shape, its knots in file space: it becomes an editable spline. */
export interface ImportedShape { readonly kind: "shape"; readonly name: string; readonly shape: Shape; readonly parent?: number }
export type ImportedObject = ImportedMesh | ImportedLight | ImportedCamera | ImportedDummy | ImportedShape;
export interface ImportedMaterial {
  readonly name: string;
  readonly params: ParamValues;
  /** Set for the stand-in materials exports write for objects without one: the object gets this wire colour instead. */
  readonly wireColor?: number;
}

export interface ImportedModel {
  /** What the file is, as the Import dialog names it. */
  readonly format: string;
  readonly objects: readonly ImportedObject[];
  readonly materials: readonly ImportedMaterial[];
  /** The up axis files of this format usually have; the Import dialog starts from it. */
  readonly up: UpAxis;
  /** What the reader left out, said once each. */
  readonly notes: readonly string[];
  /** How long the file's animation runs, in seconds, when its objects move (see `worldAt`). */
  readonly duration?: number;
}

export interface ImportOptions { readonly up: UpAxis; readonly scale: number }
export const IMPORT_SCALE_RANGE = { min: 1e-6, max: 1e6 } as const;

/** File axes to scene axes: Y up turns into Z up by a quarter turn about X, (x, y, z) becoming (x, -z, y). */
export function conversion(options: ImportOptions): Matrix4 {
  const turn = options.up === "y" ? new Matrix4().makeRotationX(Math.PI / 2) : new Matrix4();
  return turn.multiply(new Matrix4().makeScale(options.scale, options.scale, options.scale));
}

/** Adds the model's objects (and the materials they wear) to the scene; `ids` are the new objects, in file order. */
export function placeModel(scene: Scene, model: ImportedModel, options: ImportOptions): { scene: Scene; ids: string[] } {
  if (!(options.scale >= IMPORT_SCALE_RANGE.min && options.scale <= IMPORT_SCALE_RANGE.max)) throw new ExchangeError("The scale must be between 0.000001 and 1000000.");
  if (scene.nodes.length + model.objects.length > MAX_NODES) throw new ExchangeError(`A scene holds at most ${MAX_NODES} objects.`);
  const convert = conversion(options);
  const nodes = [...scene.nodes];
  const materials = [...scene.materials];
  const materialIds = new Map<number, string>();
  const ids: string[] = [];
  const materialFor = (index: number): string | undefined => {
    const source = model.materials[index];
    if (!source) return undefined;
    let id = materialIds.get(index);
    if (id === undefined) {
      if (materials.length >= MAX_MATERIALS) throw new ExchangeError(`A scene holds at most ${MAX_MATERIALS} materials.`);
      id = nextMaterialId(materials);
      const name = cleanName(source.name) ?? nextMaterialName(materials.map((material) => material.name));
      materials.push({ id, name, params: fitAll(MATERIAL_PARAMS, source.params), extraParams: {}, extra: {} } satisfies Material);
      materialIds.set(index, id);
    }
    return id;
  };
  const cameras: { node: Omit<CameraNode, "params">; params: ParamValues; world: Matrix4 }[] = [];
  // Each placed object's world matrix, for what hangs from it; meshes whose matrix went into their vertices (a shear).
  const worlds: Matrix4[] = [];
  const meshes: { mesh: PolyMesh; world: Matrix4 }[] = [];
  const baked = new Set<number>();
  for (const [at, object] of model.objects.entries()) {
    const id = nextNodeId(nodes);
    if (object.parent !== undefined && !(Number.isSafeInteger(object.parent) && object.parent >= 0 && object.parent < at)) throw new ExchangeError("The file's objects hang from each other out of order.");
    const above = object.parent === undefined ? undefined : { id: ids[object.parent]!, world: worlds[object.parent]! };
    const link = above ? { parent: above.id } : {};
    // What the object's transform must be under its parent to stand where the file puts it.
    const under = (matrix: Matrix4) => {
      const world = convert.clone().multiply(matrix);
      return above ? above.world.clone().invert().multiply(world) : world;
    };
    const placedAt = (transform: Transform) => (above ? above.world.clone() : new Matrix4()).multiply(transformMatrix(transform));
    if (object.kind === "mesh") {
      const placed = placeMesh(object.mesh, object.matrix && under(object.matrix), object.matrix ? undefined : convert);
      try {
        checkMesh(placed.mesh, object.name);
      } catch (error) {
        throw new ExchangeError(error instanceof MeshDataError ? error.message : `The mesh of ${object.name} is malformed.`);
      }
      const wire = object.material === undefined ? undefined : model.materials[object.material]?.wireColor;
      const material = object.material === undefined || wire !== undefined ? undefined : materialFor(object.material);
      const node: MeshNode = {
        type: "mesh", id, name: cleanName(object.name) ?? nextNodeName(nodes, "Object"), mesh: placed.mesh, transform: placed.transform,
        color: wire ?? WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!, hidden: false, frozen: false, modifiers: [], ...(material ? { material } : {}), ...link, extra: {},
      };
      nodes.push(node);
      worlds[at] = placedAt(node.transform);
      meshes.push({ mesh: node.mesh, world: worlds[at]! });
      if (object.matrix && placed.transform === IDENTITY) baked.add(at);
    } else if (object.kind === "shape") {
      const node = placeShape(object.shape, convert, { id, name: cleanName(object.name) ?? nextNodeName(nodes, "Shape"), color: WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!, link });
      nodes.push(node);
      worlds[at] = placedAt(node.transform);
    } else if (object.kind === "dummy") {
      const local = under(object.matrix);
      const node: DummyNode = {
        type: "dummy", id, name: cleanName(object.name) ?? nextNodeName(nodes, "Dummy"), params: fitAll(DUMMY_PARAMS, {}), transform: decompose(local) ?? placement(local),
        hidden: false, frozen: false, ...link, extraParams: {}, extra: {},
      };
      nodes.push(node);
      worlds[at] = placedAt(node.transform);
    } else {
      const transform = placement(under(object.matrix));
      const common = { id, transform, hidden: false, frozen: false, ...link, extraParams: {}, extra: {} };
      worlds[at] = placedAt(transform);
      if (object.kind === "light") {
        const fitted = fitAll(LIGHT_PARAMS[object.light], object.params);
        const node: LightNode = { type: "light", ...common, kind: object.light, name: cleanName(object.name) ?? nextNodeName(nodes, "Light"),
          params: object.light === "spot" ? keepSpotCone(fitted, "falloff") : fitted };
        nodes.push(node);
      } else {
        const node = { type: "camera" as const, ...common, name: cleanName(object.name) ?? nextNodeName(nodes, "Camera") };
        cameras.push({ node, world: worlds[at]!, params: { ...object.params, ...(typeof object.params.target_distance === "number" ? { target_distance: object.params.target_distance * options.scale } : {}) } });
        nodes.push({ ...node, params: {} });
      }
    }
    ids.push(id);
  }
  // A camera that came without a target distance looks at the middle of the imported geometry.
  const middle = importedMiddle(meshes);
  for (const { node, params, world } of cameras) {
    const distance = typeof params.target_distance === "number" ? params.target_distance
      : middle ? Math.max(1, new Vector3().setFromMatrixPosition(world).distanceTo(middle)) : undefined;
    const fitted = fitAll(CAMERA_PARAMS, distance === undefined ? params : { ...params, target_distance: distance });
    const at = nodes.findIndex((item) => item.id === node.id);
    nodes[at] = { ...node, params: fitted };
  }
  const placedNode = (at: number) => nodes.findIndex((item) => item.id === ids[at]);
  // Skins: bones by the objects their joints became, each bound where the inverse of its bind matrix stood, and the file's weights.
  for (const [at, object] of model.objects.entries()) {
    if (object.kind !== "mesh" || !object.skin || baked.has(at)) continue;
    const index = placedNode(at), node = nodes[index] as MeshNode, { joints, inverse, bones, amounts } = object.skin;
    if (bones.length !== (node.mesh.positions.length / 3) * 4 || joints.length > MAX_SKIN_BONES) continue;
    nodes[index] = { ...node, skin: {
      bones: joints.map((joint, bone) => ({ node: ids[joint]!, bind: [...convert.clone().multiply(inverse[bone]!.clone().invert()).elements] })),
      bind: [...worlds[at]!.elements], ...DEFAULT_ENVELOPE, weights: { bones, amounts },
    } };
  }
  // Animation: each moving object keyed at every frame of the scene's rate, under its parent as that stands then.
  let end = scene.time.end;
  if (model.duration !== undefined && model.duration > 0) {
    const fps = scene.time.fps, frames = Math.min(MAX_IMPORT_FRAMES, Math.round(model.duration * fps));
    const worldAt = (at: number, frame: number): Matrix4 => {
      const moving = model.objects[at]!;
      return "worldAt" in moving && moving.worldAt ? convert.clone().multiply(moving.worldAt(frame / fps)) : worlds[at]!;
    };
    for (const [at, object] of model.objects.entries()) {
      if (!("worldAt" in object) || !object.worldAt || baked.has(at)) continue;
      const index = placedNode(at), node = nodes[index]!;
      if (!isObject(node)) continue;
      const series: Transform[] = [];
      for (let frame = 0; frame <= frames; frame += 1) {
        const world = worldAt(at, frame);
        const local = object.parent === undefined ? world : worldAt(object.parent, frame).clone().invert().multiply(world);
        const transform = matrixTransform(local, series.at(-1)?.rotation ?? node.transform.rotation);
        series.push(object.kind === "camera" || object.kind === "light" ? { ...transform, scale: [1, 1, 1] } : transform);
      }
      const animation = keysOf(series);
      if (animation) nodes[index] = { ...node, animation } as SceneNode;
    }
    end = Math.max(end, frames);
  }
  return { scene: { ...scene, nodes, materials, ...(end === scene.time.end ? {} : { time: { ...scene.time, end } }) }, ids };
}

/** The most frames an import keys a file's animation at. */
export const MAX_IMPORT_FRAMES = 10000;

/** Transforms at every frame as keys: for each part that changes, linear keys where a straight line would miss by more than a ten-thousandth. */
function keysOf(series: readonly Transform[]): NodeAnimation | undefined {
  const out: Record<string, Track<Vec3>> = {};
  for (const channel of ["position", "rotation", "scale"] as const) {
    const values = series.map((transform) => transform[channel]);
    const close = (value: number, line: number) => Math.abs(value - line) <= 1e-4 * Math.max(1, Math.abs(value));
    if (values.every((value) => value.every((item, axis) => close(item, values[0]![axis]!)))) continue;
    const kept = [0];
    for (let frame = 1; frame < values.length - 1; frame += 1) {
      // Kept unless a line from the last key to the next frame passes every frame between, for at most a thousand frames.
      const from = kept[kept.length - 1]!, a = values[from]!, b = values[frame + 1]!;
      let fits = frame + 1 - from <= 1000;
      for (let between = from + 1; fits && between <= frame; between += 1) {
        const t = (between - from) / (frame + 1 - from);
        fits = values[between]!.every((item, axis) => close(item, a[axis]! + (b[axis]! - a[axis]!) * t));
      }
      if (!fits) kept.push(frame);
    }
    kept.push(values.length - 1);
    out[channel] = kept.map((frame) => ({ frame, value: values[frame]!, inTangent: "linear", outTangent: "linear" }));
  }
  return Object.keys(out).length ? (out as NodeAnimation) : undefined;
}

/** How the Import dialog sums a model up. */
export function describeModel(model: ImportedModel): { meshes: number; polygons: number; lights: number; cameras: number; dummies: number; shapes: number; materials: number } {
  let meshes = 0, polygons = 0, lights = 0, cameras = 0, dummies = 0, shapes = 0;
  const worn = new Set<number>();
  for (const object of model.objects) {
    if (object.kind === "mesh") {
      meshes += 1;
      polygons += faceCount(object.mesh);
      if (object.material !== undefined && model.materials[object.material]?.wireColor === undefined) worn.add(object.material);
    } else if (object.kind === "light") lights += 1;
    else if (object.kind === "dummy") dummies += 1;
    else if (object.kind === "shape") shapes += 1;
    else cameras += 1;
  }
  return { meshes, polygons, lights, cameras, dummies, shapes, materials: worn.size };
}

/**
 * A drawing's shape as an editable spline: its knots turned into the scene's axes and scale, with the pivot in
 * the middle of its box, as the classic importer placed shapes.
 */
function placeShape(shape: Shape, convert: Matrix4, node: { id: string; name: string; color: number; link: { parent?: string } }): SplineNode {
  if (knotCount(shape) > MAX_SPLINE_KNOTS) throw new ExchangeError(`${node.name} has more than ${MAX_SPLINE_KNOTS.toLocaleString("en-US")} knots.`);
  const turned = transformShape(shape, convert);
  const box = linesBounds(shapePolylines(turned, { steps: 0, optimize: true, adaptive: false }));
  const middle = box ? box.min.map((value, axis) => (value + box.max[axis]!) / 2) as [number, number, number] : [0, 0, 0] as [number, number, number];
  const centred = transformShape(turned, new Matrix4().makeTranslation(-middle[0], -middle[1], -middle[2]));
  const reach = centred.splines.flatMap((spline) => spline.knots.flatMap((knot) => [...knot.point, ...knot.in, ...knot.out].map(Math.abs)));
  if (reach.some((value) => !(value <= COORDINATE_LIMIT)) || middle.some((value) => !(Math.abs(value) <= COORDINATE_LIMIT))) throw new ExchangeError(`${node.name} reaches beyond the scene's coordinate range.`);
  return {
    type: "spline", id: node.id, name: node.name, shape: centred, params: defaults(SHAPE_PARAMS), color: node.color,
    transform: { ...IDENTITY, position: [fileCoordinate(middle[0]), fileCoordinate(middle[1]), fileCoordinate(middle[2])] },
    hidden: false, frozen: false, modifiers: [], ...node.link, extraParams: {}, extra: {},
  };
}

/** A name from a file as the scene accepts it, or undefined when nothing printable is left. */
export function cleanName(name: string | undefined): string | undefined {
  const clean = (name ?? "").replace(/[\u0000-\u001f\u007f]/g, " ").replace(/\s+/g, " ").trim().slice(0, 120).trim();
  return clean === "" ? undefined : clean;
}

function fitAll(specs: readonly ParamSpec[], values: ParamValues): ParamValues {
  return Object.fromEntries(specs.map((spec) => [spec.key, fitParam(spec, values[spec.key] ?? spec.default)]));
}

/**
 * `local` places the mesh under its parent; files without transforms give none and get the conversion in their
 * vertices instead, so their objects stand upright, unturned.
 */
function placeMesh(mesh: PolyMesh, local: Matrix4 | undefined, convert: Matrix4 | undefined): { mesh: PolyMesh; transform: Transform } {
  if (!local) return { mesh: transformMesh(mesh, convert ?? new Matrix4()), transform: IDENTITY };
  const transform = decompose(local);
  return transform ? { mesh, transform } : { mesh: transformMesh(mesh, local), transform: IDENTITY };
}

/** The transform a matrix stands for; undefined when it shears or its scale or position is out of a scene file's range. */
export function decompose(matrix: Matrix4): Transform | undefined {
  const position = new Vector3(), rotation = new Quaternion(), scale = new Vector3();
  matrix.decompose(position, rotation, scale);
  const scales = [scale.x, scale.y, scale.z];
  if (!scales.every((value) => Math.abs(value) >= SCALE_RANGE.min && Math.abs(value) <= SCALE_RANGE.max)) return undefined;
  if (!position.toArray().every((value) => Number.isFinite(value) && Math.abs(value) <= COORDINATE_LIMIT)) return undefined;
  const transform: Transform = {
    position: [fileCoordinate(position.x), fileCoordinate(position.y), fileCoordinate(position.z)],
    rotation: rotationDegrees(rotation), scale: [fileScale(scale.x), fileScale(scale.y), fileScale(scale.z)],
  };
  const back = transformMatrix(transform).elements;
  const size = Math.max(1, ...matrix.elements.map(Math.abs));
  return matrix.elements.every((value, index) => Math.abs(value - back[index]!) <= 1e-6 * size) ? transform : undefined;
}

/** Where a light or camera stands and which way it faces; its scale and any shear are dropped. */
function placement(matrix: Matrix4): Transform {
  const position = new Vector3().setFromMatrixPosition(matrix);
  const x = new Vector3(), y = new Vector3(), z = new Vector3();
  matrix.extractBasis(x, y, z);
  // Rebuild a right-handed frame from the view axis and the up axis, as a mirrored one has no rotation.
  z.normalize();
  x.crossVectors(y, z).normalize();
  if (x.lengthSq() < 0.5) x.set(1, 0, 0);
  y.crossVectors(z, x).normalize();
  const rotation = rotationDegrees(new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(x, y, z)));
  return { position: [fileCoordinate(position.x), fileCoordinate(position.y), fileCoordinate(position.z)], rotation, scale: [1, 1, 1] };
}


function importedMiddle(meshes: readonly { mesh: PolyMesh; world: Matrix4 }[]): Vector3 | undefined {
  const low = new Vector3(Infinity, Infinity, Infinity), high = new Vector3(-Infinity, -Infinity, -Infinity);
  const corner = new Vector3();
  for (const { mesh, world: matrix } of meshes) {
    if (faceCount(mesh) === 0) continue;
    const { min, max } = meshBounds(mesh);
    for (let index = 0; index < 8; index += 1) {
      corner.set(index & 1 ? max[0] : min[0], index & 2 ? max[1] : min[1], index & 4 ? max[2] : min[2]).applyMatrix4(matrix);
      low.min(corner);
      high.max(corner);
    }
  }
  return Number.isFinite(low.x) ? low.add(high).multiplyScalar(0.5) : undefined;
}

/** Builds a polygon mesh from a reader's vertices and faces in typed arrays that grow as they fill. */
export class MeshAssembler {
  #positions = new Float32Array(3 * 256);
  #starts = new Uint32Array(257);
  #corners = new Uint32Array(1024);
  #smoothing = new Uint32Array(256);
  #vertexCount = 0;
  #faceCount = 0;
  #cornerCount = 0;
  readonly #face: number[] = [];

  constructor(readonly name: string) {}

  get vertices(): number { return this.#vertexCount; }
  get faces(): number { return this.#faceCount; }

  /** Whether a vertex stands exactly at this (float32) position. */
  isAt(vertex: number, x: number, y: number, z: number): boolean {
    const at = vertex * 3, positions = this.#positions;
    return positions[at] === x && positions[at + 1] === y && positions[at + 2] === z;
  }

  /** Copies a vertex's position into the first three entries of `out`. */
  read(vertex: number, out: Float32Array): void {
    out.set(this.#positions.subarray(vertex * 3, vertex * 3 + 3));
  }

  vertex(x: number, y: number, z: number): number {
    if (this.#vertexCount >= MAX_MESH_VERTICES) throw new ExchangeError(`${this.name} has more vertices than this release can hold (${MAX_MESH_VERTICES}).`);
    if ((this.#vertexCount + 1) * 3 > this.#positions.length) this.#positions = grow(this.#positions, (this.#vertexCount + 1) * 3);
    this.#positions[this.#vertexCount * 3] = x;
    this.#positions[this.#vertexCount * 3 + 1] = y;
    this.#positions[this.#vertexCount * 3 + 2] = z;
    return this.#vertexCount++;
  }

  /** Adds a face of vertex indices; repeated neighbours are dropped, and a face left with fewer than three corners is not added. */
  face(corners: ArrayLike<number>, count: number, smoothing: number): boolean {
    const face = this.#face;
    face.length = 0;
    for (let index = 0; index < count; index += 1) {
      const vertex = corners[index]!;
      if (vertex >= this.#vertexCount) throw new ExchangeError(`A face of ${this.name} refers to a vertex it does not have.`);
      if (face.length === 0 || face[face.length - 1] !== vertex) face.push(vertex);
    }
    if (face.length > 1 && face[0] === face[face.length - 1]) face.pop();
    if (face.length < 3) return false;
    if (this.#cornerCount + face.length > MAX_MESH_CORNERS) throw new ExchangeError(`${this.name} has more polygon corners than this release can hold.`);
    if (this.#cornerCount + face.length > this.#corners.length) this.#corners = grow(this.#corners, this.#cornerCount + face.length);
    if (this.#faceCount + 2 > this.#starts.length) this.#starts = grow(this.#starts, this.#faceCount + 2);
    if (this.#faceCount + 1 > this.#smoothing.length) this.#smoothing = grow(this.#smoothing, this.#faceCount + 1);
    this.#corners.set(face, this.#cornerCount);
    this.#cornerCount += face.length;
    this.#smoothing[this.#faceCount] = smoothing >>> 0;
    this.#faceCount += 1;
    this.#starts[this.#faceCount] = this.#cornerCount;
    return true;
  }

  build(): PolyMesh {
    return {
      positions: this.#positions.slice(0, this.#vertexCount * 3), faceStarts: this.#starts.slice(0, this.#faceCount + 1),
      faceVertices: this.#corners.slice(0, this.#cornerCount), smoothing: this.#smoothing.slice(0, this.#faceCount),
    };
  }
}

function grow<T extends Float32Array | Uint32Array>(array: T, needed: number): T {
  let size = array.length * 2;
  while (size < needed) size *= 2;
  const next = new (array.constructor as new (length: number) => T)(size);
  next.set(array);
  return next;
}

const bits = new Uint32Array(3);
const floats = new Float32Array(bits.buffer);
const rehashBits = new Uint32Array(3);
const rehashFloats = new Float32Array(rehashBits.buffer);

/** Joins exactly equal positions, so triangle soups from STL and glTF become connected meshes. */
export class VertexWelder {
  #table = new Int32Array(1024).fill(-1);
  #count = 0;

  constructor(readonly target: MeshAssembler) {}

  index(x: number, y: number, z: number): number {
    if (this.#count * 2 >= this.#table.length) this.#rehash();
    // Negative zero is zero; positions are compared as the float32 values they are stored as.
    floats[0] = x + 0; floats[1] = y + 0; floats[2] = z + 0;
    const mask = this.#table.length - 1;
    let slot = hash(bits[0]!, bits[1]!, bits[2]!) & mask;
    for (let found = this.#table[slot]!; found >= 0; found = this.#table[slot]!) {
      if (this.target.isAt(found, floats[0]!, floats[1]!, floats[2]!)) return found;
      slot = (slot + 1) & mask;
    }
    const vertex = this.target.vertex(floats[0]!, floats[1]!, floats[2]!);
    this.#table[slot] = vertex;
    this.#count += 1;
    return vertex;
  }

  #rehash(): void {
    const old = this.#table;
    this.#table = new Int32Array(old.length * 2).fill(-1);
    const mask = this.#table.length - 1;
    for (const vertex of old) {
      if (vertex < 0) continue;
      this.target.read(vertex, rehashFloats);
      let slot = hash(rehashBits[0]!, rehashBits[1]!, rehashBits[2]!) & mask;
      while (this.#table[slot]! >= 0) slot = (slot + 1) & mask;
      this.#table[slot] = vertex;
    }
  }
}

const hash = (a: number, b: number, c: number) => (Math.imul(a, 73856093) ^ Math.imul(b, 19349663) ^ Math.imul(c, 83492791)) >>> 0;

/**
 * Whether a corner's normal from a file follows its face's own normal. Readers make a face whose corners all
 * follow it flat (no smoothing group) and any other face smooth, in group 1.
 */
export function follows(fx: number, fy: number, fz: number, nx: number, ny: number, nz: number): boolean {
  const face = Math.hypot(fx, fy, fz), normal = Math.hypot(nx, ny, nz);
  return face === 0 || normal === 0 || (fx * nx + fy * ny + fz * nz) / (face * normal) >= 0.9999;
}

/** What the writers write: each shown object's evaluated mesh in its own space, where it stands in the world and what it wears. */
export interface ExportMesh { readonly name: string; readonly mesh: PolyMesh; readonly matrix: Matrix4; readonly material?: Material; readonly color: number }
export interface ExportCamera { readonly name: string; readonly fov: number; readonly targetDistance: number }
/**
 * The exported objects as the tree they hang in, parents first, for formats that keep one: each with its
 * transform under the nearest exported node above it (or the world), and its mesh or camera, if any, by
 * index. Dummies and group heads are nodes of their own.
 */
export interface ExportNode {
  readonly name: string;
  readonly transform: Transform;
  readonly parent?: number;
  readonly mesh?: number;
  /** Geometry to the node's own space, for a mesh whose pivot was moved apart from it. */
  readonly offset?: Matrix4;
  readonly camera?: number;
}
/** Each node that moves, by index, with its transform at each frame of the time segment (`times` in seconds). */
export interface ExportAnimation { readonly times: readonly number[]; readonly tracks: readonly { readonly node: number; readonly transforms: readonly Transform[] }[] }
/**
 * A skinned object as glTF keeps one, by node: its mesh as the stack makes it (before the bones bend it) and where
 * the skin bound that, its bones as exported nodes with where each stood when bound, and for each vertex the four
 * bones that move it most (by their place in `joints`) with their shares.
 */
export interface ExportSkin {
  readonly node: number;
  readonly mesh: PolyMesh;
  readonly bind: Matrix4;
  readonly joints: readonly number[];
  readonly binds: readonly Matrix4[];
  readonly bones: Uint16Array;
  readonly weights: Float32Array;
}
export interface ExportScene {
  readonly name: string;
  readonly meshes: readonly ExportMesh[];
  readonly cameras: readonly ExportCamera[];
  readonly nodes: readonly ExportNode[];
  /** Width over height of the scene's render size, for exported cameras. */
  readonly aspect: number;
  /** The application and release that wrote the file. */
  readonly generator: string;
  /** For formats that keep them: how the nodes move over the time segment, and the skins that bend meshes. */
  readonly animation?: ExportAnimation;
  readonly skins?: readonly ExportSkin[];
}

/** A number as text with at most `digits` decimals, without float noise or negative zero. */
export function decimal(value: number, digits = 6): string {
  const scale = 10 ** digits;
  const rounded = Math.round(value * scale) / scale;
  return rounded === 0 ? "0" : String(rounded);
}
