/**
 * Material Editor sample slots: a sphere in a material, lit by a key, a fill and a back light, over a
 * checker so opacity shows. One WebGL context serves every slot while the editor is open.
 */
import { DirectionalLight, Mesh, PerspectiveCamera, Scene, SphereGeometry, WebGLRenderer } from "three";
import type { Material } from "../document/materials";
import { surfaceFor } from "./renderScene";

const CHECKER = ["#3c3c3c", "#5c5c5c"] as const;

export class MaterialPreview {
  readonly #renderer: WebGLRenderer;
  readonly #scene = new Scene();
  readonly #camera = new PerspectiveCamera(30, 1, 0.1, 20);
  readonly #sphere = new Mesh(new SphereGeometry(1, 48, 32));

  /** Throws when the browser cannot create a WebGL2 context. */
  constructor(readonly size: number) {
    this.#renderer = new WebGLRenderer({ canvas: document.createElement("canvas"), antialias: true, alpha: true, preserveDrawingBuffer: true });
    this.#renderer.setPixelRatio(1);
    this.#renderer.setSize(size, size, false);
    this.#renderer.setClearColor(0x000000, 0);
    this.#camera.position.set(0, 0, 4.2);
    this.#camera.lookAt(0, 0, 0);
    const light = (x: number, y: number, z: number, intensity: number) => {
      const directional = new DirectionalLight(0xffffff, intensity * Math.PI);
      directional.position.set(x, y, z);
      return directional;
    };
    this.#scene.add(this.#sphere, light(-3, 3, 4, 0.9), light(4, -1, 2, 0.35), light(1, 2, -5, 0.6));
  }

  /** Draws `material` into `target`, a 2D canvas of the preview size. */
  draw(material: Material, target: HTMLCanvasElement): void {
    const context = target.getContext("2d");
    if (!context) return;
    const previous = this.#sphere.material;
    this.#sphere.material = surfaceFor(material, 0);
    if (!Array.isArray(previous)) previous.dispose();
    this.#renderer.render(this.#scene, this.#camera);
    const cell = this.size / 8;
    for (let row = 0; row < 8; row += 1) {
      for (let column = 0; column < 8; column += 1) {
        context.fillStyle = CHECKER[(row + column) % 2]!;
        context.fillRect(column * cell, row * cell, cell, cell);
      }
    }
    context.drawImage(this.#renderer.domElement, 0, 0, target.width, target.height);
  }

  dispose(): void {
    this.#sphere.geometry.dispose();
    const material = this.#sphere.material;
    if (!Array.isArray(material)) material.dispose();
    this.#renderer.dispose();
    this.#renderer.forceContextLoss();
  }
}
