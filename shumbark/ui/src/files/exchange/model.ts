/**
 * What the importers read, and how it joins a scene. A reader turns a file into an ImportedModel in the
 * file's own axes and units; placing it turns the axes and scale into the scene's, gives each object an
 * id, a name, a wire colour and its material, and keeps each object's transform where the file has one,
 * and its link to the object it hangs from where the file keeps a tree. Imported files are untrusted:
 * readers check every count and index, and placed meshes pass the same checks a scene file's meshes do.
 */
import { Matrix3, Matrix4, Quaternion, Vector3 } from "three";
import { CAMERA_PARAMS, DUMMY_PARAMS, keepSpotCone, LIGHT_PARAMS, type LightKind } from "../../document/lights";
import { MAX_MATERIALS, MATERIAL_PARAMS, nextMaterialId, nextMaterialName, type Material } from "../../document/materials";
import type { MapSlot, MaterialMap } from "../../textures/maps";
import {
  COORDINATE_LIMIT, fileCoordinate, fileScale, IDENTITY, MAX_NODES, nextNodeId, nextNodeName, SCALE_RANGE, tidy, WIRE_COLORS,
  MAX_SPLINE_KNOTS, isObject, type CameraNode, type DummyNode, type LightNode, type MeshNode, type Modifier, type SceneNode, type SplineNode, type Transform, type Vec3,
} from "../../document/nodes";
import { FRAME_LIMIT, type NodeAnimation, type Track } from "../../document/animation";
import { channelKey, MORPH_PARAMS } from "../../geometry/modifiers/morph";
import type { Scene } from "../../document/scene";
import { matrixTransform, rotationDegrees, transformMatrix } from "../../document/transforms";
import { DEFAULT_ENVELOPE, MAX_SKIN_BONES } from "../../hierarchy/skin";
import { checkMesh, MAX_MESH_CORNERS, MAX_MESH_VERTICES, MeshDataError } from "../scene/meshes";
import { defaults, fitParam, type ParamSpec, type ParamValue, type ParamValues } from "../../geometry/objects/params";
import { faceCount, meshBounds, topologyKey, transformMesh, type PolyMesh } from "../../geometry/mesh/polymesh";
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
/**
 * A mesh's morph targets: each one's name, how far it moves each vertex at full weight (in the mesh's own space), its
 * weight, and how the file's animation moves the weights (all of them, at a moment in seconds).
 */
export interface ImportedMorph {
  readonly names: readonly string[];
  readonly deltas: readonly Float32Array[];
  readonly weights: readonly number[];
  readonly weightsAt?: (seconds: number) => number[];
}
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
  readonly morph?: ImportedMorph;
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
  /** Bitmap maps of the pictures the file carries. */
  readonly maps?: Readonly<Partial<Record<MapSlot, MaterialMap>>>;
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

/**
 * Adds the model's objects (and the materials they wear) to the scene; `ids` are the new objects, in file order,
 * and `notes` what the scene could not keep.
 */
export function placeModel(scene: Scene, model: ImportedModel, options: ImportOptions): { scene: Scene; ids: string[]; notes: string[] } {
  if (!(options.scale >= IMPORT_SCALE_RANGE.min && options.scale <= IMPORT_SCALE_RANGE.max)) throw new ExchangeError("The scale must be between 0.000001 and 1000000.");
  if (scene.nodes.length + model.objects.length > MAX_NODES) throw new ExchangeError(`A scene holds at most ${MAX_NODES} objects.`);
  const convert = conversion(options);
  const nodes = [...scene.nodes];
  const materials = [...scene.materials];
  const materialIds = new Map<number, string>();
  const ids: string[] = [], notes: string[] = [];
  // Each object's node in `nodes`, and ids counted on from the scene's, rather than found by looking through every node.
  const indices: number[] = [];
  let nextId = Number(nextNodeId(nodes).slice(1));
  const materialFor = (index: number): string | undefined => {
    const source = model.materials[index];
    if (!source) return undefined;
    let id = materialIds.get(index);
    if (id === undefined) {
      if (materials.length >= MAX_MATERIALS) throw new ExchangeError(`A scene holds at most ${MAX_MATERIALS} materials.`);
      id = nextMaterialId(materials);
      const name = cleanName(source.name) ?? nextMaterialName(materials.map((material) => material.name));
      // An absorption depth is a distance, so it scales with the model.
      const depth = source.params.absorption_depth;
      const params = typeof depth === "number" ? { ...source.params, absorption_depth: depth * options.scale } : source.params;
      materials.push({ id, name, params: fitAll(MATERIAL_PARAMS, params), ...(source.maps ? { maps: source.maps } : {}), extraParams: {}, extra: {} } satisfies Material);
      materialIds.set(index, id);
    }
    return id;
  };
  const cameras: { node: Omit<CameraNode, "params">; params: ParamValues; world: Matrix4; index: number }[] = [];
  // Each placed object's world matrix, for what hangs from it; meshes whose matrix went into their vertices (a shear).
  const worlds: Matrix4[] = [];
  const meshes: { mesh: PolyMesh; world: Matrix4 }[] = [];
  const baked = new Set<number>();
  for (const [at, object] of model.objects.entries()) {
    const id = `n${nextId++}`;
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
      // Stored meshes keep no mapping coordinates: the file's ride on an Unwrap UVW under any Morph, which keeps
      // them, so that an export finds the Morph at the top of the stack.
      const { uvs, ...stored } = placed.mesh;
      const made = object.morph && morphModifier(object.morph, placed.baked);
      // Moves beyond the scene's reach would keep the scene from opening again.
      const fits = !made || made.channels!.every((channel) => channel.deltas.every((delta) => Math.abs(delta) <= COORDINATE_LIMIT));
      if (!fits) notes.push(`The morph targets of ${object.name} move it beyond the scene's limits and were left out.`);
      const morph = made && fits ? [made] : [];
      const node: MeshNode = {
        type: "mesh", id, name: cleanName(object.name) ?? nextNodeName(nodes, "Object"), mesh: stored, transform: placed.transform,
        color: wire ?? WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!, hidden: false, frozen: false,
        modifiers: [...(uvs ? [unwrapModifier(`m${morph.length + 1}`, uvs, stored)] : []), ...morph], ...(material ? { material } : {}), ...link, extra: {},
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
        cameras.push({ node, world: worlds[at]!, index: nodes.length, params: { ...object.params, ...(typeof object.params.target_distance === "number" ? { target_distance: object.params.target_distance * options.scale } : {}) } });
        nodes.push({ ...node, params: {} });
      }
    }
    ids.push(id);
    indices.push(nodes.length - 1);
  }
  // A camera that came without a target distance looks at the middle of the imported geometry.
  const middle = importedMiddle(meshes);
  for (const { node, params, world, index } of cameras) {
    const distance = typeof params.target_distance === "number" ? params.target_distance
      : middle ? Math.max(1, new Vector3().setFromMatrixPosition(world).distanceTo(middle)) : undefined;
    const fitted = fitAll(CAMERA_PARAMS, distance === undefined ? params : { ...params, target_distance: distance });
    nodes[index] = { ...node, params: fitted };
  }
  const placedNode = (at: number) => indices[at]!;
  // Skins: bones by the objects their joints became, each bound where the inverse of its bind matrix stood, and the
  // file's weights; the envelopes, for vertices those leave without a bone, reach in step with the model's size.
  for (const [at, object] of model.objects.entries()) {
    if (object.kind !== "mesh" || !object.skin || baked.has(at)) continue;
    const index = placedNode(at), node = nodes[index] as MeshNode, { joints, inverse, bones, amounts } = object.skin;
    if (bones.length !== (node.mesh.positions.length / 3) * 4 || joints.length > MAX_SKIN_BONES) continue;
    const binds = joints.map((_, bone) => [...convert.clone().multiply(inverse[bone]!.clone().invert()).elements]);
    // A bind pose beyond the scene's reach would keep the scene from opening again.
    if (!binds.every((bind) => bind.every((value) => Math.abs(value) <= COORDINATE_LIMIT))) {
      notes.push(`The skin of ${object.name} is bound beyond the scene's limits and was left out.`);
      continue;
    }
    const size = worldSize(node.mesh, worlds[at]!);
    nodes[index] = { ...node, skin: {
      bones: joints.map((joint, bone) => ({ node: ids[joint]!, bind: binds[bone]! })),
      bind: [...worlds[at]!.elements], ...(size > 0 ? { inner: size / 50, outer: size / 12 } : DEFAULT_ENVELOPE), weights: { bones, amounts },
    } };
  }
  // Animation, keyed from the time segment's start at every frame of the scene's rate (every few frames for a clip
  // of more than MAX_IMPORT_FRAMES), each object under its parent as that is placed at the frame: what holds still
  // throughout is set rather than keyed. Morph weights become keys of their channels' amounts.
  let end = scene.time.end;
  if (model.duration !== undefined) {
    const { fps, start } = scene.time;
    // A clip runs at most to the last frame a scene keeps.
    const whole = Math.round(model.duration * fps), length = Math.min(whole, FRAME_LIMIT - start);
    if (length < whole) notes.push(`The animation was cut at frame ${FRAME_LIMIT.toLocaleString("en-US")}, the last a scene keeps.`);
    const step = Math.max(1, Math.ceil(length / MAX_IMPORT_FRAMES));
    const frames = Array.from({ length: Math.floor(length / step) + 1 }, (_, at) => at * step);
    if (frames.at(-1) !== length) frames.push(length);
    const indexOf = model.objects.map((_, at) => placedNode(at));
    const moving = model.objects.map((object, at) => !baked.has(at) && "worldAt" in object && object.worldAt !== undefined && isObject(nodes[indexOf[at]!]!));
    const weighing = model.objects.map((object, at) => !baked.has(at) && object.kind === "mesh" && object.morph?.weightsAt !== undefined);
    // Only what moves or is weighed, and what it hangs from, is placed at each frame.
    const placing = model.objects.map(() => false);
    model.objects.forEach((_, at) => {
      if (moving[at] || weighing[at]) for (let up: number | undefined = at; up !== undefined && !placing[up]; up = model.objects[up]!.parent) placing[up] = true;
    });
    const active = placing.flatMap((on, at) => (on ? [at] : []));
    const series = model.objects.map((): Transform[] => []), weights = model.objects.map((): number[][] => []);
    const placedWorlds: Matrix4[] = [];
    for (const frame of active.length ? frames : []) {
      const t = frame / fps;
      for (const at of active) {
        const object = model.objects[at]!, node = nodes[indexOf[at]!]!;
        const above = object.parent === undefined ? new Matrix4() : placedWorlds[object.parent]!;
        let transform = isObject(node) ? node.transform : IDENTITY;
        if (moving[at]) {
          const local = above.clone().invert().multiply(convert.clone().multiply((object as { worldAt: MovingMatrix }).worldAt(t)));
          const made = matrixTransform(local, series[at]!.at(-1)?.rotation ?? transform.rotation);
          transform = object.kind === "camera" || object.kind === "light" ? { ...made, scale: [1, 1, 1] } : made;
          series[at]!.push(transform);
        }
        placedWorlds[at] = above.clone().multiply(transformMatrix(transform));
        if (weighing[at]) weights[at]!.push((object as ImportedMesh).morph!.weightsAt!(t));
      }
    }
    for (const at of active) {
      const index = indexOf[at]!;
      let node = nodes[index]!;
      if (moving[at] && isObject(node)) {
        const { animation, held } = keysOf(series[at]!, frames, start);
        node = { ...node, transform: { ...node.transform, ...held }, ...(animation ? { animation } : {}) } as SceneNode;
      }
      if (weighing[at] && node.type === "mesh") node = withWeightKeys(node, weights[at]!, frames, start);
      nodes[index] = node;
    }
    if (moving.some(Boolean) || weighing.some(Boolean)) end = Math.max(end, start + length);
  }
  return { scene: { ...scene, nodes, materials, ...(end === scene.time.end ? {} : { time: { ...scene.time, end } }) }, ids, notes };
}

/** The diagonal of the box round a mesh as it stands in the world. */
function worldSize(mesh: PolyMesh, world: Matrix4): number {
  if (faceCount(mesh) === 0) return 0;
  const { min, max } = meshBounds(mesh);
  const low = new Vector3(Infinity, Infinity, Infinity), high = new Vector3(-Infinity, -Infinity, -Infinity), corner = new Vector3();
  for (let index = 0; index < 8; index += 1) {
    corner.set(index & 1 ? max[0] : min[0], index & 2 ? max[1] : min[1], index & 4 ? max[2] : min[2]).applyMatrix4(world);
    low.min(corner);
    high.max(corner);
  }
  return high.distanceTo(low);
}

const percent = (weight: number) => Math.min(200, Math.max(-100, weight * 100));

/** A Morph holding a mesh's targets as its channels at the file's weights; `baked`, a matrix put into the mesh's vertices, turns their moves too. */
function morphModifier(morph: ImportedMorph, baked: Matrix4 | undefined): Modifier {
  const linear = baked && new Matrix3().setFromMatrix4(baked);
  const turned = (deltas: Float32Array) => {
    if (!linear) return deltas;
    const out = new Float32Array(deltas.length), move = new Vector3();
    for (let at = 0; at < deltas.length; at += 3) move.fromArray(deltas, at).applyMatrix3(linear).toArray(out, at);
    return out;
  };
  return {
    type: "modifier", id: "m1", kind: "morph", enabled: true, extraParams: {}, extra: {},
    params: { ...defaults(MORPH_PARAMS), ...Object.fromEntries(morph.weights.map((weight, at) => [channelKey(at + 1), percent(weight)])) },
    channels: morph.deltas.map((deltas, at) => ({ slot: at + 1, name: morph.names[at]!, deltas: turned(deltas) })),
  };
}

/** An Unwrap UVW holding a file's mapping coordinates for the faces of `mesh`. */
const unwrapModifier = (id: string, uvs: Float32Array, mesh: PolyMesh): Modifier =>
  ({ type: "modifier", id, kind: "unwrap", enabled: true, params: {}, extraParams: {}, extra: {}, uvs, uvsTopology: topologyKey(mesh) });

/** A Morph's channel amounts from the file's weights at the sampled frames: keyed where they move, set where they hold. */
function withWeightKeys(node: MeshNode, samples: readonly number[][], frames: readonly number[], start: number): MeshNode {
  const at = node.modifiers.findIndex((entry) => entry.type === "modifier" && entry.kind === "morph");
  const morph = node.modifiers[at];
  if (morph?.type !== "modifier" || morph.kind !== "morph" || !morph.channels) return node;
  const tracks: Record<string, Track<ParamValue>> = {};
  let params = morph.params;
  morph.channels.forEach((channel, target) => {
    const values = samples.map((weights) => [percent(weights[target] ?? 0)]);
    const kept = thinned(values, frames);
    if (!kept) params = { ...params, [channelKey(channel.slot)]: values[0]![0]! };
    else tracks[channelKey(channel.slot)] = kept.map((at) => ({ frame: start + frames[at]!, value: values[at]![0]!, inTangent: "linear", outTangent: "linear" }));
  });
  const modifiers = node.modifiers.map((entry, index) => (index === at ? { ...morph, params } : entry));
  if (Object.keys(tracks).length === 0) return { ...node, modifiers };
  return { ...node, modifiers, animation: { ...node.animation, modifiers: { ...node.animation?.modifiers, [morph.id]: tracks } } };
}

/** The most frames an import keys a file's animation at. */
export const MAX_IMPORT_FRAMES = 10000;

/** Transforms at every frame as keys: for each part that changes, linear keys where a straight line would miss by more than a ten-thousandth. */
/** Keys of each channel that moves, at `start` plus the sampled frames; a channel that holds still throughout is `held` at its value instead. */
function keysOf(series: readonly Transform[], frames: readonly number[], start: number): { animation?: NodeAnimation; held: Partial<Record<"position" | "rotation" | "scale", Vec3>> } {
  const out: Record<string, Track<Vec3>> = {}, held: Partial<Record<"position" | "rotation" | "scale", Vec3>> = {};
  for (const channel of ["position", "rotation", "scale"] as const) {
    const values = series.map((transform) => transform[channel]);
    const kept = thinned(values, frames);
    if (!kept) held[channel] = values[0]!;
    else out[channel] = kept.map((at) => ({ frame: start + frames[at]!, value: values[at]!, inTangent: "linear", outTangent: "linear" }));
  }
  return { ...(Object.keys(out).length ? { animation: out as NodeAnimation } : {}), held };
}

/**
 * The samples worth a key: undefined when all stay within a ten-thousandth of the first, else each one a straight
 * line from the last kept sample to the next misses, a key at least every thousand frames.
 */
function thinned(values: readonly (readonly number[])[], frames: readonly number[]): number[] | undefined {
  const close = (value: number, line: number) => Math.abs(value - line) <= 1e-4 * Math.max(1, Math.abs(value));
  if (values.every((value) => value.every((item, axis) => close(item, values[0]![axis]!)))) return undefined;
  const kept = [0];
  for (let at = 1; at < values.length - 1; at += 1) {
    const from = kept[kept.length - 1]!, a = values[from]!, b = values[at + 1]!;
    let fits = frames[at + 1]! - frames[from]! <= 1000;
    for (let between = from + 1; fits && between <= at; between += 1) {
      const t = (frames[between]! - frames[from]!) / (frames[at + 1]! - frames[from]!);
      fits = values[between]!.every((item, axis) => close(item, a[axis]! + (b[axis]! - a[axis]!) * t));
    }
    if (!fits) kept.push(at);
  }
  kept.push(values.length - 1);
  return kept;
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
/** A mesh placed: under a transform where its matrix makes one, else with the matrix put into its vertices (`baked`). */
function placeMesh(mesh: PolyMesh, local: Matrix4 | undefined, convert: Matrix4 | undefined): { mesh: PolyMesh; transform: Transform; baked?: Matrix4 } {
  if (!local) { const baked = convert ?? new Matrix4(); return { mesh: transformMesh(mesh, baked), transform: IDENTITY, baked }; }
  const transform = decompose(local);
  return transform ? { mesh, transform } : { mesh: transformMesh(mesh, local), transform: IDENTITY, baked: local };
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
  /** u and v a corner, once a face has them; faces without them get zeros. */
  #uvs: Float32Array | undefined;
  readonly #faceUvs: number[] = [];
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

  /**
   * Adds a face of vertex indices, with u and v for each corner where the file has them; repeated neighbours are
   * dropped (with their coordinates), and a face left with fewer than three corners is not added.
   */
  face(corners: ArrayLike<number>, count: number, smoothing: number, uvs?: ArrayLike<number>): boolean {
    const face = this.#face, faceUvs = this.#faceUvs;
    face.length = 0;
    faceUvs.length = 0;
    for (let index = 0; index < count; index += 1) {
      const vertex = corners[index]!;
      if (vertex >= this.#vertexCount) throw new ExchangeError(`A face of ${this.name} refers to a vertex it does not have.`);
      if (face.length > 0 && face[face.length - 1] === vertex) continue;
      face.push(vertex);
      if (uvs) faceUvs.push(uvs[index * 2]!, uvs[index * 2 + 1]!);
    }
    if (face.length > 1 && face[0] === face[face.length - 1]) { face.pop(); faceUvs.length = face.length * 2; }
    if (face.length < 3) return false;
    if (this.#cornerCount + face.length > MAX_MESH_CORNERS) throw new ExchangeError(`${this.name} has more polygon corners than this release can hold.`);
    if (this.#cornerCount + face.length > this.#corners.length) this.#corners = grow(this.#corners, this.#cornerCount + face.length);
    if (this.#faceCount + 2 > this.#starts.length) this.#starts = grow(this.#starts, this.#faceCount + 2);
    if (this.#faceCount + 1 > this.#smoothing.length) this.#smoothing = grow(this.#smoothing, this.#faceCount + 1);
    if (uvs) {
      const needed = (this.#cornerCount + face.length) * 2;
      if (!this.#uvs || needed > this.#uvs.length) this.#uvs = this.#uvs ? grow(this.#uvs, needed) : new Float32Array(Math.max(needed, this.#corners.length * 2));
      this.#uvs.set(faceUvs, this.#cornerCount * 2);
    }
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
      ...(this.#uvs ? { uvs: padded(this.#uvs, this.#cornerCount * 2) } : {}),
    };
  }
}

/** The first `length` values, zeros past the end. */
function padded(array: Float32Array, length: number): Float32Array {
  const out = new Float32Array(length);
  out.set(array.subarray(0, Math.min(length, array.length)));
  return out;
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

/**
 * What the writers write: each shown object's evaluated mesh in its own space, where it stands in the world and what
 * it wears; with a Morph at the top of its stack, for formats that keep morph targets, also the mesh the Morph
 * receives and its channels (names, moves per vertex of that mesh, weights from 0 to 1).
 */
export interface ExportMesh { readonly name: string; readonly mesh: PolyMesh; readonly matrix: Matrix4; readonly material?: Material; readonly color: number; readonly morph?: ExportMorph }
export interface ExportMorph { readonly base: PolyMesh; readonly names: readonly string[]; readonly deltas: readonly Float32Array[]; readonly weights: readonly number[] }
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
/**
 * Each node that moves, by index, with its transform at each sampled frame of the time segment (`times` in seconds),
 * and each node whose morph weights move, with its weights at each (one a target, frame after frame).
 */
export interface ExportAnimation {
  readonly times: readonly number[];
  readonly tracks: readonly { readonly node: number; readonly transforms: readonly Transform[] }[];
  readonly weights?: readonly { readonly node: number; readonly values: Float32Array }[];
}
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
