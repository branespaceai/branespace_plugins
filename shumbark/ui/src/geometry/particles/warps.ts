/**
 * Space warps: objects that act on others bound to them, where the warps stand in the world. Gravity and Wind
 * push particles along the warp's arrow (its local -Z); a Deflector is a rectangle in its local XY plane that
 * particles bounce off; Ripple and Wave move the vertices of bound objects along the warp's Z, in rings round
 * its centre or in lines along its Y. Forces are in units per frame per frame, as particle speeds are in units
 * per frame.
 */
import { amount, length, num, type ParamSpec, type ParamValues } from "../objects/params";

export const WARP_KINDS = ["gravity", "wind", "deflector", "ripple", "wave"] as const;
export type WarpKind = (typeof WARP_KINDS)[number];
export const isWarpKind = (value: string): value is WarpKind => (WARP_KINDS as readonly string[]).includes(value);

/** What a warp acts on: particle systems, or the surfaces of other objects. */
export const WARP_ACTS_ON: Readonly<Record<WarpKind, "particles" | "geometry">> = {
  gravity: "particles", wind: "particles", deflector: "particles", ripple: "geometry", wave: "geometry",
};

const iconSize = length("icon_size", "Icon Size", 10);
export const WARP_TYPES: Readonly<Record<WarpKind, { readonly label: string; readonly prefix: string; readonly params: readonly ParamSpec[] }>> = {
  gravity: { label: "Gravity", prefix: "Gravity", params: [amount("strength", "Strength", 1, -1e4, 1e4), iconSize] },
  wind: { label: "Wind", prefix: "Wind", params: [amount("strength", "Strength", 1, -1e4, 1e4), amount("turbulence", "Turbulence", 0, 0, 1e4), iconSize] },
  deflector: { label: "Deflector", prefix: "Deflector", params: [amount("bounce", "Bounce", 1, 0, 10), length("width", "Width", 40), length("length", "Length", 40)] },
  ripple: {
    label: "Ripple", prefix: "Ripple",
    params: [length("amplitude", "Amplitude", 5, true), { ...length("wavelength", "Wave Length", 25), min: 1e-3 }, amount("phase", "Phase", 0, -1e6, 1e6),
      amount("decay", "Decay", 0, 0, 1e3), iconSize],
  },
  wave: {
    label: "Wave", prefix: "Wave",
    params: [length("amplitude", "Amplitude", 5, true), { ...length("wavelength", "Wave Length", 25), min: 1e-3 }, amount("phase", "Phase", 0, -1e6, 1e6),
      amount("decay", "Decay", 0, 0, 1e3), iconSize],
  },
};

/** How far a Strength of 1 accelerates, in units per frame per frame. */
export const FORCE_SCALE = 0.1;

type Vec = readonly [number, number, number];
/** A warp as the bound object sees it: its kind, parameters and object-to-world matrix (column-major). */
export interface PlacedWarp { readonly kind: WarpKind; readonly params: ParamValues; readonly matrix: ArrayLike<number> }

/** The warp's arrow in the world (its local -Z), of unit length. */
export function warpArrow(matrix: ArrayLike<number>): Vec {
  const x = -matrix[8]!, y = -matrix[9]!, z = -matrix[10]!;
  const length = Math.hypot(x, y, z) || 1;
  return [x / length, y / length, z / length];
}

/** The steady push of Gravity and Wind on a particle, and Wind's turbulence for it: `wobble` is a per-particle unit vector. */
export function acceleration(warps: readonly PlacedWarp[], wobble: Vec): Vec {
  let x = 0, y = 0, z = 0;
  for (const warp of warps) {
    if (warp.kind !== "gravity" && warp.kind !== "wind") continue;
    const [ax, ay, az] = warpArrow(warp.matrix);
    const push = num(warp.params, "strength") * FORCE_SCALE;
    const shake = warp.kind === "wind" ? num(warp.params, "turbulence") * FORCE_SCALE : 0;
    x += ax * push + wobble[0] * shake; y += ay * push + wobble[1] * shake; z += az * push + wobble[2] * shake;
  }
  return [x, y, z];
}

/** How far a Ripple or Wave moves a point along the warp's Z, the point given in the warp's own space. */
export function displacement(kind: WarpKind, params: ParamValues, x: number, y: number): number {
  const along = kind === "ripple" ? Math.hypot(x, y) : kind === "wave" ? y : undefined;
  if (along === undefined) return 0;
  const wavelength = Math.max(1e-3, num(params, "wavelength"));
  const fade = Math.exp(-num(params, "decay") * Math.abs(along) / 100);
  return num(params, "amplitude") * fade * Math.sin(2 * Math.PI * (along / wavelength - num(params, "phase")));
}
