import { decodeAudioRange } from "../export/audio";
import type { IsoMedia } from "./iso";
import { VideoReader } from "./videoReader";

/** Browser-side pictures for the bin and the timeline: a filmstrip of poster frames and a waveform. Never part of a document. */
export interface Artwork { strip: string | null; frames: number; waveform: string | null; waveform_us: number }
export const STRIP_FRAMES = 8;
export const STRIP_FRAME_WIDTH = 96;
export const STRIP_FRAME_HEIGHT = 54;
export const WAVEFORM_BINS = 1024;
export const WAVEFORM_HEIGHT = 40;
/** Waveforms cover at most this much of a file so long recordings stay cheap to open. */
export const WAVEFORM_LIMIT_US = 600_000_000;

function canvas2d(width: number, height: number): { canvas: HTMLCanvasElement; context: CanvasRenderingContext2D } | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = width; canvas.height = height;
  const context = canvas.getContext("2d");
  return context ? { canvas, context } : null;
}
/** Decodes evenly spaced poster frames into one strip image; a frame that fails to decode stays black. */
/** Two seconds per poster frame, within a small budget, so long files still get a readable strip. */
export function stripFrameCount(duration_us: number): number {
  return Math.min(48, Math.max(STRIP_FRAMES, Math.ceil(duration_us / 2_000_000)));
}
export async function filmstrip(media: IsoMedia, frames = stripFrameCount(media.duration_us)): Promise<string | null> {
  const track = media.video;
  if (!track || !track.samples.length) return null;
  const surface = canvas2d(STRIP_FRAME_WIDTH * frames, STRIP_FRAME_HEIGHT);
  if (!surface) return null;
  surface.context.fillStyle = "#000";
  surface.context.fillRect(0, 0, surface.canvas.width, surface.canvas.height);
  const duration = track.duration_us || media.duration_us;
  const reader = new VideoReader(media, track);
  try {
    for (let index = 0; index < frames; index++) {
      const frame = await reader.frameAt(Math.floor(((index + 0.5) / frames) * duration)).catch(() => null);
      if (!frame) continue;
      try {
        const scale = Math.min(STRIP_FRAME_WIDTH / frame.displayWidth, STRIP_FRAME_HEIGHT / frame.displayHeight);
        const width = Math.max(1, Math.round(frame.displayWidth * scale)); const height = Math.max(1, Math.round(frame.displayHeight * scale));
        surface.context.drawImage(frame, index * STRIP_FRAME_WIDTH + Math.floor((STRIP_FRAME_WIDTH - width) / 2), Math.floor((STRIP_FRAME_HEIGHT - height) / 2), width, height);
      } finally { frame.close(); }
    }
  } finally { reader.dispose(); }
  return surface.canvas.toDataURL("image/jpeg", 0.72);
}
/** Folds decoded samples into per-bin peaks (0..1); `frame` is the chunk's first sample index, `total` the span the bins cover. */
export function accumulatePeaks(peaks: Float32Array, planes: Float32Array[], frame: number, total: number): void {
  const bins = peaks.length;
  if (!bins || total <= 0) return;
  for (const plane of planes) {
    for (let index = 0; index < plane.length; index++) {
      const at = frame + index;
      if (at < 0 || at >= total) continue;
      const bin = Math.min(bins - 1, Math.floor((at / total) * bins));
      const value = Math.abs(plane[index]!);
      if (value > peaks[bin]!) peaks[bin] = value;
    }
  }
}
/** Peaks over the first part of the file's audio, bounded by WAVEFORM_LIMIT_US. */
export async function audioPeaks(media: IsoMedia, bins = WAVEFORM_BINS): Promise<Float32Array | null> {
  const track = media.audio;
  if (!track || !track.samples.length) return null;
  const end_us = Math.min(media.duration_us || track.duration_us, WAVEFORM_LIMIT_US);
  if (end_us <= 0) return null;
  const total = Math.ceil((end_us / 1_000_000) * track.sampleRate);
  const peaks = new Float32Array(bins);
  const decoded = await decodeAudioRange(media, 0, end_us, (chunk) => accumulatePeaks(peaks, chunk.planes, chunk.frame, total));
  return decoded ? peaks : null;
}
/** Draws symmetric peak bars into a strip image. */
export function waveformImage(peaks: Float32Array, color: string, height = WAVEFORM_HEIGHT): string | null {
  const surface = canvas2d(peaks.length, height);
  if (!surface) return null;
  const middle = height / 2;
  surface.context.fillStyle = color;
  for (let index = 0; index < peaks.length; index++) {
    const half = Math.max(0.5, peaks[index]! * middle);
    surface.context.fillRect(index, middle - half, 1, half * 2);
  }
  return surface.canvas.toDataURL("image/png");
}
/** Everything the browser can picture about a file; failures leave the slot empty rather than failing the import. */
export async function generateArtwork(media: IsoMedia, waveformColor: string): Promise<Artwork> {
  const frames = stripFrameCount(media.duration_us);
  const strip = media.video ? await filmstrip(media, frames).catch(() => null) : null;
  const peaks = media.audio ? await audioPeaks(media).catch(() => null) : null;
  const waveform = peaks ? waveformImage(peaks, waveformColor) : null;
  return { strip, frames: strip ? frames : 0, waveform, waveform_us: waveform ? Math.min(media.duration_us || media.audio!.duration_us, WAVEFORM_LIMIT_US) : 0 };
}
/** CSS background geometry that maps a clip's in/out window onto its media artwork: the image spans the whole media. */
export function artworkWindow(media_duration_us: number, in_us: number, clip_duration_us: number, clipWidthPx: number): { widthPx: number; offsetPx: number } {
  if (media_duration_us <= 0 || clip_duration_us <= 0 || clipWidthPx <= 0) return { widthPx: clipWidthPx, offsetPx: 0 };
  const pxPerUs = clipWidthPx / clip_duration_us;
  return { widthPx: media_duration_us * pxPerUs, offsetPx: -in_us * pxPerUs };
}
