/**
 * Scene lights as three.js lights, for the viewports and for renders. A multiplier of 1 lights a white
 * surface facing the light fully, so lights have an intensity of π times the multiplier (three.js divides
 * diffuse light by π); the ambient light likewise. Classic lights do not fade unless their Decay says so,
 * and then only beyond Decay Start. A sky that lights the scene shows in viewports as a hemisphere light.
 * An area light is a spot light from the middle of its panel whose light fades out across a half turn, as a
 * panel's falls with the angle; the Path Tracer shines it from the panel itself. A Daylight's sun is a direct
 * light in lux, and its sky a picture round the scene (see daylight.ts); a Kelvin other than 6500 tints a light.
 * Lights in real units are in candela (lux for a direct light) over the square of a scene unit in metres, as
 * three.js measures distances in scene units; renders shine a light with a light profile from a point, the
 * profile shaping its light (see softShadows.ts), while viewports show it as if it had none.
 */
import { AmbientLight, Color, DirectionalLight, Group, HemisphereLight, LinearSRGBColorSpace, Object3D, PointLight, SpotLight, Vector3, type Light } from "three";
import { inRealUnits, lumensPerCandela } from "../document/lights";
import type { LightNode, Vec3 } from "../document/nodes";
import { METRES_PER_UNIT, sameSky, type Scene, type Sky, type Units } from "../document/scene";
import { rotationQuaternion } from "../document/transforms";
import { inWorld } from "../hierarchy/links";
import { bool, hex, num, text, type ParamValues } from "../geometry/objects/params";
import type { EnvironmentPicture } from "../textures/environment";
import { hdrPicture } from "../textures/hdr";
import { profileGrid } from "../textures/ies";
import { kelvinColor, skyPicture, sunLight } from "./daylight";

/** The scene's lights, each where the scene's links put it. */
export const sceneLightNodes = (scene: Scene): LightNode[] =>
  scene.nodes.flatMap((node) => (node.type === "light" ? [inWorld(scene, node)] : []));

/**
 * Default lighting follows the camera: a key light from the upper left in front and a dimmer fill from the
 * lower right behind, so shaded objects read well from every side, with some ambient light.
 */
export const DEFAULT_LIGHTING = {
  key: { right: -0.55, up: 0.75, back: 1, intensity: 2.4 },
  fill: { right: 0.6, up: -0.45, back: -0.7, intensity: 0.8 },
  ambient: 0.75,
} as const;

/** Aim a default light for a camera with these screen axes; a directional light shines from its position to the origin. */
export function aimDefaultLight(light: DirectionalLight, frame: { right: Vec3; up: Vec3; forward: Vec3 }, which: "key" | "fill"): void {
  const at = DEFAULT_LIGHTING[which];
  const axis = (index: 0 | 1 | 2) => frame.right[index] * at.right + frame.up[index] * at.up - frame.forward[index] * at.back;
  light.position.set(axis(0), axis(1), axis(2));
  light.intensity = at.intensity;
}

/** The power of the distance a light's brightness falls with: 0 for none, 1 for Inverse, 2 for Inverse Square, as an area light's always does. */
export function decayExponent(node: LightNode): number {
  if (node.kind === "area" || inRealUnits(node.params)) return 2;
  const decay = text(node.params, "decay");
  return decay === "inverse_square" ? 2 : decay === "inverse" ? 1 : 0;
}

/**
 * A light's intensity as three.js takes it. three.js divides by the distance to the decay's power, so Decay Start
 * to the same power keeps the full multiplier there. In real units: lux as it is; candela, or lumens over the
 * solid angle the light fills, over the square of a scene unit in metres; the Multiplier dims either.
 */
export function lightIntensity(node: LightNode, units: Units = "generic"): number {
  const multiplier = num(node.params, "multiplier"), unit = text(node.params, "units");
  if (unit === "lux") return num(node.params, "intensity") * multiplier;
  if (unit === "candela" || unit === "lumens") {
    const value = num(node.params, "intensity") * multiplier, metres = METRES_PER_UNIT[units];
    return (unit === "candela" ? value : value / lumensPerCandela(node.kind, node.params, profileGrid(node.profile)?.flux)) / (metres * metres);
  }
  const exponent = decayExponent(node);
  return multiplier * Math.PI * (exponent === 0 ? 1 : num(node.params, "decay_start") ** exponent);
}

/** A light's colour in linear light: its Color tinted by its Kelvin. */
const tinted = (node: LightNode) => new Color(hex(node.params, "color")).multiply(new Color().setRGB(...kelvinColor(num(node.params, "kelvin") || 6500), LinearSRGBColorSpace));

/**
 * One three.js light for a light that is on, aimed along its local -Z axis; undefined for a light that is off.
 * A Daylight shines along its sun's way, in lux, in the colour the air leaves it. With `profiled` (renders) a
 * light whose profile can be read is a point light, which the profile shapes in place of a spot light's cone.
 */
export function threeLight(node: LightNode, units: Units = "generic", profiled = false): Light | undefined {
  if (!bool(node.params, "on")) return undefined;
  const position = new Vector3(...node.transform.position);
  if (node.kind === "sun") {
    const sun = sunLight(node.params);
    const light = new DirectionalLight(new Color().setRGB(...sun.color, LinearSRGBColorSpace), sun.lux * num(node.params, "multiplier"));
    light.position.copy(position);
    light.target = new Object3D();
    light.target.position.copy(position).sub(new Vector3(...sun.direction));
    light.name = node.id;
    return light;
  }
  const color = tinted(node);
  const exponent = decayExponent(node), intensity = lightIntensity(node, units);
  let light: Light;
  if (node.kind === "omni" || (profiled && profileGrid(node.profile))) {
    light = new PointLight(color, intensity, 0, exponent);
  } else {
    const aimed = node.kind === "spot" ? spotLight(node, color, intensity, exponent)
      : node.kind === "area" ? new SpotLight(color, intensity, 0, Math.PI / 2, 1, exponent) : new DirectionalLight(color, intensity);
    // A target one unit ahead; it joins the light, so its matrix follows the light's group.
    aimed.target = new Object3D();
    aimed.target.position.copy(position).add(new Vector3(0, 0, -1).applyQuaternion(rotationQuaternion(node.transform.rotation)));
    light = aimed;
  }
  light.position.copy(position);
  light.name = node.id;
  return light;
}

function spotLight(node: LightNode, color: Color, intensity: number, exponent: number): SpotLight {
  const falloff = num(node.params, "falloff");
  const hotspot = Math.min(num(node.params, "hotspot"), falloff);
  // three.js takes the half-angle of the falloff cone and the share of it that fades, outside the hotspot.
  return new SpotLight(color, intensity, 0, (falloff * Math.PI) / 360, 1 - hotspot / falloff, exponent);
}

/**
 * How brightly an area light's face glows, in linear light: its intensity over the panel's area as the light's
 * scale makes it, so the panel gives as much light as the spot light that stands for it.
 */
export function panelGlow(node: LightNode, units: Units = "generic"): Color {
  const [sx, sy] = node.transform.scale;
  const area = num(node.params, "width") * num(node.params, "length") * Math.abs(sx * sy);
  return tinted(node).multiplyScalar(bool(node.params, "on") ? lightIntensity(node, units) / Math.max(area, 1e-12) : 0);
}

/** The ambient light renders and lit viewports use: the environment's colour at full strength. */
export function ambientLight(scene: Scene): AmbientLight {
  return new AmbientLight(scene.environment.ambient, Math.PI);
}

/** The scene's sky when it lights the scene, which then counts as one of the scene's lights. */
export const skyLight = (scene: Scene): Sky | undefined => (scene.environment.sky && scene.environment.sky.light > 0 ? scene.environment.sky : undefined);

/**
 * The sky's light as viewports show it: the sky's colour from above and the ground's from below, at the
 * sky's light level. Renders light with the sky itself instead.
 */
export function hemisphereLight(sky: Sky): HemisphereLight {
  const above = new Color(sky.horizon).lerp(new Color(sky.zenith), 0.6);
  const light = new HemisphereLight(above, new Color(sky.ground).lerp(new Color(sky.horizon), 0.1), (sky.light / 100) * Math.PI);
  light.position.set(0, 0, 1);
  return light;
}

const skies = new WeakMap<ParamValues, EnvironmentPicture>();
/**
 * What the scene shows round itself and lights by when that is a picture: its HDRI (turned by its rotation, times
 * its strength), or else the sky of its first Daylight that is on with Sky on.
 */
export function environmentPicture(scene: Scene): { picture: EnvironmentPicture; turn: number; strength: number } | undefined {
  const hdri = scene.environment.hdri, picture = hdri && hdrPicture(hdri.image);
  if (hdri && picture) return { picture, turn: (hdri.rotation * Math.PI) / 180, strength: hdri.strength };
  const daylight = sceneLightNodes(scene).find((node) => node.kind === "sun" && bool(node.params, "on") && bool(node.params, "sky"));
  if (!daylight) return undefined;
  let sky = skies.get(daylight.params);
  if (!sky) { sky = skyPicture(daylight.params); skies.set(daylight.params, sky); }
  return { picture: sky, turn: 0, strength: 1 };
}

/** What the viewports multiply light by: a physical camera's exposure, or nothing. */
const viewportScale = (scene: Scene) => (scene.render.physicalCamera ? 1 / (1.2 * 2 ** scene.render.ev) : 1);

/** A group holding the scene's lights and the ambient light; the viewports swap it in while the scene has lights. */
export class SceneLights {
  readonly root = new Group();
  #lights: readonly LightNode[] = [];
  #ambient = -1;
  #sky: Sky | undefined;
  #pictured: object | undefined;
  #scale = 1;
  #units: Units | undefined;

  /** Whether the scene has lights of its own, a sky that lights it among them, which then replace the default lighting. */
  get active(): boolean { return this.#lights.length > 0 || this.#sky !== undefined || this.#pictured !== undefined; }

  /**
   * Rebuilds the lights when any of them, the sky's light, the picture round the scene, the ambient colour or a
   * physical camera's exposure changed; says whether anything did. A Daylight's sky or an HDRI shows as a
   * hemisphere light of its brightness above and below.
   */
  sync(scene: Scene): boolean {
    const lights = sceneLightNodes(scene);
    const sky = skyLight(scene), pictured = environmentPicture(scene), scale = viewportScale(scene);
    if (lights.length === this.#lights.length && lights.every((node, index) => node === this.#lights[index]) && scene.environment.ambient === this.#ambient
      && sameSky(sky, this.#sky) && pictured?.picture === this.#pictured && scale === this.#scale && scene.units === this.#units) return false;
    this.#units = scene.units;
    this.#lights = lights;
    this.#ambient = scene.environment.ambient;
    this.#sky = sky;
    this.#pictured = pictured?.picture;
    this.#scale = scale;
    this.#clear();
    if (!this.active) return true;
    this.root.add(ambientLight(scene));
    if (pictured) this.root.add(pictureLight(pictured.picture, pictured.strength * scale));
    else if (sky) this.root.add(hemisphereLight(sky));
    for (const node of lights) {
      const light = threeLight(node, scene.units);
      if (!light) continue;
      light.intensity *= scale;
      this.root.add(light);
      if (light instanceof SpotLight || light instanceof DirectionalLight) this.root.add(light.target);
    }
    return true;
  }

  dispose(): void { this.#clear(); }

  #clear(): void {
    for (const child of [...this.root.children]) {
      this.root.remove(child);
      if (child instanceof PointLight || child instanceof SpotLight || child instanceof DirectionalLight || child instanceof AmbientLight || child instanceof HemisphereLight) child.dispose();
    }
  }
}

/** A picture round the scene as the viewports light by it: its average light above and below the horizon. */
function pictureLight(picture: EnvironmentPicture, strength: number): HemisphereLight {
  const above = [0, 0, 0], below = [0, 0, 0], half = picture.height / 2;
  for (let row = 0; row < picture.height; row += 1) {
    const into = row < half ? above : below;
    for (let index = row * picture.width * 3; index < (row + 1) * picture.width * 3; index += 1) into[index % 3]! += picture.data[index]!;
  }
  const average = (sums: number[]) => new Color().setRGB(...(sums.map((sum) => (sum / (half * picture.width)) * strength) as [number, number, number]), LinearSRGBColorSpace);
  const light = new HemisphereLight(average(above), average(below), Math.PI);
  light.position.set(0, 0, 1);
  return light;
}
