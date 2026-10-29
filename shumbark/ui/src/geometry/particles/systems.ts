/**
 * Particle systems in the classic way: Spray sends drops and Snow sends flakes from a rectangular emitter (in its
 * local XY plane, Width along X and Length along Y), out along its local -Z at Speed units per frame, Variation
 * spreading their speed and direction. From Start on, Count particles are born over each Life frames, evenly,
 * and each lives Life frames, so Count are in flight once the first have lived. Every particle is worked out
 * from its birth alone (its place on the emitter, its speed and its spin come from Seed), so any frame can be
 * shown at once and scrubbing always agrees with playback. Bound Gravity and Wind accelerate them steadily and
 * bound Deflectors bounce them, worked out exactly; particles start from where the emitter stands now.
 */
import { Matrix3, Matrix4, Vector3 } from "three";
import type { PolyMesh } from "../mesh/polymesh";
import { amount, count, length, num, type ParamSpec, type ParamValues } from "../objects/params";
import { acceleration, type PlacedWarp } from "./warps";

export const PARTICLE_KINDS = ["spray", "snow"] as const;
export type ParticleKind = (typeof PARTICLE_KINDS)[number];
export const isParticleKind = (value: string): value is ParticleKind => (PARTICLE_KINDS as readonly string[]).includes(value);
export const MAX_PARTICLES = 10000;

/** Parameters under a rollout title, as the Command Panel shows them. */
interface Group { readonly title: string; readonly specs: readonly ParamSpec[] }
const particles = (size: ParamSpec): Group => ({
  title: "Particles",
  specs: [count("count", "Count", 100, 1, MAX_PARTICLES), size, length("speed", "Speed", 10), amount("variation", "Variation", 0, 0, 10)],
});
const timing: Group = { title: "Timing", specs: [count("start", "Start", 0, -100000, 100000), count("life", "Life", 30, 1, 100000), count("seed", "Seed", 12345, 0, 99999)] };
const emitter: Group = { title: "Emitter", specs: [{ ...length("width", "Width", 20), min: 1e-3 }, { ...length("length", "Length", 20), min: 1e-3 }] };
const tumble: Group = { title: "Tumble", specs: [amount("tumble", "Tumble", 0, 0, 1), amount("tumble_rate", "Tumble Rate", 0.1, 0, 10)] };

export const PARTICLE_TYPES: Readonly<Record<ParticleKind, { readonly label: string; readonly prefix: string; readonly groups: readonly Group[] }>> = {
  spray: { label: "Spray", prefix: "Spray", groups: [particles({ ...length("drop_size", "Drop Size", 2), min: 1e-3 }), timing, emitter] },
  snow: { label: "Snow", prefix: "Snow", groups: [particles({ ...length("flake_size", "Flake Size", 2), min: 1e-3 }), tumble, timing, emitter] },
};
export const particleParams = (kind: ParticleKind): readonly ParamSpec[] => PARTICLE_TYPES[kind].groups.flatMap((group) => group.specs);

/** A seeded random stream for one particle (mulberry32 over the seed and the particle's number). */
function stream(seed: number, index: number): () => number {
  let state = (Math.imul(seed + 1, 0x9e3779b1) ^ Math.imul(index + 1, 0x85ebca6b)) >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

interface Deflector { readonly origin: Vector3; readonly normal: Vector3; readonly inverse: Matrix4; readonly width: number; readonly length: number; readonly bounce: number }

/** At most this many bounces per particle are worked out; after the last it rests on the deflector if pulled into it, else flies on. */
const MAX_BOUNCES = 8;
/** A bounce that would lift a particle less than this off a deflector leaves it resting there. */
const REST_HEIGHT = 1e-3;

/** The earliest moment within `limit` at which a particle from `p` (velocity `v`, steady acceleration `a`) meets a deflector. */
function firstHit(deflectors: readonly Deflector[], p: Vector3, v: Vector3, a: Vector3, limit: number): { at: number; deflector: Deflector } | undefined {
  let best: { at: number; deflector: Deflector } | undefined;
  const point = new Vector3();
  for (const deflector of deflectors) {
    const n = deflector.normal;
    const qa = 0.5 * n.dot(a), qb = n.dot(v), qc = n.dot(point.copy(p).sub(deflector.origin));
    const roots: number[] = [];
    if (Math.abs(qa) < 1e-12) { if (Math.abs(qb) > 1e-12) roots.push(-qc / qb); }
    else {
      const disc = qb * qb - 4 * qa * qc;
      if (disc >= 0) { const s = Math.sqrt(disc); roots.push((-qb - s) / (2 * qa), (-qb + s) / (2 * qa)); }
    }
    for (const at of roots.sort((x, y) => x - y)) {
      if (at <= 1e-6 || at > limit || (best && at >= best.at)) continue;
      point.copy(p).addScaledVector(v, at).addScaledVector(a, 0.5 * at * at).applyMatrix4(deflector.inverse);
      if (Math.abs(point.x) <= deflector.width / 2 && Math.abs(point.y) <= deflector.length / 2) { best = { at, deflector }; break; }
    }
  }
  return best;
}

/** How long a particle resting on `deflector` (at `p`, moving at `v`, pushed by `along` in its plane) stays on it before an edge; Infinity for ever. */
function slideTime(deflector: Deflector, p: Vector3, v: Vector3, along: Vector3): number {
  const turn = new Matrix3().setFromMatrix4(deflector.inverse);
  const at = p.clone().applyMatrix4(deflector.inverse), speed = v.clone().applyMatrix3(turn), push = along.clone().applyMatrix3(turn);
  let leaves = Infinity;
  for (const [x, vx, ax, half] of [[at.x, speed.x, push.x, deflector.width / 2], [at.y, speed.y, push.y, deflector.length / 2]] as const) {
    for (const edge of [half, -half]) {
      // When x + vx t + ax t² / 2 reaches the edge.
      const qa = 0.5 * ax, qc = x - edge, disc = vx * vx - 4 * qa * qc;
      const roots = Math.abs(qa) < 1e-12 ? (Math.abs(vx) > 1e-12 ? [-qc / vx] : []) : disc < 0 ? [] : [(-vx - Math.sqrt(disc)) / (2 * qa), (-vx + Math.sqrt(disc)) / (2 * qa)];
      for (const t of roots) if (t > 1e-9 && t < leaves) leaves = t;
    }
  }
  return leaves;
}

/**
 * Where a particle is after `age` frames, and how it moves then, its bounces included. A particle that can no
 * longer leave a deflector (one it would rise from less than REST_HEIGHT, or after its last bounce) rests on it,
 * sliding as the forces along the deflector push it, until it slides off an edge and flies on from there.
 */
function flight(start: Vector3, velocity: Vector3, a: Vector3, age: number, deflectors: readonly Deflector[]): { p: Vector3; v: Vector3 } {
  const p = start.clone(), v = velocity.clone();
  let left = age;
  for (let bounce = 0; bounce < MAX_BOUNCES && deflectors.length; bounce += 1) {
    const hit = firstHit(deflectors, p, v, a, left);
    if (!hit) break;
    p.addScaledVector(v, hit.at).addScaledVector(a, 0.5 * hit.at * hit.at);
    v.addScaledVector(a, hit.at);
    const n = hit.deflector.normal;
    // The side it came from: forces pointing back through the deflector hold it down there.
    const side = v.dot(n) < 0 ? 1 : -1;
    v.addScaledVector(n, -(1 + hit.deflector.bounce) * v.dot(n));
    left -= hit.at;
    const pull = -side * a.dot(n), rise = v.dot(n);
    if (pull > 0 && (rise * rise < 2 * pull * REST_HEIGHT || bounce === MAX_BOUNCES - 1)) {
      v.addScaledVector(n, -rise);
      const along = a.clone().addScaledVector(n, -a.dot(n));
      const stay = Math.min(left, slideTime(hit.deflector, p, v, along));
      p.addScaledVector(v, stay).addScaledVector(along, 0.5 * stay * stay);
      v.addScaledVector(along, stay);
      left -= stay;
      if (left <= 1e-9) return { p, v };
    }
  }
  p.addScaledVector(v, left).addScaledVector(a, 0.5 * left * left);
  v.addScaledVector(a, left);
  return { p, v };
}

/** The particles in flight at `frame`, from an emitter standing at `matrix` in the world, as a mesh in the emitter's own space. */
export function particleMesh(kind: ParticleKind, params: ParamValues, frame: number, matrix: Matrix4, warps: readonly PlacedWarp[]): PolyMesh {
  const total = Math.min(MAX_PARTICLES, Math.max(1, Math.round(num(params, "count"))));
  const life = Math.max(1, num(params, "life")), start = num(params, "start"), seed = num(params, "seed");
  const speed = num(params, "speed"), variation = num(params, "variation");
  const width = num(params, "width"), long = num(params, "length");
  const size = num(params, kind === "spray" ? "drop_size" : "flake_size");
  const rate = total / life;
  const first = Math.max(0, Math.ceil((frame - start - life) * rate + 1e-9)), last = Math.floor((frame - start) * rate + 1e-9);
  const back = matrix.clone().invert();
  const deflectors: Deflector[] = warps.filter((warp) => warp.kind === "deflector").map((warp) => {
    const placed = new Matrix4().fromArray(Array.from(warp.matrix));
    return {
      origin: new Vector3().setFromMatrixPosition(placed), normal: new Vector3().setFromMatrixColumn(placed, 2).normalize(), inverse: placed.clone().invert(),
      width: num(warp.params, "width"), length: num(warp.params, "length"), bounce: num(warp.params, "bounce"),
    };
  });
  const positions: number[] = [], starts = [0], vertices: number[] = [];
  const face = (...corners: number[]) => { vertices.push(...corners); starts.push(vertices.length); };
  const local = new Vector3();
  const push = (point: Vector3) => { local.copy(point).applyMatrix4(back); positions.push(local.x, local.y, local.z); return positions.length / 3 - 1; };
  for (let index = Math.max(first, last - total + 1); index <= last; index += 1) {
    const random = stream(seed, index);
    const age = frame - (start + index / rate);
    const at = new Vector3((random() - 0.5) * width, (random() - 0.5) * long, 0).applyMatrix4(matrix);
    // Out along the emitter's -Z, Variation tipping it sideways and changing its speed; speeds are in world units.
    const out = new Vector3(variation * speed * (random() - 0.5), variation * speed * (random() - 0.5), -speed * (1 + variation * (random() - 0.5) * 0.5));
    const velocity = out.lengthSq() > 0 ? out.clone().transformDirection(matrix).multiplyScalar(out.length()) : out;
    const wobble = new Vector3(random() - 0.5, random() - 0.5, random() - 0.5).normalize();
    const a = new Vector3(...acceleration(warps, [wobble.x, wobble.y, wobble.z]));
    const { p, v } = flight(at, velocity, a, age, deflectors);
    if (kind === "spray") {
      // A drop: a slim tetrahedron along its flight, Drop Size long.
      const along = v.lengthSq() > 1e-12 ? v.clone().normalize() : new Vector3(0, 0, -1).transformDirection(matrix);
      const side = new Vector3(...(Math.abs(along.z) < 0.9 ? [0, 0, 1] : [1, 0, 0]) as [number, number, number]).cross(along).normalize().multiplyScalar(size * 0.15);
      const other = along.clone().cross(side);
      const tip = push(p.clone().addScaledVector(along, size / 2));
      const base = p.clone().addScaledVector(along, -size / 2);
      const [b0, b1, b2] = [0, 1, 2].map((corner) => {
        const turn = (corner / 3) * Math.PI * 2;
        return push(base.clone().addScaledVector(side, Math.cos(turn)).addScaledVector(other, Math.sin(turn)));
      }) as [number, number, number];
      face(b0, b2, b1); face(b0, b1, tip); face(b1, b2, tip); face(b2, b0, tip);
    } else {
      // A flake: a flat six-pointed star, lying as the emitter does, tipped and spun by Tumble. Each point is a
      // kite from the middle, so its faces are convex and draw without ear clipping.
      const tilt = num(params, "tumble") * Math.PI * (random() - 0.5) * 2;
      const spin = random() * Math.PI * 2 + num(params, "tumble_rate") * age * num(params, "tumble") * Math.PI * 2;
      const turn = new Matrix4().makeRotationZ(spin).multiply(new Matrix4().makeRotationX(tilt));
      const e1 = new Vector3(1, 0, 0).applyMatrix4(turn).transformDirection(matrix), e2 = new Vector3(0, 1, 0).applyMatrix4(turn).transformDirection(matrix);
      const middle = push(p);
      const corners = Array.from({ length: 12 }, (_, corner) => {
        const angle = (corner / 12) * Math.PI * 2, reach = corner % 2 ? size / 4 : size / 2;
        return push(p.clone().addScaledVector(e1, Math.cos(angle) * reach).addScaledVector(e2, Math.sin(angle) * reach));
      });
      for (let point = 0; point < 12; point += 2) {
        const kite = [middle, corners[(point + 11) % 12]!, corners[point]!, corners[point + 1]!];
        face(...kite);
        face(...[...kite].reverse());
      }
    }
  }
  return {
    positions: Float32Array.from(positions), faceStarts: Uint32Array.from(starts), faceVertices: Uint32Array.from(vertices),
    smoothing: new Uint32Array(starts.length - 1),
  };
}
