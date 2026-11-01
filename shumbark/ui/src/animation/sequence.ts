/**
 * Rendering a range of frames: each frame's scene and view (a viewport looking through a camera follows the
 * camera's keys) drawn one after another in one context, by the scanline renderer or the Path Tracer, each kept
 * as PNG bytes. Cancelling keeps the frames drawn so far; the window shows each frame as it arrives.
 */
import { sceneAt } from "../document/animation";
import type { RenderSettings, Scene } from "../document/scene";
import { FrameRenderer, pngOf, type RenderResult } from "../render/render";
import type { ViewState } from "../viewports/views";

export interface RenderedFrame {
  readonly frame: number;
  readonly png: Blob;
}

/** What draws a sequence's frames, one after another, until it is disposed of: the scanline FrameRenderer unless given. */
export interface SequenceRenderer {
  render(scene: Scene, view: ViewState, viewportAspect: number, settings: Omit<RenderSettings, "extra">, index: number): Promise<RenderResult>;
  dispose(): void;
}

export interface SequenceOptions {
  readonly stored: Scene;
  readonly frames: readonly number[];
  readonly viewAt: (scene: Scene, frame: number) => ViewState;
  readonly viewportAspect: number;
  readonly settings: Omit<RenderSettings, "extra">;
  readonly onFrame: (rendered: RenderedFrame, result: RenderResult, index: number) => void;
  readonly cancelled: () => boolean;
  readonly renderer?: SequenceRenderer;
}

export async function renderSequence(options: SequenceOptions): Promise<RenderedFrame[]> {
  const renderer = options.renderer ?? new FrameRenderer();
  const done: RenderedFrame[] = [];
  try {
    for (const [index, frame] of options.frames.entries()) {
      if (options.cancelled()) break;
      const scene = sceneAt(options.stored, frame);
      const result = await renderer.render(scene, options.viewAt(scene, frame), options.viewportAspect, options.settings, index);
      // A frame cancelled before its first sample holds no picture, and is no frame of the sequence.
      if (options.cancelled() && result.samples === 0) break;
      const rendered = { frame, png: await pngOf(result.canvas) };
      done.push(rendered);
      options.onFrame(rendered, result, index);
      // A moment between frames, so the window shows each one and Cancel can be pressed; a message, unlike
      // a timer, is not slowed to once a second while the page is in the background.
      await new Promise<void>((resolve) => {
        const channel = new MessageChannel();
        channel.port1.onmessage = () => { channel.port1.close(); resolve(); };
        channel.port2.postMessage(undefined);
      });
    }
  } finally {
    renderer.dispose();
  }
  return done;
}

/** A frame's file name in a sequence: the scene's name and the frame number, four digits at least. */
export function frameFileName(base: string, frame: number): string {
  return `${base}_${frame < 0 ? "-" : ""}${String(Math.abs(frame)).padStart(4, "0")}.png`;
}

/** A rendered frame's PNG as a canvas to show again. */
export async function frameCanvas(png: Blob): Promise<HTMLCanvasElement> {
  const bitmap = await createImageBitmap(png);
  const canvas = document.createElement("canvas");
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0);
  bitmap.close();
  return canvas;
}
