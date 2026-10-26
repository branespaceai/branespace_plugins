/**
 * Scene lights as three.js lights, for the viewports and for renders. Classic lights do not fade with
 * distance and a multiplier of 1 lights a white surface facing the light fully, so lights have no decay and
 * an intensity of π times the multiplier (three.js divides diffuse light by π); the ambient light likewise.
 */
import { AmbientLight, DirectionalLight, Group, Object3D, PointLight, SpotLight, Vector3, type Light } from "three";
import type { LightNode, Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { rotationQuaternion } from "../document/transforms";
import { bool, hex, num } from "../geometry/objects/params";

export const sceneLightNodes = (scene: Scene): LightNode[] => scene.nodes.filter((node): node is LightNode => node.type === "light");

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

/** One three.js light for a light that is on, aimed along its local -Z axis; undefined for a light that is off. */
export function threeLight(node: LightNode): Light | undefined {
  if (!bool(node.params, "on")) return undefined;
  const color = hex(node.params, "color");
  const intensity = num(node.params, "multiplier") * Math.PI;
  const position = new Vector3(...node.transform.position);
  let light: Light;
  if (node.kind === "omni") {
    light = new PointLight(color, intensity, 0, 0);
  } else {
    const aimed = node.kind === "spot" ? spotLight(node, color, intensity) : new DirectionalLight(color, intensity);
    // A target one unit ahead; it joins the light, so its matrix follows the light's group.
    aimed.target = new Object3D();
    aimed.target.position.copy(position).add(new Vector3(0, 0, -1).applyQuaternion(rotationQuaternion(node.transform.rotation)));
    light = aimed;
  }
  light.position.copy(position);
  light.name = node.id;
  return light;
}

function spotLight(node: LightNode, color: number, intensity: number): SpotLight {
  const falloff = num(node.params, "falloff");
  const hotspot = Math.min(num(node.params, "hotspot"), falloff);
  // three.js takes the half-angle of the falloff cone and the share of it that fades, outside the hotspot.
  return new SpotLight(color, intensity, 0, (falloff * Math.PI) / 360, 1 - hotspot / falloff, 0);
}

/** The ambient light renders and lit viewports use: the environment's colour at full strength. */
export function ambientLight(scene: Scene): AmbientLight {
  return new AmbientLight(scene.environment.ambient, Math.PI);
}

/** A group holding the scene's lights and the ambient light; the viewports swap it in while the scene has lights. */
export class SceneLights {
  readonly root = new Group();
  #lights: readonly LightNode[] = [];
  #ambient = -1;

  /** Whether the scene has lights of its own, which then replace the default lighting. */
  get active(): boolean { return this.#lights.length > 0; }

  /** Rebuilds the lights when any of them or the ambient colour changed; says whether anything did. */
  sync(scene: Scene): boolean {
    const lights = sceneLightNodes(scene);
    if (lights.length === this.#lights.length && lights.every((node, index) => node === this.#lights[index]) && scene.environment.ambient === this.#ambient) return false;
    this.#lights = lights;
    this.#ambient = scene.environment.ambient;
    this.#clear();
    if (lights.length === 0) return true;
    this.root.add(ambientLight(scene));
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
      if (child instanceof PointLight || child instanceof SpotLight || child instanceof DirectionalLight || child instanceof AmbientLight) child.dispose();
    }
  }
}
