/**
 * The parametric shapes, in the classic Object Type order, with the classic parameter names, and the Rendering
 * and Interpolation parameters every shape and editable spline has. Arcs are drawn as Bezier pieces of at most a
 * quarter turn each, which follow a true circle to within a few parts in ten thousand.
 */
import { amount, angle, choice, count, flag, length, num, text, bool, type ParamSpec, type ParamValues } from "../objects/params";
import { makeKnot, reverseSpline, ZERO, type Interpolation, type Knot, type Shape, type Spline, type Vec3 } from "./spline";
import { TEXT_PARAMS, textShape } from "./text";

export const SHAPE_KINDS = ["rectangle", "circle", "ellipse", "arc", "donut", "ngon", "star", "text", "helix"] as const;
export type ShapeKind = (typeof SHAPE_KINDS)[number];

/** Rendering: a renderable shape renders as a tube Thickness across with Sides sides, turned by Angle. */
export const RENDERING_PARAMS: readonly ParamSpec[] = [
  flag("renderable", "Renderable", false), length("thickness", "Thickness", 1), count("sides", "Sides", 12, 3, 100), angle("angle", "Angle", 0),
];
export const INTERPOLATION_PARAMS: readonly ParamSpec[] = [count("steps", "Steps", 6, 0, 100), flag("optimize", "Optimize", true), flag("adaptive", "Adaptive", false)];
/** What every shape and editable spline has besides its own parameters. */
export const SHAPE_PARAMS: readonly ParamSpec[] = [...RENDERING_PARAMS, ...INTERPOLATION_PARAMS];
/** Line draws an editable spline knot by knot: a click places an Initial Type knot, a drag a Drag Type one. */
export const LINE_KIND = "line";
export const LINE_PARAMS: readonly ParamSpec[] = [
  choice("initial", "Initial Type", [["corner", "Corner"], ["smooth", "Smooth"]], "corner"),
  choice("drag", "Drag Type", [["corner", "Corner"], ["smooth", "Smooth"], ["bezier", "Bezier"]], "bezier"),
  ...SHAPE_PARAMS,
];

export interface ShapeType {
  readonly label: string;
  /** Name prefix for new shapes: Circle001, Circle002, ... */
  readonly prefix: string;
  /** Its own parameters, then the Rendering and Interpolation ones. */
  readonly params: readonly ParamSpec[];
  readonly build: (params: ParamValues) => Shape;
}

/** Handle length for a Bezier piece of `turn` radians of a circle of radius 1. */
const arcHandle = (turn: number) => (4 / 3) * Math.tan(turn / 4);
const DEGREES = Math.PI / 180;
const at = (radius: number, theta: number, z = 0): Vec3 => [radius * Math.cos(theta), radius * Math.sin(theta), z];
const along = (theta: number, length: number): Vec3 => [-Math.sin(theta) * length, Math.cos(theta) * length, 0];

/** An ellipse of radii rx and ry from `from` round to `to` (radians, anticlockwise), as Bezier pieces of at most a quarter turn. */
function ellipseKnots(rx: number, ry: number, from: number, to: number, closed: boolean): Knot[] {
  const sweep = to - from;
  const pieces = Math.max(1, Math.ceil(Math.abs(sweep) / (Math.PI / 2) - 1e-9));
  const turn = sweep / pieces;
  const k = arcHandle(turn);
  const knots: Knot[] = [];
  for (let index = 0; index <= (closed ? pieces - 1 : pieces); index += 1) {
    const theta = from + turn * index;
    const point: Vec3 = [rx * Math.cos(theta), ry * Math.sin(theta), 0];
    const tangent: Vec3 = [-rx * Math.sin(theta) * k, ry * Math.cos(theta) * k, 0];
    const first = !closed && index === 0, last = !closed && index === pieces;
    knots.push(makeKnot(first || last ? "bezier_corner" : "bezier", point, first ? ZERO : [-tangent[0], -tangent[1], 0], last ? ZERO : tangent));
  }
  return knots;
}

/**
 * A polygon with its corners rounded: each corner by its own radius, cut short where the sides are too short. The
 * corners go anticlockwise; a corner of radius 0 stays sharp.
 */
function roundedPolygon(corners: readonly (readonly [number, number])[], radii: readonly number[]): Spline {
  const count = corners.length;
  const knots: Knot[] = [];
  const point = (index: number) => corners[(index + count) % count]!;
  const side = (from: number, to: number) => Math.hypot(point(to)[0] - point(from)[0], point(to)[1] - point(from)[1]);
  for (let index = 0; index < count; index += 1) {
    const [x, y] = point(index);
    const [px, py] = point(index - 1), [nx, ny] = point(index + 1);
    const inLength = side(index - 1, index), outLength = side(index, index + 1);
    if (inLength < 1e-12 || outLength < 1e-12) continue;
    const ix = (x - px) / inLength, iy = (y - py) / inLength, ox = (nx - x) / outLength, oy = (ny - y) / outLength;
    // How far the line turns at the corner, and how far from it the rounding meets each side.
    const turn = Math.acos(Math.max(-1, Math.min(1, ix * ox + iy * oy)));
    const radius = radii[index] ?? 0;
    if (radius <= 0 || turn < 1e-6) { knots.push(makeKnot("corner", [x, y, 0])); continue; }
    const reach = Math.min(radius * Math.tan(turn / 2), inLength / 2, outLength / 2);
    const fitted = reach / Math.tan(turn / 2);
    const handle = fitted * arcHandle(turn);
    knots.push(makeKnot("bezier_corner", [x - ix * reach, y - iy * reach, 0], ZERO, [ix * handle, iy * handle, 0]));
    knots.push(makeKnot("bezier_corner", [x + ox * reach, y + oy * reach, 0], [-ox * handle, -oy * handle, 0], ZERO));
  }
  return { closed: true, knots: mergeTouching(knots) };
}

/** Neighbouring knots on one spot (a side wholly taken by two roundings) become one knot with both handles. */
function mergeTouching(knots: Knot[]): Knot[] {
  const out: Knot[] = [];
  for (const knot of knots) {
    const last = out.at(-1);
    if (last && Math.hypot(knot.point[0] - last.point[0], knot.point[1] - last.point[1], knot.point[2] - last.point[2]) < 1e-9) {
      out[out.length - 1] = makeKnot("bezier_corner", last.point, last.in, knot.out);
    } else out.push(knot);
  }
  const first = out[0], last = out.at(-1);
  if (out.length > 1 && first && last && Math.hypot(first.point[0] - last.point[0], first.point[1] - last.point[1]) < 1e-9) {
    out[0] = makeKnot("bezier_corner", first.point, last.in, first.out);
    out.pop();
  }
  return out;
}

function circle(radius: number): Spline {
  return { closed: true, knots: ellipseKnots(radius, radius, 0, Math.PI * 2, true) };
}

function rectangle(params: ParamValues): Shape {
  const width = num(params, "width") / 2, height = num(params, "length") / 2;
  const radius = Math.min(num(params, "corner_radius"), width, height);
  return { splines: [roundedPolygon([[-width, -height], [width, -height], [width, height], [-width, height]], [radius, radius, radius, radius])] };
}

function arc(params: ParamValues): Shape {
  const radius = num(params, "radius");
  const from = num(params, "from") * DEGREES;
  let to = num(params, "to") * DEGREES;
  while (to <= from) to += Math.PI * 2;
  const knots = ellipseKnots(radius, radius, from, to, false);
  let spline: Spline = { closed: false, knots };
  // A pie slice runs on from the arc's end to the centre and back to its start.
  if (bool(params, "pie")) spline = { closed: true, knots: [...knots, makeKnot("corner", [0, 0, 0])] };
  return { splines: [bool(params, "reverse") ? reverseSpline(spline) : spline] };
}

function ngon(params: ParamValues): Shape {
  const sides = Math.max(3, Math.round(num(params, "sides")));
  const inscribed = text(params, "fit") !== "circumscribed";
  // Circumscribed, the radius reaches the middle of each side; inscribed, the corners.
  const radius = inscribed ? num(params, "radius") : num(params, "radius") / Math.cos(Math.PI / sides);
  if (bool(params, "circular")) {
    const turn = (Math.PI * 2) / sides;
    const k = arcHandle(turn) * radius;
    return { splines: [{ closed: true, knots: Array.from({ length: sides }, (_, index) => {
      const theta = turn * index;
      return makeKnot("bezier", at(radius, theta), along(theta, -k), along(theta, k));
    }) }] };
  }
  const corners = Array.from({ length: sides }, (_, index) => [radius * Math.cos((Math.PI * 2 * index) / sides), radius * Math.sin((Math.PI * 2 * index) / sides)] as const);
  return { splines: [roundedPolygon(corners, corners.map(() => num(params, "corner_radius")))] };
}

function star(params: ParamValues): Shape {
  const points = Math.max(3, Math.round(num(params, "points")));
  const outer = num(params, "radius1"), inner = num(params, "radius2");
  const twist = num(params, "distortion") * DEGREES;
  const corners: (readonly [number, number])[] = [];
  const radii: number[] = [];
  for (let index = 0; index < points; index += 1) {
    const theta = (Math.PI * 2 * index) / points;
    corners.push([outer * Math.cos(theta), outer * Math.sin(theta)]);
    radii.push(num(params, "fillet1"));
    const between = theta + Math.PI / points + twist;
    corners.push([inner * Math.cos(between), inner * Math.sin(between)]);
    radii.push(num(params, "fillet2"));
  }
  return { splines: [roundedPolygon(corners, radii)] };
}

/** A helix as Bezier pieces of a quarter turn: the radius goes from Radius 1 to Radius 2, Bias gathers the turns at one end. */
function helix(params: ParamValues): Shape {
  const r1 = num(params, "radius1"), r2 = num(params, "radius2"), height = num(params, "height");
  const turns = Math.max(0, num(params, "turns"));
  const exponent = 2 ** (-2 * num(params, "bias"));
  const sign = text(params, "direction") === "cw" ? -1 : 1;
  const total = turns * Math.PI * 2;
  const pieces = Math.max(1, Math.ceil(turns * 4 - 1e-9));
  const piece = 1 / pieces;
  // Position and its rate of change from t = 0 at the start to 1 at the end.
  const place = (t: number): Vec3 => { const r = r1 + (r2 - r1) * t, theta = sign * total * t; return [r * Math.cos(theta), r * Math.sin(theta), height * t ** exponent]; };
  const rate = (t: number): Vec3 => {
    const r = r1 + (r2 - r1) * t, theta = sign * total * t, spin = sign * total;
    // A bias that gathers the turns at the end rises infinitely steeply at the start: the first piece's slope stands in.
    const rise = exponent === 1 ? height : t > 0 ? height * exponent * t ** (exponent - 1) : height * piece ** (exponent - 1);
    return [(r2 - r1) * Math.cos(theta) - r * spin * Math.sin(theta), (r2 - r1) * Math.sin(theta) + r * spin * Math.cos(theta), rise];
  };
  const knots: Knot[] = [];
  for (let index = 0; index <= pieces; index += 1) {
    const t = index * piece, step = piece / 3;
    const d = rate(t);
    const first = index === 0, last = index === pieces;
    knots.push(makeKnot("bezier_corner", place(t), last || !first ? [-d[0] * step, -d[1] * step, -d[2] * step] : ZERO, last ? ZERO : [d[0] * step, d[1] * step, d[2] * step]));
  }
  return { splines: [{ closed: false, knots }] };
}

const shared = (params: readonly ParamSpec[]) => [...params, ...SHAPE_PARAMS];

export const SHAPES: Readonly<Record<ShapeKind, ShapeType>> = {
  rectangle: { label: "Rectangle", prefix: "Rectangle", build: rectangle, params: shared([
    length("length", "Length", 50), length("width", "Width", 50), length("corner_radius", "Corner Radius", 0),
  ]) },
  circle: { label: "Circle", prefix: "Circle", build: (params) => ({ splines: [circle(num(params, "radius"))] }), params: shared([length("radius", "Radius", 25)]) },
  ellipse: { label: "Ellipse", prefix: "Ellipse", params: shared([length("length", "Length", 50), length("width", "Width", 30)]),
    build: (params) => ({ splines: [{ closed: true, knots: ellipseKnots(num(params, "width") / 2, num(params, "length") / 2, 0, Math.PI * 2, true) }] }) },
  arc: { label: "Arc", prefix: "Arc", build: arc, params: shared([
    length("radius", "Radius", 25), angle("from", "From", 0), angle("to", "To", 90), flag("pie", "Pie Slice", false), flag("reverse", "Reverse", false),
  ]) },
  donut: { label: "Donut", prefix: "Donut", params: shared([length("radius1", "Radius 1", 25), length("radius2", "Radius 2", 15)]),
    build: (params) => ({ splines: [circle(num(params, "radius1")), circle(num(params, "radius2"))] }) },
  ngon: { label: "NGon", prefix: "NGon", build: ngon, params: shared([
    length("radius", "Radius", 25), choice("fit", "Fit", [["inscribed", "Inscribed"], ["circumscribed", "Circumscribed"]], "inscribed"),
    count("sides", "Sides", 6, 3, 100), length("corner_radius", "Corner Radius", 0), flag("circular", "Circular", false),
  ]) },
  star: { label: "Star", prefix: "Star", build: star, params: shared([
    length("radius1", "Radius 1", 25), length("radius2", "Radius 2", 12), count("points", "Points", 6, 3, 100), angle("distortion", "Distortion", 0),
    length("fillet1", "Fillet Radius 1", 0), length("fillet2", "Fillet Radius 2", 0),
  ]) },
  text: { label: "Text", prefix: "Text", build: textShape, params: shared(TEXT_PARAMS) },
  helix: { label: "Helix", prefix: "Helix", build: helix, params: shared([
    length("radius1", "Radius 1", 25), length("radius2", "Radius 2", 25), length("height", "Height", 50, true),
    amount("turns", "Turns", 1, 0, 1000), amount("bias", "Bias", 0, -1, 1), choice("direction", "Direction", [["cw", "CW"], ["ccw", "CCW"]], "ccw"),
  ]) },
};

export function isShapeKind(value: unknown): value is ShapeKind {
  return typeof value === "string" && (SHAPE_KINDS as readonly string[]).includes(value);
}

/** The interpolation a shape's parameters ask for. */
export const interpolationOf = (params: ParamValues): Interpolation => ({ steps: num(params, "steps"), optimize: bool(params, "optimize"), adaptive: bool(params, "adaptive") });

type ShapeGroup = { readonly title: string; readonly specs: readonly ParamSpec[] };
const grouped = new WeakMap<readonly ParamSpec[], readonly ShapeGroup[]>();

/**
 * A shape's parameter rollouts: Rendering and Interpolation first, as the classic panel showed them, then its own.
 * The same specs always give the same groups, so the panel keeps its rollouts (and the field being typed in) across edits.
 */
export function shapeGroups(specs: readonly ParamSpec[]): readonly ShapeGroup[] {
  const known = grouped.get(specs);
  if (known) return known;
  const common = new Set(SHAPE_PARAMS.map((spec) => spec.key));
  const own = specs.filter((spec) => !common.has(spec.key));
  const groups = [
    { title: "Rendering", specs: RENDERING_PARAMS },
    { title: "Interpolation", specs: INTERPOLATION_PARAMS },
    ...(own.length ? [{ title: "Parameters", specs: own }] : []),
  ];
  grouped.set(specs, groups);
  return groups;
}

const built = new WeakMap<ParamValues, { readonly kind: ShapeKind; readonly shape: Shape }>();
/** The shape for a kind and parameters; parameters are immutable, so the same object always gives the same shape. */
export function parametricShape(kind: ShapeKind, params: ParamValues): Shape {
  const hit = built.get(params);
  if (hit?.kind === kind) return hit.shape;
  const shape = SHAPES[kind].build(params);
  built.set(params, { kind, shape });
  return shape;
}
