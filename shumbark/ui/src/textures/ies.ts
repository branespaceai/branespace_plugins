/**
 * Light profiles: IES photometric files (IESNA LM-63), the measured spread of a real fixture's light, which an
 * omni or spot light can shine by. A scene file carries the bytes as it carries pictures, in an IMAG chunk named
 * by their SHA-256. This release reads type C photometry, which nearly every luminaire's file has: vertical
 * angles from straight down (0°) to straight up (180°) and horizontal angles round the fixture, with the
 * symmetries the format allows. Renders read a profile as a grid of its light over its brightest direction's.
 * A tilt the file gives for lamps that are not upright is left out.
 */
import { sha256 } from "../files/scene/payload";
import { hexDigest, imageName } from "./images";

export interface LightProfile {
  /** The file name it was chosen as, for people. */
  readonly name: string;
  /** Lowercase hex SHA-256 of the bytes, which names its IMAG chunk. */
  readonly sha256: string;
  /** Absent when the scene file did not carry the profile; the light then shines without it. */
  readonly bytes?: Uint8Array;
}

/** The grid's vertical angles, from straight down to straight up, and its horizontal ones, all round with the first again at the end. */
export const PROFILE_THETA = 128, PROFILE_PHI = 65;

export interface ProfileGrid {
  /** PROFILE_PHI rows of PROFILE_THETA values: the light each way over its brightest direction's. */
  readonly values: Float32Array;
  /** The candela of its brightest direction, as the file gives it. */
  readonly peak: number;
  /** Its lumens over its peak candela: the solid angle its shape fills, in steradians (4π for light the same all round). */
  readonly flux: number;
}

export class ProfileError extends Error {}

/** IES files are a few kilobytes of text; larger ones are refused. */
const MAX_PROFILE_BYTES = 4 * 1024 * 1024;
const MAX_ANGLES = 4096;

/** Reads the text of an IES file, refusing what is not type C photometry this release can read. */
export function parseIes(text: string): ProfileGrid {
  const lines = text.split(/\r\n|\r|\n/);
  const at = lines.findIndex((line) => /^\s*TILT\s*=/i.test(line));
  if (at < 0) throw new ProfileError("It is not an IES light profile: it has no TILT line.");
  const tilt = lines[at]!.replace(/^\s*TILT\s*=\s*/i, "").trim().toUpperCase();
  const numbers = lines.slice(at + 1).join(" ").split(/[\s,]+/).filter(Boolean);
  let index = 0;
  const next = () => {
    if (index >= numbers.length) throw new ProfileError("The profile ends before its candela values do.");
    const value = Number(numbers[index++]);
    if (!Number.isFinite(value)) throw new ProfileError("The profile holds something other than numbers after its TILT line.");
    return value;
  };
  const whole = (value: number, most: number, what: string) => {
    if (!Number.isInteger(value) || value < 1 || value > most) throw new ProfileError(`The profile's number of ${what} is not one this release reads.`);
    return value;
  };
  if (tilt === "INCLUDE") {
    next();
    const angles = whole(next(), MAX_ANGLES, "tilt angles");
    for (let skip = 0; skip < angles * 2; skip += 1) next();
  }
  next(); next();
  const multiplier = next();
  const vertical = whole(next(), MAX_ANGLES, "vertical angles"), horizontal = whole(next(), MAX_ANGLES, "horizontal angles");
  const type = next();
  for (let skip = 0; skip < 4; skip += 1) next();
  const ballast = next();
  next(); next();
  if (type !== 1) throw new ProfileError(`This release reads type C photometry, which nearly every luminaire's file has; this file's is type ${type === 2 ? "B" : type === 3 ? "A" : "unknown"}.`);
  const thetas = Array.from({ length: vertical }, next), phis = Array.from({ length: horizontal }, next);
  const candela = Array.from({ length: vertical * horizontal }, next);
  const rising = (angles: readonly number[], most: number) => angles.every((angle, k) => angle >= 0 && angle <= most && (k === 0 || angle > angles[k - 1]!));
  if (!rising(thetas, 180) || !rising(phis, 360)) throw new ProfileError("The profile's angles do not rise from 0 to 180 and 360 degrees.");
  const scale = Math.abs(multiplier * ballast) > 0 ? Math.abs(multiplier * ballast) : 1;
  const brightest = Math.max(...candela);
  if (!(brightest > 0) || candela.some((value) => value < 0)) throw new ProfileError("The profile gives no light, or light below none.");
  const values = new Float32Array(PROFILE_THETA * PROFILE_PHI);
  for (let row = 0; row < PROFILE_PHI; row += 1) {
    const [low, high, share] = across(phis, (row / (PROFILE_PHI - 1)) * 360);
    for (let column = 0; column < PROFILE_THETA; column += 1) {
      const theta = (column / (PROFILE_THETA - 1)) * 180;
      const value = down(thetas, candela, low, theta) * (1 - share) + down(thetas, candela, high, theta) * share;
      values[row * PROFILE_THETA + column] = value / brightest;
    }
  }
  // Each cell's share of the sphere: sin θ dθ dφ, the last row being the first again.
  let flux = 0;
  for (let row = 0; row < PROFILE_PHI - 1; row += 1) {
    for (let column = 0; column < PROFILE_THETA; column += 1) flux += values[row * PROFILE_THETA + column]! * Math.sin((column / (PROFILE_THETA - 1)) * Math.PI);
  }
  flux *= (Math.PI / (PROFILE_THETA - 1)) * ((2 * Math.PI) / (PROFILE_PHI - 1));
  return { values, peak: brightest * scale, flux };
}

/** The light along one horizontal angle's row at a vertical angle: none outside the angles it gives, straight lines between them. */
function down(thetas: readonly number[], candela: readonly number[], row: number, theta: number): number {
  const last = thetas.length - 1, base = row * thetas.length;
  if (last === 0) return theta === thetas[0] ? candela[base]! : 0;
  if (theta < thetas[0]! || theta > thetas[last]!) return 0;
  let k = 0;
  while (k < last - 1 && thetas[k + 1]! < theta) k += 1;
  const share = (theta - thetas[k]!) / (thetas[k + 1]! - thetas[k]!);
  return candela[base + k]! * (1 - share) + candela[base + k + 1]! * share;
}

/**
 * The two horizontal angles' rows a horizontal angle lies between, and how far towards the second, after the
 * symmetry the angles given say: one angle for light the same all round; 0 to 90 for each quarter mirrored; 0 to
 * 180, mirrored across the 0-180 plane; 90 to 270, across the 90-270 plane; 0 to 360 (or short of it) all round.
 */
function across(phis: readonly number[], phi: number): [number, number, number] {
  const first = phis[0]!, last = phis[phis.length - 1]!;
  if (phis.length === 1) return [0, 0, 0];
  let angle = phi % 360;
  if (first === 0 && last === 90) { angle %= 180; if (angle > 90) angle = 180 - angle; }
  else if (first === 0 && last === 180) { if (angle > 180) angle = 360 - angle; }
  else if (first === 90 && last === 270) { if (angle < 90) angle = 180 - angle; else if (angle > 270) angle = 540 - angle; }
  if (angle <= first) return [0, 0, 0];
  if (angle >= last) {
    // All round short of 360: from the last angle back to the first.
    if (first === 0 && last > 180) return [phis.length - 1, 0, (angle - last) / (360 - last)];
    return [phis.length - 1, phis.length - 1, 0];
  }
  let k = 0;
  while (phis[k + 1]! < angle) k += 1;
  return [k, k + 1, (angle - phis[k]!) / (phis[k + 1]! - phis[k]!)];
}

const grids = new Map<string, ProfileGrid>();
const unreadable = new Set<string>();
function remember(digest: string, grid: ProfileGrid): void {
  grids.set(digest, grid);
  if (grids.size > 32) grids.delete(grids.keys().next().value!);
}
const textOf = (bytes: Uint8Array) => new TextDecoder("latin1").decode(bytes);

/** Reads a chosen file as a light profile, refusing what is too large or no profile this release reads. */
export async function readProfile(name: string, blob: Blob): Promise<LightProfile> {
  if (blob.size > MAX_PROFILE_BYTES) throw new ProfileError(`The profile is larger than ${MAX_PROFILE_BYTES / 1024 / 1024} MiB.`);
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const grid = parseIes(textOf(bytes));
  const profile = { name: imageName(name), sha256: hexDigest(await sha256(bytes)), bytes };
  remember(profile.sha256, grid);
  return profile;
}

/** A profile's grid, read once per profile while the last few dozen are kept; none when the file did not carry it or it cannot be read. */
export function profileGrid(profile: LightProfile | undefined): ProfileGrid | undefined {
  if (!profile?.bytes || unreadable.has(profile.sha256)) return undefined;
  let grid = grids.get(profile.sha256);
  if (!grid) {
    try {
      grid = parseIes(textOf(profile.bytes));
    } catch (error) {
      if (!(error instanceof ProfileError)) throw error;
      unreadable.add(profile.sha256);
      return undefined;
    }
    remember(profile.sha256, grid);
  }
  return grid;
}
