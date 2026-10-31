/** A canvas for rasterising or compositing: a DOM canvas where there is a document, an OffscreenCanvas in a worker. */
export type RasterCanvas = HTMLCanvasElement | OffscreenCanvas;
export type Canvas2D = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;

export function createCanvas(width: number, height: number): RasterCanvas {
  if (typeof document !== "undefined" && typeof document.createElement === "function") {
    const canvas = document.createElement("canvas");
    canvas.width = width; canvas.height = height;
    return canvas;
  }
  if (typeof OffscreenCanvas === "undefined") throw new Error("No canvas is available here.");
  return new OffscreenCanvas(width, height);
}
// Both canvas kinds share these methods, but TypeScript cannot call an overloaded method through the union; the cast lives here only.
export function context2d(canvas: RasterCanvas): Canvas2D | null {
  return (canvas as HTMLCanvasElement).getContext("2d") as Canvas2D | null;
}
export function webgl2(canvas: RasterCanvas, options: WebGLContextAttributes): WebGL2RenderingContext | null {
  return (canvas as HTMLCanvasElement).getContext("webgl2", options);
}
