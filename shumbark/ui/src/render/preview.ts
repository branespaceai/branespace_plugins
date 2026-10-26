/**
 * Material Editor sample slots: a sphere in a material, lit by a key, a fill and a back light, in front of a
 * checker so opacity and refraction show, mirroring a neutral studio gradient. One WebGL context serves every
 * slot while the editor is open; `onReady` says when a map's picture has decoded, so the slots draw again.
 */
import {
  DataTexture, DirectionalLight, Mesh, MeshBasicMaterial, NearestFilter, PerspectiveCamera, PlaneGeometry, RepeatWrapping, Scene,
  SphereGeometry, SRGBColorSpace, WebGLRenderer,
} from "three";
import type { Material } from "../document/materials";
import { MapTextures } from "../textures/cache";
import { skyCube, STUDIO_SKY } from "../textures/environment";
import { MAP_SLOTS } from "../textures/maps";
import { VIEWPORT_MAP_SIZE } from "../viewports/objects";
import { surfaceFor } from "./renderScene";

const CHECKER = [0x3c, 0x5c] as const;
/** The backdrop fills the camera's view, eight checks a side. */
const BACKDROP = { size: 3.2, distance: -1.6 } as const;

export class MaterialPreview {
  readonly #renderer: WebGLRenderer;
  readonly #scene = new Scene();
  readonly #camera = new PerspectiveCamera(30, 1, 0.1, 20);
  readonly #sphere = new Mesh(new SphereGeometry(1, 48, 32));
  readonly #backdrop = new Mesh(new PlaneGeometry(BACKDROP.size, BACKDROP.size), new MeshBasicMaterial({ map: checker() }));
  readonly #textures: MapTextures;
  readonly #environment = skyCube(STUDIO_SKY);

  /** Throws when the browser cannot create a WebGL2 context. */
  constructor(readonly size: number, onReady?: () => void) {
    this.#renderer = new WebGLRenderer({ canvas: document.createElement("canvas"), antialias: true, preserveDrawingBuffer: true });
    this.#renderer.setPixelRatio(1);
    this.#renderer.setSize(size, size, false);
    this.#textures = new MapTextures({ size: VIEWPORT_MAP_SIZE, ...(onReady ? { onReady } : {}) });
    this.#camera.position.set(0, 0, 4.2);
    this.#camera.lookAt(0, 0, 0);
    const light = (x: number, y: number, z: number, intensity: number) => {
      const directional = new DirectionalLight(0xffffff, intensity * Math.PI);
      directional.position.set(x, y, z);
      return directional;
    };
    this.#backdrop.position.z = BACKDROP.distance;
    this.#scene.add(this.#backdrop, this.#sphere, light(-3, 3, 4, 0.9), light(4, -1, 2, 0.35), light(1, 2, -5, 0.6));
  }

  /** Draws `material` into `target`, a 2D canvas of the preview size. */
  draw(material: Material, target: HTMLCanvasElement): void {
    const context = target.getContext("2d");
    if (!context) return;
    const previous = this.#sphere.material;
    this.#sphere.material = surfaceFor(material, 0, { textures: this.#textures, environment: this.#environment, thickness: 1.5 });
    if (!Array.isArray(previous)) previous.dispose();
    this.#renderer.render(this.#scene, this.#camera);
    context.drawImage(this.#renderer.domElement, 0, 0, target.width, target.height);
  }

  /** Lets go of the map textures none of `materials` uses. */
  keep(materials: readonly Material[]): void {
    this.#textures.keep(new Set(materials.flatMap((material) => MAP_SLOTS.flatMap((slot) => this.#textures.key(material, slot) ?? []))));
  }

  dispose(): void {
    this.#sphere.geometry.dispose();
    const material = this.#sphere.material;
    if (!Array.isArray(material)) material.dispose();
    this.#backdrop.geometry.dispose();
    this.#backdrop.material.map?.dispose();
    this.#backdrop.material.dispose();
    this.#textures.dispose();
    this.#environment.dispose();
    this.#renderer.dispose();
    this.#renderer.forceContextLoss();
  }
}

/** Two by two checks, repeated four times each way. */
function checker(): DataTexture {
  const data = new Uint8Array(2 * 2 * 4);
  [0, 1, 1, 0].forEach((shade, at) => data.set([CHECKER[shade]!, CHECKER[shade]!, CHECKER[shade]!, 255], at * 4));
  const texture = new DataTexture(data, 2, 2);
  texture.magFilter = texture.minFilter = NearestFilter;
  texture.wrapS = texture.wrapT = RepeatWrapping;
  texture.repeat.set(4, 4);
  texture.colorSpace = SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}
