import { probeAudioFile, type AudioProbe } from "./audioProbe";
import type { AudioTrackInfo, IsoMedia, VideoTrackInfo } from "./iso";
import type { TimelineMedia } from "../timeline/model";

/** What the players, the artwork and the renderer consume: a demuxed ISO file, a decoded still or a decoded audio file.
 *  Session memory only; a document refers to media by id, name, size and fingerprint, never by these objects. */
export type MediaSource = IsoSource | ImageSource | AudioSource;
/** MP4, MOV or M4A: samples stay in the file and stream through WebCodecs on demand. */
export interface IsoSource { kind: "iso"; file: File; iso: IsoMedia }
/** A still image held as one bitmap; `width` and `height` are the file's own, the bitmap is at most MAX_IMAGE_SIDE on a side.
 *  The bitmap is stored bottom-up (`imageOrientation: "flipY"`): WebGL ignores UNPACK_FLIP_Y_WEBGL for bitmaps, so this is what the
 *  compositor's flipped upload path expects; a 2D canvas consumer flips it back (see artwork.stillStrip). */
export interface ImageSource { kind: "image"; file: File; bitmap: ImageBitmap; width: number; height: number }
/** A plain audio file (MP3, WAV, OGG, FLAC) decoded whole at DECODE_SAMPLE_RATE; bounded by the audio ceilings below. */
export interface AudioSource { kind: "audio"; file: File; buffer: AudioBuffer; duration_us: number; sampleRate: number; channels: number }
export interface SourceLookup { media(id: string): MediaSource | null }

/** Stills larger than this on a side are downscaled for playback (4096 squared RGBA is 64 MiB); the facts keep the file's size. */
export const MAX_IMAGE_SIDE = 4096;
/** Plain audio is decoded whole, so the encoded file is capped before it is read into memory. */
export const MAX_AUDIO_FILE_BYTES = 128 * 1024 * 1024;
/** Ten minutes of stereo float at 48 kHz is 230 MB; longer files are refused before decoding when the probe knows the length, and after it otherwise. */
export const MAX_AUDIO_DURATION_US = 600_000_000;
export const MAX_AUDIO_CHANNELS = 2;
export const DECODE_SAMPLE_RATE = 48000;

export function isoSource(iso: IsoMedia): IsoSource { return { kind: "iso", file: iso.file, iso }; }
export function isoVideo(source: MediaSource | null | undefined): VideoTrackInfo | null { return source?.kind === "iso" ? source.iso.video : null; }
export function isoAudio(source: MediaSource | null | undefined): AudioTrackInfo | null { return source?.kind === "iso" ? source.iso.audio : null; }
/** Zero for a still: like a title it has no length of its own and takes the default clip length. */
export function sourceDuration(source: MediaSource | null | undefined): number {
  if (!source) return 0;
  return source.kind === "iso" ? source.iso.duration_us : source.kind === "audio" ? source.duration_us : 0;
}
export function sourceHasVideo(source: MediaSource | null | undefined): boolean { return source?.kind === "image" || isoVideo(source) !== null; }
export function sourceHasAudio(source: MediaSource | null | undefined): boolean { return source?.kind === "audio" || isoAudio(source) !== null; }
export function sourceSize(source: MediaSource | null | undefined): { width: number; height: number } | null {
  if (source?.kind === "image") return { width: source.width, height: source.height };
  const video = isoVideo(source);
  return video ? { width: video.width, height: video.height } : null;
}
/** The timeline's description of a session source: kind, length, dimensions and the fingerprint that relinks it later. */
export function describeSource(id: string, source: MediaSource, fingerprint: string): TimelineMedia {
  const size = sourceSize(source);
  return { id, name: source.file.name, size_bytes: source.file.size, fingerprint, duration_us: sourceDuration(source),
    width: size?.width ?? null, height: size?.height ?? null, has_video: sourceHasVideo(source), has_audio: sourceHasAudio(source),
    kind: source.kind === "iso" ? "file" : source.kind };
}
/** Scales a size down to fit a square of `max`, keeping the aspect ratio and at least one pixel; smaller sizes pass unchanged. */
export function fitWithin(width: number, height: number, max = MAX_IMAGE_SIDE): { width: number; height: number } {
  const longest = Math.max(width, height);
  if (longest <= max) return { width, height };
  const scale = max / longest;
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}
/** Decodes a still once at its own size, then keeps a bitmap no larger than MAX_IMAGE_SIDE on a side, stored bottom-up for the compositor. */
export async function openImageSource(file: File): Promise<ImageSource> {
  if (typeof createImageBitmap === "undefined") throw new Error("This browser cannot decode images here.");
  let bitmap = await createImageBitmap(file, { imageOrientation: "flipY", premultiplyAlpha: "none" });
  const width = bitmap.width; const height = bitmap.height;
  if (!width || !height) { bitmap.close(); throw new Error("The image has no pixels."); }
  const fitted = fitWithin(width, height);
  if (fitted.width !== width || fitted.height !== height) {
    const smaller = await createImageBitmap(bitmap, { resizeWidth: fitted.width, resizeHeight: fitted.height, resizeQuality: "high", premultiplyAlpha: "none" });
    bitmap.close();
    bitmap = smaller;
  }
  return { kind: "image", file, bitmap, width, height };
}
/** Why a plain audio file cannot be decoded within the ceilings, or null when it may be. Unknown lengths pass to the post-decode check. */
export function audioProblem(size_bytes: number, probe: Pick<AudioProbe, "duration_us" | "channels"> | null): string | null {
  if (size_bytes > MAX_AUDIO_FILE_BYTES) return `Audio files above ${MAX_AUDIO_FILE_BYTES / 1_048_576} MiB are not decoded in the browser's memory; MP4 and M4A stream from the file.`;
  if (probe?.duration_us !== null && probe?.duration_us !== undefined && probe.duration_us > MAX_AUDIO_DURATION_US) return `Audio longer than ${MAX_AUDIO_DURATION_US / 60_000_000} minutes is not decoded in the browser's memory; MP4 and M4A stream from the file.`;
  if (probe?.channels !== null && probe?.channels !== undefined && probe.channels > MAX_AUDIO_CHANNELS) return "Audio with more than two channels is not supported.";
  return null;
}
/** Decodes a plain audio file whole through decodeAudioData, refusing it when the probe or the decoded result exceeds the ceilings. */
export async function openAudioSource(file: File, probe?: AudioProbe): Promise<AudioSource> {
  const known = probe ?? await probeAudioFile(file);
  const problem = audioProblem(file.size, known);
  if (problem) throw new Error(problem);
  if (typeof OfflineAudioContext === "undefined") throw new Error("This browser cannot decode audio here.");
  const context = new OfflineAudioContext(1, 1, DECODE_SAMPLE_RATE);
  const buffer = await context.decodeAudioData(await file.arrayBuffer());
  const duration_us = Math.round(buffer.duration * 1_000_000);
  const after = audioProblem(file.size, { duration_us, channels: buffer.numberOfChannels });
  if (after) throw new Error(after);
  if (!buffer.length) throw new Error("The audio file holds no samples.");
  return { kind: "audio", file, buffer, duration_us, sampleRate: buffer.sampleRate, channels: buffer.numberOfChannels };
}
/** Releases what a source holds outside the JavaScript heap; the ISO index and audio buffers are plain memory and need nothing. */
export function disposeSource(source: MediaSource | null | undefined): void {
  if (source?.kind === "image") { try { source.bitmap.close(); } catch { /* already closed */ } }
}
