/**
 * What a node looks like: its primitive, shape, editable mesh, editable spline or loft, then each switched-on modifier
 * from the bottom up. A stack carries a shape up until a modifier makes a mesh of it (Extrude, Lathe, Bevel); a
 * mesh modifier above a shape fills the shape flat first. Each node's latest evaluation is kept, so changing one
 * modifier re-evaluates only it and those above it.
 */
import { BOX_MAPPING, mapMesh } from "../geometry/mesh/mapping";
import { unwrapResult } from "../geometry/uv/unwrap";
import { morphMesh } from "../geometry/modifiers/morph";
import { faceCount, meshBounds, vertexCount, type Bounds, type PolyMesh } from "../geometry/mesh/polymesh";
import { MODIFIERS, shapePoints, type ModifierData, type ModifierType } from "../geometry/modifiers/registry";
import { bool, num, text, type ParamValues } from "../geometry/objects/params";
import { booleanMesh, type BooleanOperation } from "../geometry/mesh/csg";
import { transformMatrix } from "./transforms";
import { naturalMapping, primitiveMesh } from "../geometry/objects/primitives";
import { loftMesh, loftOptions } from "../geometry/shapes/loft";
import { interpolationOf, parametricShape } from "../geometry/shapes/parametric";
import { linesBounds, shapePolylines, type Polyline, type Shape } from "../geometry/shapes/spline";
import { fillLines, tubeLines } from "../geometry/shapes/sweeps";
import type { BooleanNode, GeometryNode, LoftNode, StackEntry } from "./nodes";

/** A shape as a stack hands it on: its splines and the polylines its Interpolation makes of them. */
export interface EvaluatedShape { readonly shape: Shape; readonly lines: readonly Polyline[] }

export interface Evaluation {
  /** The mesh the stack ends with; one with no faces while it ends in a shape. */
  readonly mesh: PolyMesh;
  /** The shape the stack ends with, drawn as lines, or nothing once a modifier made a mesh of it. */
  readonly shape?: EvaluatedShape;
  /** What the panel should say about a modifier, by modifier id. */
  readonly notes: ReadonlyMap<string, string>;
  /** Whether the stack still carries a shape above each modifier, by index, so the panel offers what fits there. */
  readonly shapes: readonly boolean[];
  /** What the panel should say about the object at the bottom of the stack, as a loft that has no shape yet. */
  readonly baseNote?: string;
}

type Value = { readonly mesh: PolyMesh } | EvaluatedShape;

interface Chain {
  /** What the stack starts from: the primitive's or shape's parameters, the editable mesh or the splines, by identity. */
  readonly base: object;
  /** An editable spline's parameters, whose Interpolation shapes every polyline. */
  readonly params: ParamValues | undefined;
  readonly entries: readonly StackEntry[];
  /** The value after each entry, and each entry's note. */
  readonly values: readonly Value[];
  readonly notes: readonly (string | undefined)[];
  readonly bytes: number;
}

/** Evaluations by node id, oldest first, within a memory budget. */
const chains = new Map<string, Chain>();
const CHAIN_BYTES = 256 * 1024 * 1024;
let chainBytes = 0;
const NO_NOTES: ReadonlyMap<string, string> = new Map();
export const UNKNOWN_MODIFIER_NOTE = "A modifier from a newer release; it is kept in the file but not applied.";
/** What a stack that ends in a shape shows as a mesh: nothing. */
export const EMPTY_MESH: PolyMesh = { positions: new Float32Array(0), faceStarts: new Uint32Array(1), faceVertices: new Uint32Array(0), smoothing: new Uint32Array(0) };

/** The mesh a node's stack starts from; a shape's is its filled outlines. */
export const baseMesh = (node: GeometryNode): PolyMesh => {
  if (node.type === "mesh") return node.mesh;
  if (node.type === "primitive") return primitiveMesh(node.kind, node.params);
  if (node.type === "loft") return loftBase(node).mesh;
  if (node.type === "boolean") return booleanBase(node).mesh;
  // A particle system's own mesh is empty: its particles depend on the frame and the warps (see hierarchy/world.ts).
  if (node.type === "particles") return EMPTY_MESH;
  return fillLines(baseShape(node).lines);
};

// By operands, then parameters: copies share their operands but may each have their own operation.
const booleans = new WeakMap<object, WeakMap<ParamValues, { readonly mesh: PolyMesh; readonly note?: string }>>();
/** A boolean's mesh: its operands, each as its own stack makes it and placed in the boolean's space, combined by its Operation. */
export function booleanBase(node: BooleanNode): { readonly mesh: PolyMesh; readonly note?: string } {
  let byParams = booleans.get(node.operands);
  if (!byParams) { byParams = new WeakMap(); booleans.set(node.operands, byParams); }
  const hit = byParams.get(node.params);
  if (hit) return hit;
  const place = (operand: GeometryNode) => {
    const matrix = transformMatrix(operand.transform);
    if (operand.offset) matrix.multiply(transformMatrix(operand.offset));
    return { mesh: evaluateNode(operand).mesh, matrix: matrix.elements };
  };
  const made = booleanMesh([place(node.operands[0]), place(node.operands[1])], text(node.params, "operation") as BooleanOperation);
  const result = { mesh: made.mesh ?? EMPTY_MESH, ...(made.note ? { note: made.note } : {}) };
  byParams.set(node.params, result);
  return result;
}

const lofts = new WeakMap<object, { readonly node: Pick<LoftNode, "sections" | "deformations" | "params">; readonly result: { mesh: PolyMesh; note?: string } }>();
/** A loft's mesh, made once per path, set of sections, deformations and parameters. */
export function loftBase(node: LoftNode): { readonly mesh: PolyMesh; readonly note?: string } {
  const hit = lofts.get(node.path);
  if (hit && hit.node.sections === node.sections && hit.node.deformations === node.deformations && hit.node.params === node.params) return hit.result;
  const result = loftMesh(node.path.shape, node.sections, loftOptions(node.params, node.deformations));
  lofts.set(node.path, { node, result });
  return result;
}

const lineCache = new WeakMap<Shape, { readonly params: ParamValues; readonly lines: readonly Polyline[] }>();
/** A shape with its polylines, made once per shape and set of parameters. */
function withLines(shape: Shape, params: ParamValues): EvaluatedShape {
  let hit = lineCache.get(shape);
  if (hit?.params !== params) {
    hit = { params, lines: shapePolylines(shape, interpolationOf(params)) };
    lineCache.set(shape, hit);
  }
  return { shape, lines: hit.lines };
}

/** The shape a shape node's stack starts from. */
export function baseShape(node: Extract<GeometryNode, { type: "shape" | "spline" }>): EvaluatedShape {
  return withLines(node.type === "shape" ? parametricShape(node.kind, node.params) : node.shape, node.params);
}

const mapped = new WeakMap<PolyMesh, PolyMesh>();
/** A mesh with mapping coordinates: the base's natural ones (box mapping for editable meshes), kept per mesh. */
function withMapping(mesh: PolyMesh, node?: GeometryNode): PolyMesh {
  let out = mapped.get(mesh);
  if (!out) {
    out = mapMesh(mesh, node && node.type === "primitive" ? naturalMapping(node.kind) : BOX_MAPPING);
    mapped.set(mesh, out);
  }
  return out;
}

function applyModifier(type: ModifierType, value: Value, params: ParamValues, nodeParams: ParamValues, data: ModifierData): { value: Value; note: string | undefined } {
  if ("shape" in value) {
    if (!type.shape) {
      const result = type.apply(fillLines(value.lines), params, data);
      return { value: { mesh: result.mesh }, note: result.note };
    }
    const result = type.shape(value, params, data);
    return { value: "shape" in result ? withLines(result.shape, nodeParams) : { mesh: result.mesh }, note: result.note };
  }
  const result = type.apply(value.mesh, params, data);
  return { value: { mesh: result.mesh }, note: result.note };
}

/**
 * Every evaluated mesh has mapping coordinates: the base brings its natural ones, deformers carry them, a UVW
 * Map sets them, and a stack that dropped them (MeshSmooth does, a shape made into a mesh never had them) ends
 * with box mapping.
 */
/** What a node's stack starts from: its shape, or its mesh with the mapping its kind brings. */
const baseValue = (node: GeometryNode): Value => (node.type === "shape" || node.type === "spline" ? baseShape(node) : { mesh: withMapping(baseMesh(node), node) });

export function evaluateNode(node: GeometryNode): Evaluation {
  const base = baseValue(node);
  const key = node.type === "mesh" ? node.mesh : node.type === "spline" ? node.shape : node.type === "loft" || node.type === "boolean" ? baseMesh(node) : node.params;
  const baseNote = node.type === "loft" ? loftBase(node).note : node.type === "boolean" ? booleanBase(node).note : undefined;
  const params = node.type === "spline" ? node.params : undefined;
  if (node.modifiers.length === 0) return finish(base, NO_NOTES, [], baseNote);
  const previous = chains.get(node.id);
  // Keep the longest unchanged bottom part of the stack: entries are immutable, so identity means unchanged.
  let reuse = 0;
  if (previous && previous.base === key && previous.params === params) {
    while (reuse < node.modifiers.length && reuse < previous.entries.length && previous.entries[reuse] === node.modifiers[reuse]) reuse += 1;
  }
  const values = previous ? previous.values.slice(0, reuse) : [];
  const notes = previous ? previous.notes.slice(0, reuse) : [];
  let current = reuse > 0 ? values[reuse - 1]! : base;
  for (let index = reuse; index < node.modifiers.length; index += 1) {
    const entry = node.modifiers[index]!;
    let note: string | undefined;
    if (entry.type === "foreign") note = UNKNOWN_MODIFIER_NOTE;
    else if (entry.enabled && entry.kind === "unwrap") {
      // Unwrap UVW keeps its coordinates in its entry, which the registry's modifiers never see.
      const result = unwrapResult(meshOf(current), entry.uvs, entry.uvsTopology);
      current = { mesh: result.mesh };
      note = result.note;
    }
    else if (entry.enabled && entry.kind === "morph") {
      // Morph keeps its channels in its entry too.
      const result = morphMesh("shape" in current ? fillLines(current.lines) : current.mesh, entry.channels, entry.params);
      current = { mesh: result.mesh };
      note = result.note;
    }
    else if (entry.enabled) ({ value: current, note } = applyModifier(MODIFIERS[entry.kind], current, entry.params, "params" in node ? node.params : {}, entry));
    values.push(current);
    notes.push(note);
  }
  remember(node.id, { base: key, params, entries: node.modifiers, values, notes, bytes: chainSize(base, values) });
  const byId = new Map<string, string>();
  node.modifiers.forEach((entry, index) => { if (notes[index]) byId.set(entry.id, notes[index]!); });
  return finish(current, byId, values.map((value) => "shape" in value), baseNote);
}

function finish(value: Value, notes: ReadonlyMap<string, string>, shapes: readonly boolean[], baseNote?: string): Evaluation {
  const note = baseNote ? { baseNote } : {};
  if ("shape" in value) return { mesh: EMPTY_MESH, shape: value, notes, shapes, ...note };
  return { mesh: value.mesh.uvs ? value.mesh : withMapping(value.mesh), notes, shapes, ...note };
}

export const nodeMesh = (node: GeometryNode): PolyMesh => evaluateNode(node).mesh;

/** What reaches a modifier from below, as a mesh with its mapping coordinates (a shape filled flat, box mapped): what Unwrap UVW edits. */
const meshOf = (value: Value): PolyMesh => {
  const mesh = "shape" in value ? fillLines(value.lines) : value.mesh;
  return mesh.uvs ? mesh : withMapping(mesh);
};

/** What the stack hands modifier `modifierId` of `node`, read from the chain the whole stack keeps, so asking leaves that chain in place. */
function valueBefore(node: GeometryNode, modifierId: string): Value {
  const index = node.modifiers.findIndex((entry) => entry.id === modifierId);
  if (index <= 0) return baseValue(node);
  evaluateNode(node);
  return chains.get(node.id)!.values[index - 1]!;
}

/** The mesh the stack hands modifier `modifierId` of `node`, with its mapping coordinates. */
export const stackInput = (node: GeometryNode, modifierId: string): PolyMesh => meshOf(valueBefore(node, modifierId));

/** The points a deformer there moves: the mesh's vertices, or a shape's knots and handle ends. */
export function stackPoints(node: GeometryNode, modifierId: string): Float32Array {
  const value = valueBefore(node, modifierId);
  return "shape" in value ? shapePoints(value.shape) : value.mesh.positions;
}

const tubes = new WeakMap<readonly Polyline[], { readonly params: ParamValues; readonly mesh: PolyMesh }>();
/**
 * What renders and exports show of a node: its mesh, or for a shape with Renderable on, the tubes its lines make,
 * Thickness across; undefined when it shows nothing there.
 */
export function renderMesh(node: GeometryNode): PolyMesh | undefined {
  const evaluation = evaluateNode(node);
  if (!evaluation.shape) return faceCount(evaluation.mesh) > 0 ? evaluation.mesh : undefined;
  if ((node.type !== "shape" && node.type !== "spline") || !bool(node.params, "renderable")) return undefined;
  const { lines } = evaluation.shape;
  let hit = tubes.get(lines);
  if (hit?.params !== node.params) {
    hit = { params: node.params, mesh: withMapping(tubeLines(lines, num(node.params, "thickness"), num(node.params, "sides"), num(node.params, "angle"))) };
    tubes.set(lines, hit);
  }
  return faceCount(hit.mesh) > 0 ? hit.mesh : undefined;
}

/** The box round what a node shows, in its geometry's own space: its mesh, or its shape's lines; undefined when it shows nothing. */
export function nodeBounds(node: GeometryNode): Bounds | undefined {
  const evaluation = evaluateNode(node);
  if (evaluation.shape) return linesBounds(evaluation.shape.lines);
  return vertexCount(evaluation.mesh) > 0 ? meshBounds(evaluation.mesh) : undefined;
}

function remember(id: string, chain: Chain): void {
  const old = chains.get(id);
  if (old) { chains.delete(id); chainBytes -= old.bytes; }
  chains.set(id, chain);
  chainBytes += chain.bytes;
  for (const [key, entry] of chains) {
    if (chainBytes <= CHAIN_BYTES || key === id) break;
    chains.delete(key);
    chainBytes -= entry.bytes;
  }
}

/** Bytes the chain adds beyond the cached base: new positions always, topology only where it changed, and shapes' polylines. */
function chainSize(base: Value, values: readonly Value[]): number {
  let bytes = 0;
  let below = base;
  for (const value of values) {
    if (value !== below) {
      if ("shape" in value) bytes += value.lines.reduce((total, line) => total + line.points.byteLength, 0);
      else {
        const under = "mesh" in below ? below.mesh : undefined;
        if (value.mesh.positions !== under?.positions) bytes += value.mesh.positions.byteLength;
        if (value.mesh.faceVertices !== under?.faceVertices) bytes += value.mesh.faceVertices.byteLength + value.mesh.faceStarts.byteLength + value.mesh.smoothing.byteLength;
      }
    }
    below = value;
  }
  return bytes;
}
