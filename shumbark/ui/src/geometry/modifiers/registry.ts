/** The modifiers this release knows: their labels, parameters with the classic names and defaults, and effects. */
import { mapMesh, type MappingAxis, type MappingType } from "../mesh/mapping";
import { faceCount, MAX_MATERIAL_ID, type PolyMesh } from "../mesh/polymesh";
import { amount, angle, bool, choice, count, flag, length, num, text, type ParamSpec, type ParamValues } from "../objects/params";
import { makeKnot, type Polyline, type Shape, type Vec3 } from "../shapes/spline";
import { bevelLines, extrudeLines, latheLines, type Axis } from "../shapes/sweeps";
import type { MaterialMap } from "../../textures/maps";
import { bend, noise, skew, spherify, stretch, taper, twist } from "./deformers";
import { displacePositions } from "./displace";
import { ffdPositions } from "./ffd";
import { MAX_SMOOTH_FACES, meshSmooth } from "./meshsmooth";
import { MORPH_PARAMS } from "./morph";

export const MODIFIER_KINDS = ["bend", "taper", "twist", "noise", "skew", "stretch", "spherify", "ffd2", "ffd3", "ffd4", "displace", "morph", "meshsmooth", "uvwmap", "unwrap", "material", "extrude", "lathe", "bevel"] as const;
export type ModifierKind = (typeof MODIFIER_KINDS)[number];

/** What a modifier made of its input, with a note when it could not do all that was asked. */
export interface ModifierResult { readonly mesh: PolyMesh; readonly note?: string }
/** A shape on its way up a stack: its splines, and the polylines its Interpolation makes of them. */
export interface ShapeInput { readonly shape: Shape; readonly lines: readonly Polyline[] }
/** What a modifier made of a shape: a shape again, or a mesh. */
export type ShapeResult = { readonly shape: Shape; readonly note?: string } | ModifierResult;
/** What a modifier keeps in its stack entry beside its parameters: an FFD's control points' moves, a Displace's map. */
export interface ModifierData { readonly lattice?: Float32Array; readonly map?: MaterialMap }

export interface ModifierType {
  readonly label: string;
  readonly params: readonly ParamSpec[];
  readonly apply: (mesh: PolyMesh, params: ParamValues, data?: ModifierData) => ModifierResult;
  /** What it does to a shape: deformers move its knots and handles, Extrude, Lathe and Bevel make meshes. Without it, a shape is filled flat first. */
  readonly shape?: (input: ShapeInput, params: ParamValues, data?: ModifierData) => ShapeResult;
  /** Whether it works on shapes alone, so the Modifiers rollout offers it only above a shape. */
  readonly shapesOnly?: boolean;
}

const axis = (label: string) => choice("axis", label, [["x", "X"], ["y", "Y"], ["z", "Z"]], "z");
const limits: readonly ParamSpec[] = [flag("limit", "Limit Effect", false), length("upper", "Upper Limit", 0), length("lower", "Lower Limit", 0, true)];

/** The points a deformer moves on a shape: each knot, and the ends of a Bezier knot's handles after it. */
export function shapePoints(shape: Shape): Float32Array {
  const points: number[] = [];
  for (const spline of shape.splines) {
    for (const knot of spline.knots) {
      points.push(...knot.point);
      if (knot.type === "bezier" || knot.type === "bezier_corner") points.push(...knot.point.map((value, index) => value + knot.in[index]!), ...knot.point.map((value, index) => value + knot.out[index]!));
    }
  }
  return new Float32Array(points);
}

/**
 * A deformer works on meshes and on shapes alike: a shape's knots and the ends of its Bezier handles move as
 * vertices would, so a bent shape is a shape still, and smooth knots stay smooth through their new places.
 */
function deformer(apply: (mesh: PolyMesh, params: ParamValues, data?: ModifierData) => PolyMesh): Pick<ModifierType, "apply" | "shape"> {
  return {
    apply: (mesh, params, data) => ({ mesh: apply(mesh, params, data) }),
    shape: ({ shape }, params, data) => {
      const moved = apply({ positions: shapePoints(shape), faceStarts: new Uint32Array(1), faceVertices: new Uint32Array(0), smoothing: new Uint32Array(0) }, params, data).positions;
      let at = 0;
      const next = (): Vec3 => { const point: Vec3 = [moved[at]!, moved[at + 1]!, moved[at + 2]!]; at += 3; return point; };
      const offset = (from: Vec3) => { const to = next(); return [to[0] - from[0], to[1] - from[1], to[2] - from[2]] as Vec3; };
      return { shape: { splines: shape.splines.map((spline) => ({ closed: spline.closed, knots: spline.knots.map((knot) => {
        const point = next();
        return knot.type === "bezier" || knot.type === "bezier_corner" ? makeKnot(knot.type, point, offset(point), offset(point)) : makeKnot(knot.type, point);
      }) })) } };
    },
  };
}

/** For the shape modifiers on a mesh, which they leave as it is. */
const shapesOnly = (label: string) => ({
  shapesOnly: true, apply: (mesh: PolyMesh): ModifierResult => ({ mesh, note: `${label} works on shapes; below it the object is a mesh already, so it changes nothing.` }),
});
const caps: readonly ParamSpec[] = [flag("cap_start", "Cap Start", true), flag("cap_end", "Cap End", true)];
/** A deformer of points alone, keeping the mesh as it was when the points stay. */
const moving = (move: (positions: Float32Array, params: ParamValues, data?: ModifierData) => Float32Array) => deformer((mesh, params, data) => {
  const positions = move(mesh.positions, params, data);
  return positions === mesh.positions ? mesh : { ...mesh, positions };
});
/** An FFD's control points a side, by kind. */
export const FFD_SIDES: Readonly<Partial<Record<ModifierKind, number>>> = { ffd2: 2, ffd3: 3, ffd4: 4 };
const ffd = (sides: number): ModifierType => ({ label: `FFD ${sides}x${sides}x${sides}`, params: [], ...moving((positions, _, data) => ffdPositions(positions, sides, data?.lattice)) });

export const MODIFIERS: Readonly<Record<ModifierKind, ModifierType>> = {
  bend: { label: "Bend", ...deformer(bend), params: [angle("angle", "Angle", 0), angle("direction", "Direction", 0), axis("Bend Axis"), ...limits] },
  taper: { label: "Taper", ...deformer(taper), params: [
    amount("amount", "Amount", 0, -10, 10), amount("curve", "Curve", 0, -10, 10), axis("Primary Axis"), flag("symmetry", "Symmetry", false), ...limits,
  ] },
  twist: { label: "Twist", ...deformer(twist), params: [angle("angle", "Angle", 0), amount("bias", "Bias", 0, -100, 100), axis("Twist Axis"), ...limits] },
  noise: { label: "Noise", ...deformer(noise), params: [
    count("seed", "Seed", 0, 0, 99999), length("scale", "Scale", 100), flag("fractal", "Fractal", false),
    amount("roughness", "Roughness", 0, 0, 1), count("iterations", "Iterations", 6, 1, 10),
    length("strength_x", "Strength X", 0, true), length("strength_y", "Strength Y", 0, true), length("strength_z", "Strength Z", 0, true),
  ] },
  skew: { label: "Skew", ...deformer(skew), params: [length("amount", "Amount", 0, true), angle("direction", "Direction", 0), axis("Skew Axis"), ...limits] },
  stretch: { label: "Stretch", ...deformer(stretch), params: [
    amount("stretch", "Stretch", 0, -10, 10), amount("amplify", "Amplify", 0, -10, 10), axis("Stretch Axis"), ...limits,
  ] },
  spherify: { label: "Spherify", ...deformer(spherify), params: [amount("percent", "Percent", 100, 0, 100)] },
  // Their control points' moves live in the entry (see geometry/modifiers/ffd.ts).
  ffd2: ffd(2), ffd3: ffd(3), ffd4: ffd(4),
  displace: { label: "Displace", ...moving((positions, params, data) => displacePositions(positions, params, data?.map)), params: [
    length("strength", "Strength", 0, true), amount("decay", "Decay", 0, 0, 10), flag("luminance_center", "Luminance Center", false), amount("center", "Center", 0.5, 0, 1),
    choice("mapping", "Mapping", [["planar", "Planar"], ["cylindrical", "Cylindrical"], ["spherical", "Spherical"], ["shrink_wrap", "Shrink Wrap"]], "planar"), axis("Alignment"),
  ] },
  // Its channels live in the entry (see document/evaluate.ts and morph.ts); alone it changes nothing.
  morph: { label: "Morph", params: MORPH_PARAMS, apply: (mesh) => ({ mesh }) },
  meshsmooth: { label: "MeshSmooth", params: [count("iterations", "Iterations", 1, 0, 4), flag("smooth", "Smooth Result", true)],
    apply: (mesh, params) => {
      const asked = num(params, "iterations");
      const result = meshSmooth(mesh, asked, bool(params, "smooth"));
      return result.applied < asked
        ? { mesh: result.mesh, note: `Smoothed ${result.applied} of ${asked} times; more would pass ${MAX_SMOOTH_FACES.toLocaleString("en-US")} faces.` }
        : { mesh: result.mesh };
    } },
  // Mapping coordinates for the modifiers above it, fitted to the object as it reaches the modifier.
  uvwmap: { label: "UVW Map", params: [
    choice("mapping", "Mapping", [["planar", "Planar"], ["cylindrical", "Cylindrical"], ["spherical", "Spherical"], ["box", "Box"]], "planar"),
    flag("cap", "Cap (cylindrical)", true), axis("Alignment"),
    amount("u_tile", "U Tile", 1, 0.001, 10000), amount("v_tile", "V Tile", 1, 0.001, 10000),
  ], apply: (mesh, params) => ({ mesh: mapMesh(mesh, {
    type: text(params, "mapping") as MappingType, axis: ({ x: 0, y: 1, z: 2 } as const)[text(params, "axis") as "x" | "y" | "z"] as MappingAxis,
    uTile: num(params, "u_tile"), vTile: num(params, "v_tile"), caps: bool(params, "cap"),
  }) }) },
  // Its coordinates live in the entry (see document/evaluate.ts and geometry/mesh/unwrap.ts); alone it changes nothing.
  unwrap: { label: "Unwrap UVW", params: [], apply: (mesh) => ({ mesh }) },
  // Every face takes one material ID, as the classic Material modifier sets it.
  material: { label: "Material", params: [count("material_id", "Material ID", 1, 1, MAX_MATERIAL_ID)],
    apply: (mesh, params) => ({ mesh: { ...mesh, materialIds: new Uint32Array(faceCount(mesh)).fill(num(params, "material_id")) } }) },
  extrude: { label: "Extrude", ...shapesOnly("Extrude"), params: [
    length("amount", "Amount", 0, true), count("segments", "Segments", 1, 1, 1000), ...caps, flag("smooth", "Smooth", true),
  ], shape: ({ lines }, params) => ({ mesh: extrudeLines(lines, {
    amount: num(params, "amount"), segments: num(params, "segments"), capStart: bool(params, "cap_start"), capEnd: bool(params, "cap_end"), smooth: bool(params, "smooth"),
  }) }) },
  lathe: { label: "Lathe", ...shapesOnly("Lathe"), params: [
    { ...angle("degrees", "Degrees", 360), min: -360, max: 360 }, flag("weld_core", "Weld Core", false), flag("flip", "Flip Normals", false),
    count("segments", "Segments", 16, 3, 1000), ...caps,
    choice("direction", "Direction", [["x", "X"], ["y", "Y"], ["z", "Z"]], "y"), choice("align", "Align", [["min", "Min"], ["center", "Center"], ["max", "Max"]], "center"),
    flag("smooth", "Smooth", true),
  ], shape: ({ lines }, params) => ({ mesh: latheLines(lines, {
    degrees: num(params, "degrees"), segments: num(params, "segments"), axis: text(params, "direction") as Axis, align: text(params, "align") as "min" | "center" | "max",
    weldCore: bool(params, "weld_core"), flip: bool(params, "flip"), capStart: bool(params, "cap_start"), capEnd: bool(params, "cap_end"), smooth: bool(params, "smooth"),
  }) }) },
  bevel: { label: "Bevel", ...shapesOnly("Bevel"), params: [
    length("start_outline", "Start Outline", 0, true), length("height1", "Level 1 Height", 0, true), length("outline1", "Level 1 Outline", 0, true),
    flag("level2", "Level 2", false), length("height2", "Level 2 Height", 0, true), length("outline2", "Level 2 Outline", 0, true),
    flag("level3", "Level 3", false), length("height3", "Level 3 Height", 0, true), length("outline3", "Level 3 Outline", 0, true),
    count("segments", "Segments", 1, 1, 100), flag("smooth_across", "Smooth Across Levels", false), ...caps,
  ], shape: ({ lines }, params) => ({ mesh: bevelLines(lines, {
    startOutline: num(params, "start_outline"), segments: num(params, "segments"), smoothAcross: bool(params, "smooth_across"),
    capStart: bool(params, "cap_start"), capEnd: bool(params, "cap_end"),
    levels: [1, 2, 3].filter((level) => level === 1 || bool(params, `level${level}`)).map((level) => ({ height: num(params, `height${level}`), outline: num(params, `outline${level}`) })),
  }) }) },
};

export function isModifierKind(value: unknown): value is ModifierKind {
  return typeof value === "string" && (MODIFIER_KINDS as readonly string[]).includes(value);
}
