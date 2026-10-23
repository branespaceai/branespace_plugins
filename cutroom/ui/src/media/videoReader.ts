import { readRanges } from "./bytes";
import { sampleIndexAt, syncIndexBefore, type IsoMedia, type SampleRef, type VideoTrackInfo } from "./iso";

const PREFETCH = 24;
const MAX_PENDING = 12;
const QUEUE_LIMIT = 6;
const SEEK_TIMEOUT_MS = 4000;

function chunkFor(sample: SampleRef, data: Uint8Array): EncodedVideoChunk {
  return new EncodedVideoChunk({ type: sample.sync ? "key" : "delta", timestamp: sample.cts_us, duration: sample.duration_us, data });
}

/** Decodes one video track with WebCodecs: single frames for scrubbing, or a stream of frames for playback. */
export class VideoReader {
  readonly track: VideoTrackInfo;
  private readonly media: IsoMedia;
  private decoder: VideoDecoder | null = null;
  private outputs: VideoFrame[] = [];
  private generation = 0;
  private streaming = false;
  private cursor = 0;
  private cache: { start: number; data: Uint8Array[] } | null = null;
  private feeding = false;
  private flushed = false;
  private end_us = Number.MAX_SAFE_INTEGER;
  private onOutput: ((frame: VideoFrame) => void) | null = null;
  private onFailure: ((message: string) => void) | null = null;

  constructor(media: IsoMedia, track: VideoTrackInfo) { this.media = media; this.track = track; }

  static async supported(track: VideoTrackInfo): Promise<string | null> {
    if (typeof VideoDecoder === "undefined") return "WebCodecs video decoding is not available in this browser.";
    try {
      const support = await VideoDecoder.isConfigSupported(VideoReader.config(track));
      return support.supported ? null : `The browser cannot decode ${track.codec}.`;
    } catch (error) { return error instanceof Error ? error.message : "The decoder configuration was rejected."; }
  }
  private static config(track: VideoTrackInfo): VideoDecoderConfig {
    const config: VideoDecoderConfig = { codec: track.codec, codedWidth: track.width, codedHeight: track.height, hardwareAcceleration: "no-preference" };
    if (track.description) config.description = track.description;
    return config;
  }
  private configure(): VideoDecoder {
    this.closeOutputs();
    if (this.decoder && this.decoder.state !== "closed") { try { this.decoder.close(); } catch { /* already closed */ } }
    const generation = this.generation;
    const decoder = new VideoDecoder({
      output: (frame) => {
        if (generation !== this.generation) { frame.close(); return; }
        if (this.onOutput) this.onOutput(frame); else this.outputs.push(frame);
      },
      error: (error) => { if (generation === this.generation) this.onFailure?.(error.message); },
    });
    decoder.configure(VideoReader.config(this.track));
    this.decoder = decoder;
    return decoder;
  }
  private async bytes(start: number, count: number): Promise<Uint8Array[]> {
    const end = Math.min(this.track.samples.length, start + count);
    if (this.cache && this.cache.start <= start && this.cache.start + this.cache.data.length >= end) return this.cache.data.slice(start - this.cache.start, end - this.cache.start);
    const data = await readRanges(this.media.file, this.track.samples.slice(start, end));
    this.cache = { start, data };
    return data;
  }
  private closeOutputs(): void { for (const frame of this.outputs) frame.close(); this.outputs = []; }

  /** Decodes from the previous sync sample and returns the frame shown at the time, or null past the end. */
  async frameAt(time_us: number): Promise<VideoFrame | null> {
    const samples = this.track.samples;
    if (!samples.length) return null;
    this.stop();
    const generation = ++this.generation;
    const target = sampleIndexAt(samples, time_us);
    const start = syncIndexBefore(samples, target);
    const end = Math.min(samples.length, target + 3);
    const decoder = this.configure();
    const data = await this.bytes(start, end - start);
    if (generation !== this.generation) return null;
    const wanted = samples[target]!.cts_us;
    let failure: string | null = null;
    this.onFailure = (message) => { failure = message; };
    for (let index = start; index < end; index++) decoder.decode(chunkFor(samples[index]!, data[index - start]!));
    const flushed = await Promise.race([
      decoder.flush().then(() => true, () => false),
      new Promise<false>((resolve) => setTimeout(() => resolve(false), SEEK_TIMEOUT_MS)),
    ]);
    if (generation !== this.generation) { this.closeOutputs(); return null; }
    if (!flushed && !this.outputs.length) {
      this.stop();
      throw new Error(failure ?? "The decoder did not return a frame in time.");
    }
    let chosen: VideoFrame | null = null;
    for (const frame of this.outputs) {
      if (frame.timestamp <= wanted && (!chosen || frame.timestamp > chosen.timestamp)) { chosen?.close(); chosen = frame; }
      else frame.close();
    }
    this.outputs = [];
    return chosen;
  }

  /** Streams decoded frames from the given time; the consumer owns and closes each frame. */
  start(time_us: number, onFrame: (frame: VideoFrame) => void, onFailure: (message: string) => void, end_us = Number.MAX_SAFE_INTEGER): void {
    this.stop();
    const generation = ++this.generation;
    const samples = this.track.samples;
    this.end_us = end_us;
    this.cursor = syncIndexBefore(samples, sampleIndexAt(samples, time_us));
    this.streaming = true;
    this.flushed = false;
    this.onOutput = onFrame;
    this.onFailure = onFailure;
    this.configure();
    void this.feed(generation);
  }
  /** Lets the consumer ask for more frames once it has room. */
  pump(room: number): void { void this.feed(this.generation, room); }
  /** Number of frames the decoder still holds; used by the player for backpressure. */
  get pendingDecodes(): number { return this.decoder?.decodeQueueSize ?? 0; }
  get exhausted(): boolean { return this.flushed; }

  /** Pulls more samples into the decoder while the consumer has room. */
  async feed(generation: number, roomFor = MAX_PENDING): Promise<void> {
    if (!this.streaming || this.feeding || generation !== this.generation) return;
    this.feeding = true;
    try {
      const samples = this.track.samples;
      while (this.streaming && generation === this.generation && this.cursor < samples.length && samples[this.cursor]!.dts_us <= this.end_us) {
        const decoder = this.decoder;
        if (!decoder || decoder.state !== "configured" || decoder.decodeQueueSize >= QUEUE_LIMIT || roomFor <= 0) break;
        const batch = await this.bytes(this.cursor, PREFETCH);
        if (!this.streaming || generation !== this.generation) return;
        for (let index = 0; index < batch.length && decoder.decodeQueueSize < QUEUE_LIMIT + PREFETCH; index++) {
          decoder.decode(chunkFor(samples[this.cursor]!, batch[index]!));
          this.cursor++;
          roomFor--;
        }
        if (roomFor <= 0) break;
      }
      if (this.streaming && generation === this.generation && (this.cursor >= samples.length || samples[this.cursor]!.dts_us > this.end_us) && !this.flushed) {
        this.flushed = true;
        await this.decoder?.flush().catch(() => undefined);
      }
    } finally { this.feeding = false; }
  }
  stop(): void {
    this.streaming = false;
    this.onOutput = null;
    this.onFailure = null;
    this.generation++;
    if (this.decoder && this.decoder.state !== "closed") { try { this.decoder.close(); } catch { /* already closed */ } }
    this.decoder = null;
    this.closeOutputs();
  }
  dispose(): void { this.stop(); this.cache = null; }
}
