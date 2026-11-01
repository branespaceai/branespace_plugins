/**
 * Render: the active viewport drawn at the output size in a short-lived WebGL context of its own, with
 * shadows, maps at full size, reflections and refraction, ambient occlusion, tone mapping and exposure and,
 * when asked for, up to four times the pixels in each direction averaged down for smooth edges, as many as
 * fit a fixed pixel budget. Renders keep the width the viewport shows, so a different output shape adds or
 * loses height. A render waits for its maps' pictures to decode first.
 */
import { ACESFilmicToneMapping, AgXToneMapping, BasicShadowMap, DoubleSide, LinearToneMapping, Mesh, NeutralToneMapping, WebGLRenderer, type ToneMapping as ThreeToneMapping } from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { GTAOPass } from "three/examples/jsm/postprocessing/GTAOPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { exposureScale, type RenderSettings, type Scene, type ToneMapping } from "../document/scene";
import { MapTextures } from "../textures/cache";
import { MAP_SLOTS } from "../textures/maps";
import { horizontalFov, verticalFov } from "../viewports/cameraViews";
import { viewCamera, type ViewCamera } from "../viewports/camera";
import { cameraFrame, type ViewState } from "../viewports/views";
import { GLARE_SHARE, GlarePass } from "./glare";
import { captureReflections } from "./reflections";
import { buildRenderScene, fitSunShadows, type RenderScene } from "./renderScene";

/** Procedural maps in renders, pixels a side. */
export const RENDER_MAP_SIZE = 1024;
/** Supersampled pixels a render may draw, which its buffers and ambient occlusion multiply. */
export const SUPERSAMPLE_PIXELS = 3840 * 2160;
/** An automatic occlusion radius is this share of the size of what renders. */
export const AUTOMATIC_OCCLUSION = 0.04;

/** No tone mapping clips at white, as three.js's linear mapping does; unlike none, it applies the exposure too. */
const TONE_MAPPERS: Readonly<Record<ToneMapping, ThreeToneMapping>> = {
  none: LinearToneMapping, neutral: NeutralToneMapping, agx: AgXToneMapping, filmic: ACESFilmicToneMapping,
};

export interface RenderResult {
  /** The image, at the output size. */
  readonly canvas: HTMLCanvasElement;
  readonly width: number;
  readonly height: number;
  readonly milliseconds: number;
  /** How many times the pixels each way it drew to average them down: 1 when it did not. */
  readonly supersample: number;
  /** Whether the background was left out. */
  readonly transparent: boolean;
  /** The Path Tracer's samples a pixel; scanline renders have none. */
  readonly samples?: number;
}

export class RenderError extends Error {}

/** The render camera for a view shown in a viewport of `viewportAspect`, framed for an output of `outputAspect`. */
export function renderCamera(view: ViewState, viewportAspect: number, outputAspect: number, reach: number): ViewCamera {
  if (view.kind === "ortho") {
    const halfWidth = view.halfHeight * viewportAspect;
    return viewCamera({ ...view, halfHeight: halfWidth / outputAspect }, outputAspect, reach).camera;
  }
  return viewCamera({ ...view, fov: verticalFov(horizontalFov(view.fov, viewportAspect), outputAspect) }, outputAspect, reach).camera;
}

/** How many times the pixels each way an antialiased render draws: the most of four, three and two that fit. */
export function supersampling(width: number, height: number, limit: number): number {
  for (const factor of [4, 3, 2]) {
    if (width * factor <= limit && height * factor <= limit && width * height * factor * factor <= SUPERSAMPLE_PIXELS) return factor;
  }
  return 1;
}

/** The occlusion radius in scene units: the one set, or a share of the size of what renders. */
export const occlusionRadius = (settings: Pick<RenderSettings, "occlusionRadius">, built: Pick<RenderScene, "bounds">): number =>
  settings.occlusionRadius ?? Math.max(1e-3, built.bounds.radius * 2 * AUTOMATIC_OCCLUSION);

/** One WebGL context with its map textures, kept for every frame of a sequence; a single render makes and drops one. */
/** three.js's output shader reads the rendered picture with this line. */
const OUTPUT_READ = "gl_FragColor = texture2D( tDiffuse, vUv );";
/**
 * three.js's output shader with the light it reads held at the largest half float: the picture is rendered into
 * half floats, where light above 65,504 is infinite, which Neutral and Filmic tone mapping turn black.
 */
export const heldOutput = (shader: string): string => shader.replace(OUTPUT_READ, `${OUTPUT_READ}\n\t\t\tgl_FragColor.rgb = min( gl_FragColor.rgb, vec3( 65504.0 ) );`);
const LOST = "The graphics card stopped the render; the scene or its shadow maps may be too heavy for it.";

export class FrameRenderer {
  readonly #surface = document.createElement("canvas");
  readonly #renderer: WebGLRenderer;
  readonly #textures: MapTextures;
  readonly #limit: number;
  readonly #maxTexture: number;
  /** Set when the graphics card takes the context away: a render then draws nothing. */
  #lost = false;

  /** Throws a RenderError when the browser cannot create a WebGL2 context. */
  constructor() {
    try {
      this.#renderer = new WebGLRenderer({ canvas: this.#surface, alpha: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    } catch {
      throw new RenderError("This browser could not create a WebGL2 context to render with.");
    }
    this.#surface.addEventListener("webglcontextlost", () => { this.#lost = true; });
    const gl = this.#renderer.getContext();
    const dims = gl.getParameter(gl.MAX_VIEWPORT_DIMS) as ArrayLike<number>;
    this.#maxTexture = Number(gl.getParameter(gl.MAX_TEXTURE_SIZE));
    this.#limit = Math.min(Number(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE)), this.#maxTexture, dims[0]!, dims[1]!);
    this.#textures = new MapTextures({ size: RENDER_MAP_SIZE, anisotropy: Math.min(8, this.#renderer.capabilities.getMaxAnisotropy()) });
  }

  async render(scene: Scene, view: ViewState, viewportAspect: number, settings: Omit<RenderSettings, "extra">): Promise<RenderResult> {
    const start = performance.now();
    const { width, height } = settings;
    const renderer = this.#renderer, textures = this.#textures;
    if (this.#lost) throw new RenderError(LOST);
    if (width > this.#limit || height > this.#limit) throw new RenderError(`This browser renders at most ${this.#limit} pixels on a side.`);
    for (const material of scene.materials) for (const slot of MAP_SLOTS) textures.channel(material, slot);
    await textures.ready();
    const disposables: { dispose(): void }[] = [];
    try {
      const factor = settings.antialias ? supersampling(width, height, this.#limit) : 1;
      const [drawWidth, drawHeight] = [width * factor, height * factor];
      renderer.setPixelRatio(1);
      renderer.setSize(drawWidth, drawHeight, false);
      renderer.shadowMap.enabled = settings.shadows;
      // Plain depths, which softShadows.ts softens by each light's size.
      renderer.shadowMap.type = BasicShadowMap;
      renderer.toneMapping = TONE_MAPPERS[settings.toneMapping];
      renderer.toneMappingExposure = exposureScale(settings);
      renderer.setClearColor(0x000000, settings.transparent ? 0 : 1);
      const built = buildRenderScene(scene, {
        shadows: settings.shadows, frame: cameraFrame(view), orthographic: view.kind === "ortho", transparent: settings.transparent, maxShadowSize: this.#maxTexture,
        shadowQuality: settings.shadowQuality, textures,
      });
      // three.js tilts bumps with the height across a pixel; a supersampled pixel is smaller, so its bumps grow to match.
      if (factor > 1) built.scene.traverse((object) => { if (object instanceof Mesh) for (const surface of [object.material].flat()) if (surface.bumpMap) surface.bumpScale *= factor; });
      disposables.push(built, captureReflections(renderer, built));
      const camera = renderCamera(view, viewportAspect, width / height, built.bounds.center.length() + built.bounds.radius);
      if (settings.shadows) fitSunShadows(built, camera);
      // The scene renders into a buffer that keeps light above white; ambient occlusion darkens it, and the
      // output pass maps it to the screen's range with the tone mapping and exposure.
      const composer = new EffectComposer(renderer);
      disposables.push(composer);
      composer.setPixelRatio(1);
      composer.setSize(drawWidth, drawHeight);
      composer.addPass(new RenderPass(built.scene, camera));
      if (settings.occlusion && settings.occlusionStrength > 0) {
        const occlusion = new GTAOPass(built.scene, camera, drawWidth, drawHeight);
        disposables.push(occlusion);
        // Surfaces seen from behind occlude too, as every surface renders from both sides.
        occlusion.normalMaterial.side = DoubleSide;
        const radius = occlusionRadius(settings, built);
        occlusion.updateGtaoMaterial({ radius, thickness: radius, distanceExponent: 1, distanceFallOff: 1, scale: 1, samples: 16, screenSpaceRadius: false });
        // Supersampled renders denoise over as many of their pixels as one output pixel covers.
        occlusion.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 4 * factor, rings: 2, samples: 16 });
        occlusion.blendIntensity = settings.occlusionStrength / 100;
        composer.addPass(occlusion);
      }
      if (settings.glare > 0) {
        const glare = new GlarePass(drawWidth, drawHeight, (settings.glare / 100) * GLARE_SHARE);
        disposables.push(glare);
        composer.addPass(glare);
      }
      const output = new OutputPass();
      output.material.fragmentShader = heldOutput(output.material.fragmentShader);
      disposables.push(output);
      composer.addPass(output);
      composer.render();
      if (this.#lost) throw new RenderError(LOST);
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const context = canvas.getContext("2d");
      if (!context) throw new RenderError("This browser could not hold the rendered image.");
      context.imageSmoothingEnabled = true;
      context.imageSmoothingQuality = "high";
      context.drawImage(this.#surface, 0, 0, width, height);
      return { canvas, width, height, milliseconds: performance.now() - start, supersample: factor, transparent: settings.transparent };
    } finally {
      for (const item of disposables.reverse()) item.dispose();
    }
  }

  dispose(): void {
    this.#textures.dispose();
    this.#renderer.dispose();
    this.#renderer.forceContextLoss();
  }
}

export async function renderImage(scene: Scene, view: ViewState, viewportAspect: number, settings: Omit<RenderSettings, "extra">): Promise<RenderResult> {
  const renderer = new FrameRenderer();
  try {
    return await renderer.render(scene, view, viewportAspect, settings);
  } finally {
    renderer.dispose();
  }
}

/** The image as PNG bytes. */
export function pngOf(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new RenderError("The image could not be encoded as PNG."))), "image/png");
  });
}
