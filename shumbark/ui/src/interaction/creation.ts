/**
 * Click-and-drag creation on the active construction plane, step by step as in the classic modeller: the
 * first step is a drag (press, drag, release), every later step follows the pointer until the next click.
 */
import { Euler, Matrix4, Vector3, type Ray } from "three";
import { COORDINATE_LIMIT, tidy, type Transform } from "../document/nodes";
import { fitParam, type ParamValue, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { cross, ORTHO_AXES, type Vec3, type ViewState } from "../viewports/views";

export type Vec2 = readonly [number, number];
export type CreationStep = "base" | "radius" | "height" | "radius2";

export const CREATION_STEPS: Readonly<Record<PrimitiveKind, readonly CreationStep[]>> = {
  box: ["base", "height"], cone: ["radius", "height", "radius2"], sphere: ["radius"], geosphere: ["radius"],
  cylinder: ["radius", "height"], tube: ["radius", "radius2", "height"], torus: ["radius", "radius2"],
  pyramid: ["base", "height"], teapot: ["radius"], plane: ["base"],
};

/** What the status line asks for in each step. */
export const STEP_PROMPTS: Readonly<Record<CreationStep, string>> = {
  base: "Drag to set the base; release to continue.",
  radius: "Drag to set the radius; release to continue.",
  height: "Move the pointer to set the height, then click.",
  radius2: "Move the pointer to set the second radius, then click.",
};

/** A construction plane through the origin: its screen-aligned axes and the normal towards the viewer. */
export interface ConstructionPlane { readonly right: Vec3; readonly up: Vec3; readonly normal: Vec3 }
const HOME_PLANE: ConstructionPlane = { right: [1, 0, 0], up: [0, 1, 0], normal: [0, 0, 1] };

/** Orthographic views build on the plane facing them; Perspective builds on the home grid. */
export function constructionPlane(state: ViewState): ConstructionPlane {
  if (state.kind === "perspective") return HOME_PLANE;
  const { right, up } = ORTHO_AXES[state.type];
  return { right, up, normal: cross(right, up) };
}

export interface Creation {
  readonly kind: PrimitiveKind;
  readonly plane: ConstructionPlane;
  /** The press point, in plane coordinates. */
  readonly anchor: Vec2;
  readonly step: number;
  /** The base's opposite corner, in plane coordinates. */
  readonly corner: Vec2;
  readonly radius: number;
  readonly radius2: number;
  readonly height: number;
}

export interface CreationInput {
  /** The pointer on the construction plane, in plane coordinates. */
  readonly point: Vec2;
  /** The height the pointer measures along the plane normal. */
  readonly height: number;
  /** Keep the base square. */
  readonly square?: boolean;
}

export function beginCreation(kind: PrimitiveKind, plane: ConstructionPlane, anchor: Vec2): Creation {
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
  }
}

/** The next step, or undefined when the object is complete. */
export function nextStep(creation: Creation): Creation | undefined {
  const step = creation.step + 1;
  return step < CREATION_STEPS[creation.kind].length ? { ...creation, step } : undefined;
}

/** A first step that measured nothing (a click without a drag) creates no object. */
export function isDegenerate(creation: Creation): boolean {
  if (CREATION_STEPS[creation.kind][0] === "radius") return creation.radius === 0;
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
  }
  const params: Record<string, ParamValue> = {};
  for (const spec of PRIMITIVES[kind].params) params[spec.key] = fitParam(spec, measured[spec.key] ?? base[spec.key]);
  const at = (axis: 0 | 1 | 2) => {
    const value = tidy(plane.right[axis] * center[0] + plane.up[axis] * center[1]);
    return Math.min(COORDINATE_LIMIT, Math.max(-COORDINATE_LIMIT, value));
  };
  return { params, transform: { position: [at(0), at(1), at(2)], rotation: planeRotation(plane), scale: [1, 1, 1] } };
}

const basis = new Matrix4();
const euler = new Euler();

/** The rotation that turns object axes onto the plane: X to its right, Y to its up, Z to its normal. */
export function planeRotation(plane: ConstructionPlane): Vec3 {
  basis.makeBasis(new Vector3(...plane.right), new Vector3(...plane.up), new Vector3(...plane.normal));
  euler.setFromRotationMatrix(basis, "ZYX");
  const degrees = (radians: number) => tidy((radians * 180) / Math.PI);
  return [degrees(euler.x), degrees(euler.y), degrees(euler.z)];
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
