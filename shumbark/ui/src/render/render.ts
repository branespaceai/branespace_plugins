/**
 * Render: the active viewport drawn at the output size in a short-lived WebGL context of its own, with
 * shadows and, when asked for and the size allows, twice the pixels in each direction averaged down for
 * smooth edges. Renders keep the width the viewport shows, so a different output shape adds or loses height.
 */
import { PCFShadowMap, WebGLRenderer } from "three";
import type { RenderSettings, Scene } from "../document/scene";
import { horizontalFov, verticalFov } from "../viewports/cameraViews";
import { viewCamera, type ViewCamera } from "../viewports/camera";
import { cameraFrame, type ViewState } from "../viewports/views";
import { buildRenderScene } from "./renderScene";

/** Above this many output pixels a render is not supersampled, which would need four times the memory. */
export const SUPERSAMPLE_PIXELS = 2048 * 2048;

export interface RenderResult {
  /** The image, at the output size. */
  readonly canvas: HTMLCanvasElement;
  readonly width: number;
  readonly height: number;
  readonly milliseconds: number;
  readonly supersampled: boolean;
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

export function renderImage(scene: Scene, view: ViewState, viewportAspect: number, settings: Pick<RenderSettings, "width" | "height" | "shadows" | "antialias">): RenderResult {
  const start = performance.now();
  const { width, height } = settings;
  const surface = document.createElement("canvas");
  let renderer: WebGLRenderer;
  try {
    renderer = new WebGLRenderer({ canvas: surface, antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  } catch {
    throw new RenderError("This browser could not create a WebGL2 context to render with.");
  }
  try {
    const gl = renderer.getContext();
    const dims = gl.getParameter(gl.MAX_VIEWPORT_DIMS) as ArrayLike<number>;
    const limit = Math.min(Number(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE)), Number(gl.getParameter(gl.MAX_TEXTURE_SIZE)), dims[0]!, dims[1]!);
    if (width > limit || height > limit) throw new RenderError(`This browser renders at most ${limit} pixels on a side.`);
    const factor = settings.antialias && width * 2 <= limit && height * 2 <= limit && width * height <= SUPERSAMPLE_PIXELS ? 2 : 1;
    renderer.setPixelRatio(1);
    renderer.setSize(width * factor, height * factor, false);
    renderer.shadowMap.enabled = settings.shadows;
    renderer.shadowMap.type = PCFShadowMap;
    const built = buildRenderScene(scene, { shadows: settings.shadows, frame: cameraFrame(view) });
    try {
      const reach = built.bounds.center.length() + built.bounds.radius;
      renderer.render(built.scene, renderCamera(view, viewportAspect, width / height, reach));
    } finally {
      built.dispose();
    }
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (!context) throw new RenderError("This browser could not hold the rendered image.");
    context.imageSmoothingEnabled = true;
    context.imageSmoothingQuality = "high";
    context.drawImage(surface, 0, 0, width, height);
    return { canvas, width, height, milliseconds: performance.now() - start, supersampled: factor > 1 };
  } finally {
    renderer.dispose();
    renderer.forceContextLoss();
  }
}

/** The image as PNG bytes. */
export function pngOf(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new RenderError("The image could not be encoded as PNG."))), "image/png");
  });
}
