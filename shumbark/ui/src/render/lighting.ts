/**
 * Scene lights as three.js lights, for the viewports and for renders. A multiplier of 1 lights a white
 * surface facing the light fully, so lights have an intensity of π times the multiplier (three.js divides
 * diffuse light by π); the ambient light likewise. Classic lights do not fade unless their Decay says so,
 * and then only beyond Decay Start. A sky that lights the scene shows in viewports as a hemisphere light.
 * An area light is a spot light from the middle of its panel whose light fades out across a half turn, as a
 * panel's falls with the angle; the Path Tracer shines it from the panel itself.
 */
import { AmbientLight, Color, DirectionalLight, Group, HemisphereLight, Object3D, PointLight, SpotLight, Vector3, type Light } from "three";
import type { LightNode, Vec3 } from "../document/nodes";
import { sameSky, type Scene, type Sky } from "../document/scene";
import { rotationQuaternion } from "../document/transforms";
import { inWorld } from "../hierarchy/links";
import { bool, hex, num, text } from "../geometry/objects/params";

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
  if (node.kind === "area") return 2;
  const decay = text(node.params, "decay");
  return decay === "inverse_square" ? 2 : decay === "inverse" ? 1 : 0;
}

/** A light's intensity as three.js takes it. three.js divides by the distance to the decay's power, so Decay Start to the same power keeps the full multiplier there. */
export function lightIntensity(node: LightNode): number {
  const exponent = decayExponent(node);
  return num(node.params, "multiplier") * Math.PI * (exponent === 0 ? 1 : num(node.params, "decay_start") ** exponent);
}

/** One three.js light for a light that is on, aimed along its local -Z axis; undefined for a light that is off. */
export function threeLight(node: LightNode): Light | undefined {
  if (!bool(node.params, "on")) return undefined;
  const color = hex(node.params, "color");
  const exponent = decayExponent(node), intensity = lightIntensity(node);
  const position = new Vector3(...node.transform.position);
  let light: Light;
  if (node.kind === "omni") {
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

function spotLight(node: LightNode, color: number, intensity: number, exponent: number): SpotLight {
  const falloff = num(node.params, "falloff");
  const hotspot = Math.min(num(node.params, "hotspot"), falloff);
  // three.js takes the half-angle of the falloff cone and the share of it that fades, outside the hotspot.
  return new SpotLight(color, intensity, 0, (falloff * Math.PI) / 360, 1 - hotspot / falloff, exponent);
}

/**
 * How brightly an area light's face glows, in linear light: its intensity over the panel's area as the light's
 * scale makes it, so the panel gives as much light as the spot light that stands for it.
 */
export function panelGlow(node: LightNode): Color {
  const [sx, sy] = node.transform.scale;
  const area = num(node.params, "width") * num(node.params, "length") * Math.abs(sx * sy);
  return new Color(hex(node.params, "color")).multiplyScalar(bool(node.params, "on") ? lightIntensity(node) / Math.max(area, 1e-12) : 0);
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

/** A group holding the scene's lights and the ambient light; the viewports swap it in while the scene has lights. */
export class SceneLights {
  readonly root = new Group();
  #lights: readonly LightNode[] = [];
  #ambient = -1;
  #sky: Sky | undefined;

  /** Whether the scene has lights of its own, a sky that lights it among them, which then replace the default lighting. */
  get active(): boolean { return this.#lights.length > 0 || this.#sky !== undefined; }

  /** Rebuilds the lights when any of them, the sky's light or the ambient colour changed; says whether anything did. */
  sync(scene: Scene): boolean {
    const lights = sceneLightNodes(scene);
    const sky = skyLight(scene);
    if (lights.length === this.#lights.length && lights.every((node, index) => node === this.#lights[index])
      && scene.environment.ambient === this.#ambient && sameSky(sky, this.#sky)) return false;
    this.#lights = lights;
    this.#ambient = scene.environment.ambient;
    this.#sky = sky;
    this.#clear();
    if (!this.active) return true;
    this.root.add(ambientLight(scene));
    if (sky) this.root.add(hemisphereLight(sky));
    for (const node of lights) {
      const light = threeLight(node);
      if (!light) continue;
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
