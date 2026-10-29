/**
 * Click-and-drag creation on the active construction plane, step by step as in the classic modeller: the
 * first step is a drag (press, drag, release), every later step follows the pointer until the next click.
 */
import { Matrix4, Quaternion, Vector3, type Ray } from "three";
import { fileCoordinate, tidy, type Transform } from "../document/nodes";
import { rotationDegrees } from "../document/transforms";
import { fitParam, type ParamSpec, type ParamValue, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { isShapeKind, SHAPES, type ShapeKind } from "../geometry/shapes/parametric";
import { viewFrame, type Vec3, type ViewState } from "../viewports/views";

export type Vec2 = readonly [number, number];
export type CreationStep = "base" | "radius" | "height" | "radius2" | "bulge" | "place";
/** What dragging creates: primitives and parametric shapes. */
export type DragKind = PrimitiveKind | ShapeKind;

export const CREATION_STEPS: Readonly<Record<DragKind, readonly CreationStep[]>> = {
  box: ["base", "height"], cone: ["radius", "height", "radius2"], sphere: ["radius"], geosphere: ["radius"],
  cylinder: ["radius", "height"], tube: ["radius", "radius2", "height"], torus: ["radius", "radius2"],
  pyramid: ["base", "height"], teapot: ["radius"], plane: ["base"],
  // Shapes as the classic panel drew them: an arc from end to end, then out to its middle.
  rectangle: ["base"], circle: ["radius"], ellipse: ["base"], arc: ["base", "bulge"], donut: ["radius", "radius2"], ngon: ["radius"],
  star: ["radius", "radius2"], helix: ["radius", "height", "radius2"],
  // Text stands where it is clicked, at the Create panel's Size.
  text: ["place"],
};

export const dragSpecs = (kind: DragKind): readonly ParamSpec[] => (isShapeKind(kind) ? SHAPES[kind].params : PRIMITIVES[kind].params);
export const dragLabel = (kind: DragKind): string => (isShapeKind(kind) ? SHAPES[kind].label : PRIMITIVES[kind].label);

/** What the status line asks for in each step. */
export const STEP_PROMPTS: Readonly<Record<CreationStep, string>> = {
  base: "Drag to set the base; release to continue.",
  radius: "Drag to set the radius; release to continue.",
  height: "Move the pointer to set the height, then click.",
  radius2: "Move the pointer to set the second radius, then click.",
  bulge: "Move the pointer to bend the arc through it, then click.",
  place: "Click to place the text; it stands centred where you click.",
};

/** A construction plane through the origin: its screen-aligned axes and the normal towards the viewer. */
export interface ConstructionPlane { readonly right: Vec3; readonly up: Vec3; readonly normal: Vec3 }

/** Orthographic views build on the plane facing them; Perspective builds on the home grid. */
export function constructionPlane(state: ViewState): ConstructionPlane {
  return viewFrame(state);
}

export interface Creation {
  readonly kind: DragKind;
  readonly plane: ConstructionPlane;
  /** The press point, in plane coordinates. */
  readonly anchor: Vec2;
  readonly step: number;
  /** The base's opposite corner, in plane coordinates. */
  readonly corner: Vec2;
  readonly radius: number;
  readonly radius2: number;
  readonly height: number;
  /** A point the arc passes through, in plane coordinates, once its middle step began. */
  readonly bulge?: Vec2;
}

export interface CreationInput {
  /** The pointer on the construction plane, in plane coordinates. */
  readonly point: Vec2;
  /** The height the pointer measures along the plane normal. */
  readonly height: number;
  /** Keep the base square. */
  readonly square?: boolean;
}

export function beginCreation(kind: DragKind, plane: ConstructionPlane, anchor: Vec2): Creation {
  return { kind, plane, anchor, step: 0, corner: anchor, radius: 0, radius2: 0, height: 0 };
}

export const currentStep = (creation: Creation): CreationStep => CREATION_STEPS[creation.kind][creation.step]!;

/** Follow the pointer in the current step. */
export function measure(creation: Creation, input: CreationInput): Creation {
  const { anchor } = creation;
  switch (currentStep(creation)) {
    case "base": {
      let du = input.point[0] - anchor[0];
      let dv = input.point[1] - anchor[1];
      if (input.square) {
        const side = Math.max(Math.abs(du), Math.abs(dv));
        du = (du < 0 ? -1 : 1) * side;
        dv = (dv < 0 ? -1 : 1) * side;
      }
      return { ...creation, corner: [anchor[0] + du, anchor[1] + dv] };
    }
    case "radius": return { ...creation, radius: Math.hypot(input.point[0] - anchor[0], input.point[1] - anchor[1]) };
    case "radius2": {
      const reach = Math.hypot(input.point[0] - anchor[0], input.point[1] - anchor[1]);
      // A torus's second radius is its tube's: how far the pointer is from the ring.
      return { ...creation, radius2: creation.kind === "torus" ? Math.abs(reach - creation.radius) : reach };
    }
    case "height": return { ...creation, height: input.height };
    case "bulge": return { ...creation, bulge: input.point };
    case "place": return creation;
  }
}

/** The next step, or undefined when the object is complete. */
export function nextStep(creation: Creation): Creation | undefined {
  const step = creation.step + 1;
  return step < CREATION_STEPS[creation.kind].length ? { ...creation, step } : undefined;
}

/** A first step that measured nothing (a click without a drag) creates no object. */
export function isDegenerate(creation: Creation): boolean {
  if (creation.kind === "text") return false;
  if (CREATION_STEPS[creation.kind][0] === "radius") return creation.radius === 0;
  // An arc needs two ends apart, in any direction.
  if (creation.kind === "arc") return creation.corner[0] === creation.anchor[0] && creation.corner[1] === creation.anchor[1];
  return creation.corner[0] === creation.anchor[0] || creation.corner[1] === creation.anchor[1];
}

/** The measured parameters over `base` (the Create panel's values), and where the object stands. */
export function creationResult(creation: Creation, base: ParamValues): { params: ParamValues; transform: Transform } {
  const { kind, anchor, corner, plane } = creation;
  const measured: Record<string, number> = {};
  let center = anchor;
  switch (kind) {
    case "box": case "plane": case "pyramid": {
      center = [(anchor[0] + corner[0]) / 2, (anchor[1] + corner[1]) / 2];
      measured.width = Math.abs(corner[0] - anchor[0]);
      measured[kind === "pyramid" ? "depth" : "length"] = Math.abs(corner[1] - anchor[1]);
      if (kind !== "plane") measured.height = creation.height;
      break;
    }
    case "sphere": case "geosphere": case "teapot": measured.radius = creation.radius; break;
    case "cylinder": measured.radius = creation.radius; measured.height = creation.height; break;
    case "cone": measured.radius1 = creation.radius; measured.height = creation.height; measured.radius2 = creation.radius2; break;
    case "tube": measured.radius1 = creation.radius; measured.radius2 = creation.radius2; measured.height = creation.height; break;
    case "torus": measured.radius1 = creation.radius; measured.radius2 = creation.radius2; break;
    case "rectangle": case "ellipse":
      center = [(anchor[0] + corner[0]) / 2, (anchor[1] + corner[1]) / 2];
      measured.width = Math.abs(corner[0] - anchor[0]);
      measured.length = Math.abs(corner[1] - anchor[1]);
      break;
    case "circle": case "ngon": measured.radius = creation.radius; break;
    case "donut": case "star": measured.radius1 = creation.radius; measured.radius2 = creation.radius2; break;
    case "helix": measured.radius1 = creation.radius; measured.height = creation.height; measured.radius2 = creation.radius2; break;
    case "arc": { const arc = arcThrough(anchor, corner, creation.bulge); center = arc.center; Object.assign(measured, { radius: arc.radius, from: arc.from, to: arc.to }); break; }
  }
  const params: Record<string, ParamValue> = {};
  for (const spec of dragSpecs(kind)) params[spec.key] = fitParam(spec, measured[spec.key] ?? base[spec.key]);
  const at = (axis: 0 | 1 | 2) => fileCoordinate(plane.right[axis] * center[0] + plane.up[axis] * center[1]);
  return { params, transform: { position: [at(0), at(1), at(2)], rotation: planeRotation(plane), scale: [1, 1, 1] } };
}

/** The rotation that turns object axes onto the plane: X to its right, Y to its up, Z to its normal. */
export function planeRotation(plane: ConstructionPlane): Vec3 {
  const basis = new Matrix4().makeBasis(new Vector3(...plane.right), new Vector3(...plane.up), new Vector3(...plane.normal));
  return rotationDegrees(new Quaternion().setFromRotationMatrix(basis));
}

/** Where a ray meets the plane, in plane coordinates; undefined when it runs along the plane or meets it behind. */
export function planePoint(ray: Ray, plane: ConstructionPlane, line: boolean): Vec2 | undefined {
  const normal = new Vector3(...plane.normal);
  const along = ray.direction.dot(normal);
  if (Math.abs(along) < 1e-9) return undefined;
  const t = -ray.origin.dot(normal) / along;
  if (!line && t < 0) return undefined;
  const point = ray.at(t, new Vector3());
  return [tidy(point.dot(new Vector3(...plane.right))), tidy(point.dot(new Vector3(...plane.up)))];
}

/**
 * Height along the plane normal at `origin` (plane coordinates) that the ray points at: the closest point
 * on that normal line. Undefined when the ray runs along the normal; the caller then uses screen motion.
 */
export function rayHeight(ray: Ray, plane: ConstructionPlane, origin: Vec2): number | undefined {
  const normal = new Vector3(...plane.normal);
  const base = new Vector3(...plane.right).multiplyScalar(origin[0]).addScaledVector(new Vector3(...plane.up), origin[1]);
  const along = ray.direction.dot(normal);
  if (Math.abs(along) > 0.99) return undefined;
  const offset = ray.origin.clone().sub(base);
  return (offset.dot(normal) - offset.dot(ray.direction) * along) / (1 - along * along);
}

/** Round to the nearest multiple of the grid spacing. */
export function snap(value: number, spacing: number): number {
  return tidy(Math.round(value / spacing) * spacing);
}

/**
 * The arc from one end to the other through `through`, as its centre (plane coordinates), radius and From and To
 * in degrees, anticlockwise. Before its middle is chosen, or with it on the line between the ends, it is the
 * half circle to the left of the ends.
 */
export function arcThrough(a: Vec2, b: Vec2, through: Vec2 | undefined): { center: Vec2; radius: number; from: number; to: number } {
  const degreesOf = (radians: number) => Math.round(((radians * 180) / Math.PI) * 1e9) / 1e9;
  const chord = [b[0] - a[0], b[1] - a[1]] as const;
  const [mx, my] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  const turn = through ? chord[0] * (through[1] - a[1]) - chord[1] * (through[0] - a[0]) : 0;
  if (!through || Math.abs(turn) < 1e-9 * (chord[0] * chord[0] + chord[1] * chord[1])) {
    const start = Math.atan2(a[1] - my, a[0] - mx);
    return { center: [tidy(mx), tidy(my)], radius: Math.hypot(chord[0], chord[1]) / 2, from: degreesOf(start), to: degreesOf(start + Math.PI) };
  }
  // The centre lies where the perpendicular bisectors of the two chords meet.
  const [px, py] = through;
  const d = 2 * (a[0] * (b[1] - py) + b[0] * (py - a[1]) + px * (a[1] - b[1]));
  const sa = a[0] * a[0] + a[1] * a[1], sb = b[0] * b[0] + b[1] * b[1], sp = px * px + py * py;
  const cx = (sa * (b[1] - py) + sb * (py - a[1]) + sp * (a[1] - b[1])) / d;
  const cy = (sa * (px - b[0]) + sb * (a[0] - px) + sp * (b[0] - a[0])) / d;
  const angleOf = (point: Vec2) => Math.atan2(point[1] - cy, point[0] - cx);
  const round = (angle: number) => ((angle % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2);
  const start = angleOf(a), end = angleOf(b), middle = angleOf(through);
  // Anticlockwise from a reaches the middle before b, or else the arc runs from b round to a.
  const passes = round(middle - start) < round(end - start);
  const from = passes ? start : end, to = passes ? start + round(end - start) : end + round(start - end);
  return { center: [tidy(cx), tidy(cy)], radius: Math.hypot(a[0] - cx, a[1] - cy), from: degreesOf(from), to: degreesOf(to) };
}
