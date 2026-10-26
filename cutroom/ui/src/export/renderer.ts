import { ArrayBufferTarget, Muxer } from "mp4-muxer";
import type { IsoMedia } from "../media/iso";
import type { SourceLookup } from "../media/source";
import { VideoReader } from "../media/videoReader";
import { Compositor } from "../render/compositor";
import { buildLayers, clipsNeededAt, mediaTimeFor } from "../render/layers";
import { clipEnd, isGenerated, timelineDuration, type TimelineClip, type TimelineDocument } from "../timeline/model";
import { mixTimelineAudio } from "./audio";

export type RenderSources = SourceLookup;
export interface RenderOptions {
  width: number; height: number; fps: number; videoBitrate: number; audioBitrate: number;
  signal?: AbortSignal;
  onProgress?: (fraction: number, stage: string) => void;
}
export interface RenderFacts {
  width: number; height: number; fps: number; frames: number; duration_ms: number; size_bytes: number;
  video_codec: string; audio_codec: string | null; video_bitrate: number; render_ms: number;
}
const MAX_EXPORT_US = 20 * 60 * 1_000_000;
const FRAME_WAIT_MS = 4;
const FRAME_WAIT_LIMIT = 6_000;

/** Pulls frames in order from a streaming reader so each export frame costs one decode, not a keyframe re-decode. */
class ExportLane {
  private pending: VideoFrame[] = [];
  private current: VideoFrame | null = null;
  private failure: string | null = null;
  readonly reader: VideoReader;
  constructor(media: IsoMedia, readonly clip: TimelineClip, start_us: number, end_us: number) {
    this.reader = new VideoReader(media, media.video!);
    this.reader.start(start_us, (frame) => this.pending.push(frame), (message) => { this.failure = message; }, end_us);
  }
  /** The frame shown at the media time: the latest decoded frame whose timestamp is not after it. */
  async frameAt(media_us: number): Promise<VideoFrame | null> {
    const started = performance.now();
    for (;;) {
      if (this.failure) throw new Error(this.failure);
      while (this.pending.length && this.pending[0]!.timestamp <= media_us) { this.current?.close(); this.current = this.pending.shift()!; }
      const nextReady = this.pending.length > 0 || (this.reader.exhausted && this.reader.pendingDecodes === 0);
      if (nextReady) return this.current;
      this.reader.pump(12);
      if (performance.now() - started > FRAME_WAIT_LIMIT) throw new Error("The decoder stalled during the render.");
      await new Promise((resolve) => setTimeout(resolve, FRAME_WAIT_MS));
    }
  }
  dispose(): void { this.reader.dispose(); for (const frame of this.pending) frame.close(); this.current?.close(); this.pending = []; this.current = null; }
}

/** Renders the timeline to an MP4 in memory: compositor frames through VideoEncoder, mixed audio through AudioEncoder, mp4-muxer container. */
export async function renderTimeline(document: TimelineDocument, sources: RenderSources, options: RenderOptions): Promise<{ file: File; facts: RenderFacts }> {
  const started = performance.now();
  const duration_us = Math.min(timelineDuration(document), MAX_EXPORT_US);
  if (duration_us <= 0) throw new Error("The timeline is empty.");
  if (typeof VideoEncoder === "undefined") throw new Error("WebCodecs encoding is not available in this browser.");
  const { width, height, fps, signal } = options;
  const videoConfig: VideoEncoderConfig = { codec: height > 1080 ? "avc1.640033" : "avc1.640028", width, height, bitrate: options.videoBitrate, framerate: fps, avc: { format: "avc" } };
  const support = await VideoEncoder.isConfigSupported(videoConfig);
  if (!support.supported) throw new Error(`The browser cannot encode H.264 at ${width} x ${height}.`);
  const audioConfig: AudioEncoderConfig = { codec: "mp4a.40.2", sampleRate: 48000, numberOfChannels: 2, bitrate: options.audioBitrate };
  const canEncodeAudio = typeof AudioEncoder !== "undefined" && (await AudioEncoder.isConfigSupported(audioConfig)).supported === true;
  options.onProgress?.(0, "Mixing audio");
  const mixed = canEncodeAudio ? await mixTimelineAudio(document, sources, duration_us, 48000, signal, (fraction) => options.onProgress?.(fraction * 0.1, "Mixing audio")) : null;
  const muxer = new Muxer({ target: new ArrayBufferTarget(), fastStart: "in-memory",
    video: { codec: "avc", width, height, frameRate: fps }, ...(mixed ? { audio: { codec: "aac", numberOfChannels: 2, sampleRate: 48000 } } : {}) });
  const failures: string[] = [];
  const canvas = document_createCanvas(width, height);
  const compositor = new Compositor(canvas);
  const lanes = new Map<string, ExportLane>();
  const encoder = new VideoEncoder({ output: (chunk, meta) => muxer.addVideoChunk(chunk, meta), error: (error) => failures.push(error.message) });
  encoder.configure(videoConfig);
  const frameDuration = Math.round(1_000_000 / fps);
  const totalFrames = Math.ceil(duration_us / frameDuration);
  try {
    for (let index = 0; index < totalFrames; index++) {
      if (signal?.aborted) throw new Error("Render cancelled.");
      const time_us = index * frameDuration;
      const needed = clipsNeededAt(document, time_us).filter((clip) => !isGenerated(document.media.find((item) => item.id === clip.media_id)));
      for (const clip of needed) {
        if (lanes.has(clip.id)) continue;
        const source = sources.media(clip.media_id);
        if (source?.kind !== "iso" || !source.iso.video) continue;
        const media = source.iso;
        const outgoingUntil = Math.max(clipEnd(clip), ...document.clips.filter((item) => item.track === clip.track && item.start_us === clipEnd(clip) && item.transition_in).map((item) => item.start_us + item.transition_in!.duration_us));
        lanes.set(clip.id, new ExportLane(media, clip, mediaTimeFor(clip, time_us), Math.min(media.duration_us || Number.MAX_SAFE_INTEGER, mediaTimeFor(clip, outgoingUntil))));
      }
      for (const [id, lane] of lanes) if (!needed.some((clip) => clip.id === id)) { lane.dispose(); lanes.delete(id); }
      const frames = new Map<string, VideoFrame | ImageBitmap | null>();
      for (const clip of needed) {
        const source = sources.media(clip.media_id);
        if (source?.kind === "image") { frames.set(clip.id, source.bitmap); continue; }
        const lane = lanes.get(clip.id); frames.set(clip.id, lane ? await lane.frameAt(mediaTimeFor(clip, time_us)) : null);
      }
      compositor.render(buildLayers(document, time_us, (clip) => frames.get(clip.id) ?? null, width, height));
      const frame = new VideoFrame(canvas, { timestamp: time_us, duration: frameDuration });
      encoder.encode(frame, { keyFrame: index % Math.round(fps) === 0 });
      frame.close();
      while (encoder.encodeQueueSize > 4) await new Promise((resolve) => setTimeout(resolve, FRAME_WAIT_MS));
      if (failures.length) throw new Error(failures.join(" "));
      if (index % 5 === 0) options.onProgress?.(0.1 + (0.85 * index) / totalFrames, `Encoding frame ${index + 1} of ${totalFrames}`);
    }
    await encoder.flush();
    encoder.close();
    if (mixed) {
      options.onProgress?.(0.96, "Encoding audio");
      const audioEncoder = new AudioEncoder({ output: (chunk, meta) => muxer.addAudioChunk(chunk, meta), error: (error) => failures.push(error.message) });
      audioEncoder.configure(audioConfig);
      const step = 1024; const total = Math.min(mixed.length, Math.ceil((duration_us / 1_000_000) * 48000));
      const left = mixed.getChannelData(0); const right = mixed.numberOfChannels > 1 ? mixed.getChannelData(1) : left;
      for (let offset = 0; offset < total; offset += step) {
        if (signal?.aborted) throw new Error("Render cancelled.");
        const count = Math.min(step, total - offset);
        const data = new Float32Array(count * 2);
        for (let frame = 0; frame < count; frame++) { data[frame * 2] = left[offset + frame]!; data[frame * 2 + 1] = right[offset + frame]!; }
        audioEncoder.encode(new AudioData({ format: "f32", sampleRate: 48000, numberOfChannels: 2, numberOfFrames: count, timestamp: Math.round((offset * 1_000_000) / 48000), data }));
        if (audioEncoder.encodeQueueSize > 16) await new Promise((resolve) => setTimeout(resolve, FRAME_WAIT_MS));
      }
      await audioEncoder.flush();
      audioEncoder.close();
    }
    if (failures.length) throw new Error(failures.join(" "));
    muxer.finalize();
    const buffer = muxer.target.buffer;
    if (!buffer) throw new Error("The render could not be muxed.");
    const file = new File([buffer], `cutroom-render-${height}p.mp4`, { type: "video/mp4" });
    options.onProgress?.(1, "Done");
    return { file, facts: { width, height, fps, frames: totalFrames, duration_ms: Math.round(duration_us / 1000), size_bytes: buffer.byteLength,
      video_codec: videoConfig.codec, audio_codec: mixed ? "mp4a.40.2" : null, video_bitrate: options.videoBitrate, render_ms: Math.round(performance.now() - started) } };
  } finally {
    for (const lane of lanes.values()) lane.dispose();
    if (encoder.state !== "closed") encoder.close();
    compositor.dispose();
  }
}
function document_createCanvas(width: number, height: number): HTMLCanvasElement {
  const canvas = window.document.createElement("canvas");
  canvas.width = width; canvas.height = height;
  return canvas;
}
