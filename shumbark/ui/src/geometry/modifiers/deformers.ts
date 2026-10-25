/**
 * The classic deformers. Each moves vertices in the object's own space, along an axis through its pivot,
 * and leaves the topology alone, so the result shares its faces and smoothing with the input.
 */
import { meshBounds, type PolyMesh } from "../mesh/polymesh";
import { bool, num, text, type ParamValues } from "../objects/params";
import { fractalNoise } from "./noise";

const DEGREES = Math.PI / 180;
type Axis = 0 | 1 | 2;
/** An axis and the two across it, in right-handed order. */
const AXES: Readonly<Record<string, readonly [Axis, Axis, Axis]>> = { x: [0, 1, 2], y: [1, 2, 0], z: [2, 0, 1] };

/** Where along the axis the effect runs: the object's extent, or the limits about the pivot. */
interface Span { readonly along: Axis; readonly u: Axis; readonly v: Axis; readonly low: number; readonly high: number; readonly length: number; readonly limited: boolean }

function span(mesh: PolyMesh, params: ParamValues): Span | undefined {
  const [along, u, v] = AXES[text(params, "axis")] ?? AXES.z!;
  const limited = bool(params, "limit");
  const bounds = meshBounds(mesh);
  const low = limited ? Math.min(0, num(params, "lower")) : bounds.min[along]!;
  const high = limited ? Math.max(0, num(params, "upper")) : bounds.max[along]!;
  return high - low > 0 ? { along, u, v, low, high, length: high - low, limited } : undefined;
}

const clampTo = (s: Span, a: number) => (s.limited ? Math.min(s.high, Math.max(s.low, a)) : a);

/** New positions from a function of (along, u, v); the topology arrays are shared. */
function remap(mesh: PolyMesh, s: Span, move: (a: number, u: number, v: number) => readonly [number, number, number]): PolyMesh {
  const source = mesh.positions;
  const positions = new Float32Array(source.length);
  for (let index = 0; index < source.length; index += 3) {
    const [a, u, v] = move(source[index + s.along]!, source[index + s.u]!, source[index + s.v]!);
    positions[index + s.along] = a;
    positions[index + s.u] = u;
    positions[index + s.v] = v;
  }
  return { ...mesh, positions };
}

/** Bend the axis into an arc of `angle` (Barr's bend); beyond the limits the object continues straight. */
export function bend(mesh: PolyMesh, params: ParamValues): PolyMesh {
  const angle = num(params, "angle") * DEGREES;
  const s = span(mesh, params);
  if (!s || Math.abs(angle) < 1e-9) return mesh;
  const k = angle / s.length;
  const radius = 1 / k;
  const direction = num(params, "direction") * DEGREES;
  const cd = Math.cos(direction), sd = Math.sin(direction);
  return remap(mesh, s, (a, u, v) => {
    // Turn the bend direction onto u, bend in the (u, along) plane, and turn back.
    const u1 = u * cd + v * sd, v1 = v * cd - u * sd;
    const ac = clampTo(s, a), rest = a - ac;
    const theta = k * ac, c = Math.cos(theta), sn = Math.sin(theta);
    const u2 = radius - (radius - u1) * c + rest * sn;
    const a2 = (radius - u1) * sn + rest * c;
    return [a2, u2 * cd - v1 * sd, u2 * sd + v1 * cd];
  });
}

/** Scale the cross-section along the axis: by 1 + amount at the far end, bulging with curve in the middle. */
export function taper(mesh: PolyMesh, params: ParamValues): PolyMesh {
  const amount = num(params, "amount"), curve = num(params, "curve");
  const s = span(mesh, params);
  if (!s || (amount === 0 && curve === 0)) return mesh;
  const symmetric = bool(params, "symmetry");
  return remap(mesh, s, (a, u, v) => {
    const ac = clampTo(s, a);
    const t = symmetric ? Math.abs(ac / s.length) : ac / s.length;
    const w = (ac - s.low) / s.length;
    const factor = 1 + amount * t + 2 * curve * w * (1 - w);
    return [a, u * factor, v * factor];
  });
}

/** Turn the cross-section about the axis by up to `angle`; bias gathers the turn towards one end. */
export function twist(mesh: PolyMesh, params: ParamValues): PolyMesh {
  const angle = num(params, "angle") * DEGREES;
  const s = span(mesh, params);
  if (!s || Math.abs(angle) < 1e-9) return mesh;
  const exponent = 2 ** (num(params, "bias") / 50);
  return remap(mesh, s, (a, u, v) => {
    const t = clampTo(s, a) / s.length;
    const theta = angle * Math.sign(t) * Math.abs(t) ** exponent;
    const c = Math.cos(theta), sn = Math.sin(theta);
    return [a, u * c - v * sn, u * sn + v * c];
  });
}

/** Shift the cross-section sideways in `direction`, by `amount` at the far end. */
export function skew(mesh: PolyMesh, params: ParamValues): PolyMesh {
  const amount = num(params, "amount");
  const s = span(mesh, params);
  if (!s || amount === 0) return mesh;
  const direction = num(params, "direction") * DEGREES;
  const cu = Math.cos(direction) * amount, cv = Math.sin(direction) * amount;
  return remap(mesh, s, (a, u, v) => {
    const t = clampTo(s, a) / s.length;
    return [a, u + cu * t, v + cv * t];
  });
}

/** Scale along the axis about the pivot and squeeze across it, most in the middle; amplify strengthens the squeeze. */
export function stretch(mesh: PolyMesh, params: ParamValues): PolyMesh {
  const scale = 1 + num(params, "stretch"), amplify = num(params, "amplify");
  const s = span(mesh, params);
  if (!s || (scale === 1 && amplify === 0)) return mesh;
  const size = Math.max(1e-3, Math.abs(scale));
  const squeeze = (1 / Math.sqrt(size) - 1) * (1 + amplify);
  const middle = (s.low + s.high) / 2, half = s.length / 2;
  return remap(mesh, s, (a, u, v) => {
    const offset = (clampTo(s, a) - middle) / half;
    const factor = 1 + squeeze * (1 - offset * offset);
    return [a * scale, u * factor, v * factor];
  });
}

/** Pull every vertex towards the sphere around the centre of the object's box, by `percent`. */
export function spherify(mesh: PolyMesh, params: ParamValues): PolyMesh {
  const share = Math.min(1, Math.max(0, num(params, "percent") / 100));
  const count = mesh.positions.length / 3;
  if (share === 0 || count === 0) return mesh;
  const { min, max } = meshBounds(mesh);
  const center = [0, 1, 2].map((axis) => (min[axis]! + max[axis]!) / 2);
  const p = mesh.positions;
  let total = 0;
  for (let index = 0; index < p.length; index += 3) total += Math.hypot(p[index]! - center[0]!, p[index + 1]! - center[1]!, p[index + 2]! - center[2]!);
  const radius = total / count;
  const positions = new Float32Array(p.length);
  for (let index = 0; index < p.length; index += 3) {
    const dx = p[index]! - center[0]!, dy = p[index + 1]! - center[1]!, dz = p[index + 2]! - center[2]!;
    const distance = Math.hypot(dx, dy, dz);
    const factor = distance > 0 ? (distance + (radius - distance) * share) / distance : 1;
    positions[index] = center[0]! + dx * factor;
    positions[index + 1] = center[1]! + dy * factor;
    positions[index + 2] = center[2]! + dz * factor;
  }
  return { ...mesh, positions };
}

/** Displace vertices by smooth noise, up to the strength on each axis; repeatable for a seed. */
export function noise(mesh: PolyMesh, params: ParamValues): PolyMesh {
  const strength = [num(params, "strength_x"), num(params, "strength_y"), num(params, "strength_z")];
  if (strength.every((value) => value === 0)) return mesh;
  const scale = Math.max(1e-6, num(params, "scale"));
  const octaves = bool(params, "fractal") ? Math.max(1, Math.round(num(params, "iterations"))) : 1;
  const sample = fractalNoise(Math.round(num(params, "seed")), octaves, num(params, "roughness"));
  const p = mesh.positions;
  const positions = new Float32Array(p.length);
  for (let index = 0; index < p.length; index += 3) {
    const x = p[index]! / scale, y = p[index + 1]! / scale, z = p[index + 2]! / scale;
    for (let axis = 0; axis < 3; axis += 1) {
      // Each axis reads the field at its own offset, so the three displacements are unrelated.
      positions[index + axis] = p[index + axis]! + (strength[axis] ? strength[axis]! * sample(x + 31.37 * axis + 0.37, y + 17.71 * axis + 0.71, z + 47.13 * axis + 0.13) : 0);
    }
  }
  return { ...mesh, positions };
}
