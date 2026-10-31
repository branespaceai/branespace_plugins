/**
 * Daylight in real units: where the sun stands for a latitude, a day and a solar time (or an azimuth and an
 * altitude), how strong and what colour its light is after crossing the air (Rayleigh scattering and aerosols by
 * turbidity, over Kasten and Young's air mass), and the clear sky round it by Preetham, Shirley and Smits's
 * model. The sun's light is in lux on a surface facing it and the sky's in candela per square metre, so a camera
 * exposure near EV 15 shows a sunny day. Colour temperatures for the other lights are worked out here too.
 */
import type { Vec3 } from "../document/nodes";
import { num, text, type ParamValues } from "../geometry/objects/params";
import type { EnvironmentPicture } from "../textures/environment";

/** The sun's disc, degrees across, by which the Path Tracer softens its shadows. */
export const SUN_SPREAD = 0.53;
/** Sunlight above the air, in lux. */
const SUN_LUX = 128000;
const RADIANS = Math.PI / 180;
const MONTH_STARTS = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
/** Red, green and blue's wavelengths in micrometres, through which the air reddens the sun. */
const WAVELENGTHS = [0.68, 0.55, 0.44];
const luminance = (r: number, g: number, b: number) => 0.2126 * r + 0.7152 * g + 0.0722 * b;

/** The way to the sun: Z up, east along +X and north along +Y before North Direction turns them about Z. */
export function sunDirection(params: ParamValues): Vec3 {
  let east: number, north: number, up: number;
  if (text(params, "position") === "manual") {
    const azimuth = num(params, "azimuth") * RADIANS, altitude = num(params, "altitude") * RADIANS;
    east = Math.sin(azimuth) * Math.cos(altitude);
    north = Math.cos(azimuth) * Math.cos(altitude);
    up = Math.sin(altitude);
  } else {
    const day = MONTH_STARTS[Math.min(12, Math.max(1, num(params, "month"))) - 1]! + num(params, "day");
    const declination = -23.44 * RADIANS * Math.cos((2 * Math.PI * (day + 10)) / 365);
    const hour = (num(params, "hour") - 12) * 15 * RADIANS, latitude = num(params, "latitude") * RADIANS;
    east = -Math.cos(declination) * Math.sin(hour);
    north = Math.cos(latitude) * Math.sin(declination) - Math.sin(latitude) * Math.cos(declination) * Math.cos(hour);
    up = Math.sin(latitude) * Math.sin(declination) + Math.cos(latitude) * Math.cos(declination) * Math.cos(hour);
  }
  const turn = num(params, "north") * RADIANS;
  return [east * Math.cos(turn) - north * Math.sin(turn), east * Math.sin(turn) + north * Math.cos(turn), up];
}

/** The sun's light where it reaches the ground: its way, its colour (luminance 1) and lux on a surface facing it; none below the horizon. */
export function sunLight(params: ParamValues): { direction: Vec3; color: Vec3; lux: number } {
  const direction = sunDirection(params);
  const altitude = Math.asin(Math.max(-1, Math.min(1, direction[2]))) / RADIANS;
  if (altitude <= 0) return { direction, color: [1, 1, 1], lux: 0 };
  const mass = 1 / (Math.sin(altitude * RADIANS) + 0.50572 * (altitude + 6.07995) ** -1.6364);
  const aerosols = 0.04608 * num(params, "turbidity") - 0.04586;
  const [r, g, b] = WAVELENGTHS.map((wave) => Math.exp(-mass * (0.008735 * wave ** -4.08 + aerosols * wave ** -1.3))) as [number, number, number];
  const through = luminance(r, g, b);
  return { direction, color: [r / through, g / through, b / through], lux: SUN_LUX * through };
}

// The Perez distribution's five coefficients for luminance and the two chromaticities, each a * turbidity + b.
const PEREZ = [
  [0.1787, -1.463, -0.3554, 0.4275, -0.0227, 5.3251, 0.1206, -2.5771, -0.067, 0.3703],
  [-0.0193, -0.2592, -0.0665, 0.0008, -0.0004, 0.2125, -0.0641, -0.8989, -0.0033, 0.0452],
  [-0.0167, -0.2608, -0.095, 0.0092, -0.0079, 0.2102, -0.0441, -1.6537, -0.0109, 0.0529],
];
// The zenith's chromaticities: rows for turbidity squared, turbidity and 1, columns for the sun's zenith angle cubed, squared, itself and 1.
const ZENITH_X = [[0.00166, -0.00375, 0.00209, 0], [-0.02903, 0.06377, -0.03202, 0.00394], [0.11693, -0.21196, 0.06052, 0.25886]];
const ZENITH_Y = [[0.00275, -0.0061, 0.00317, 0], [-0.04214, 0.0897, -0.04153, 0.00516], [0.15346, -0.26756, 0.0667, 0.26688]];

/**
 * The clear sky's light in each direction, linear red, green and blue in candela per square metre. Below the
 * horizon it is ground lit by it, a grey of 0.3 of the horizon's brightness; with the sun below the horizon it
 * fades out by six degrees under it.
 */
export function clearSky(sun: Vec3, turbidity: number): (x: number, y: number, z: number) => Vec3 {
  const t = turbidity;
  const length = Math.hypot(...sun) || 1, height = sun[2] / length;
  const fade = Math.min(1, Math.max(0, (height + Math.sin(6 * RADIANS)) / Math.sin(6 * RADIANS)));
  // The model holds for a sun at or above the horizon, so a lower one is taken at the horizon.
  const across = Math.hypot(sun[0], sun[1]) || 1, low = Math.max(0, height);
  const way: Vec3 = height >= 0 ? [sun[0] / length, sun[1] / length, height] : [sun[0] / across, sun[1] / across, 0];
  const s = Math.acos(low);
  const coefficients = PEREZ.map((row) => [0, 1, 2, 3, 4].map((index) => row[index * 2]! * t + row[index * 2 + 1]!));
  const perez = (c: number[], theta: number, gamma: number) =>
    (1 + c[0]! * Math.exp(c[1]! / Math.max(Math.cos(theta), 0.01))) * (1 + c[2]! * Math.exp(c[3]! * gamma) + c[4]! * Math.cos(gamma) ** 2);
  const chi = (4 / 9 - t / 120) * (Math.PI - 2 * s);
  const polynomial = (m: number[][]) => [t * t, t, 1].reduce((sum, weight, row) => sum + weight * (((m[row]![0]! * s + m[row]![1]!) * s + m[row]![2]!) * s + m[row]![3]!), 0);
  const zenith = [Math.max(0, (4.0453 * t - 4.971) * Math.tan(chi) - 0.2155 * t + 2.4192) * 1000 * fade, polynomial(ZENITH_X), polynomial(ZENITH_Y)];
  const atZenith = coefficients.map((c) => perez(c, 0, s));
  const at = (x: number, y: number, z: number): Vec3 => {
    const theta = Math.acos(Math.max(0, Math.min(1, z))), gamma = Math.acos(Math.max(-1, Math.min(1, x * way[0] + y * way[1] + z * way[2])));
    const [luminous, cx, cy] = coefficients.map((c, index) => (zenith[index]! * perez(c, theta, gamma)) / atZenith[index]!) as [number, number, number];
    const big = (cx / cy) * luminous, small = ((1 - cx - cy) / cy) * luminous;
    return [
      Math.max(0, 3.2406 * big - 1.5372 * luminous - 0.4986 * small),
      Math.max(0, -0.9689 * big + 1.8758 * luminous + 0.0415 * small),
      Math.max(0, 0.0557 * big - 0.204 * luminous + 1.057 * small),
    ];
  };
  return (x, y, z) => {
    const size = Math.hypot(x, y, z) || 1;
    if (z >= 0) return at(x / size, y / size, z / size);
    const across = Math.hypot(x, y) || 1, horizon = at(x / across, y / across, 0);
    const grey = 0.3 * luminance(...horizon);
    return [grey, grey, grey];
  };
}

/** A Daylight's sky as an environment picture, `width` by half as many pixels, times its Sky Multiplier. */
export function skyPicture(params: ParamValues, width = 256): EnvironmentPicture {
  const height = width / 2, sky = clearSky(sunDirection(params), num(params, "turbidity")), strength = num(params, "sky_multiplier");
  const data = new Float32Array(width * height * 3);
  for (let row = 0; row < height; row += 1) {
    const theta = ((row + 0.5) / height) * Math.PI;
    for (let column = 0; column < width; column += 1) {
      const phi = ((column + 0.5) / width - 0.5) * 2 * Math.PI;
      const light = sky(Math.sin(theta) * Math.cos(phi), Math.sin(theta) * Math.sin(phi), Math.cos(theta));
      for (let channel = 0; channel < 3; channel += 1) data[(row * width + column) * 3 + channel] = light[channel]! * strength;
    }
  }
  return { width, height, data };
}

/**
 * Multipliers of a light's colour for a colour temperature (Kim and others' fit to the Planckian locus, 1667 to
 * 25000 K): 6500 K is white, and the brightness stays.
 */
export function kelvinColor(kelvin: number): Vec3 {
  const raw = (temperature: number): Vec3 => {
    const k = Math.min(25000, Math.max(1667, temperature)), k1 = 1e3 / k, k2 = k1 * k1, k3 = k2 * k1;
    const x = k <= 4000 ? -0.2661239 * k3 - 0.2343589 * k2 + 0.8776956 * k1 + 0.17991 : -3.0258469 * k3 + 2.1070379 * k2 + 0.2226347 * k1 + 0.24039;
    const y = k <= 2222 ? -1.1063814 * x ** 3 - 1.3481102 * x ** 2 + 2.18555832 * x - 0.20219683
      : k <= 4000 ? -0.9549476 * x ** 3 - 1.37418593 * x ** 2 + 2.09137015 * x - 0.16748867 : 3.081758 * x ** 3 - 5.8733867 * x ** 2 + 3.75112997 * x - 0.37001483;
    const big = x / y, small = (1 - x - y) / y;
    return [3.2406 * big - 1.5372 - 0.4986 * small, -0.9689 * big + 1.8758 + 0.0415 * small, 0.0557 * big - 0.204 + 1.057 * small];
  };
  const white = raw(6500), color = raw(kelvin).map((value, index) => Math.max(0, value / white[index]!)) as [number, number, number];
  const bright = luminance(...color) || 1;
  return [color[0] / bright, color[1] / bright, color[2] / bright];
}
