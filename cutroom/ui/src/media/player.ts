import { AudioReader, startBuffer } from "./audioReader";
import { sourceDuration, sourceSize, type MediaSource } from "./source";
import { VideoReader } from "./videoReader";
import type { RasterCanvas } from "../render/canvas";
import type { Compositor } from "../render/compositor";
import { imageSize, type ClipImage } from "../render/layers";
import { IDENTITY_TRANSFORM } from "../timeline/model";

export type PlayerState = "idle" | "loading" | "ready" | "playing" | "paused" | "ended" | "error";
export interface PlayerCallbacks { onTime(time_us: number): void; onState(state: PlayerState, message: string | null): void }
const MAX_PENDING = 12;
const MAX_CANVAS_WIDTH = 1280;
const PUMP_INTERVAL_MS = 40;

/** Plays one source on a canvas: ISO video frames from the VideoReader and audio through Web Audio on one shared clock,
 *  a still as a single picture, a decoded audio file from its buffer. */
export class Player {
  private source: MediaSource | null = null;
  private video: VideoReader | null = null;
  private audio: AudioReader | null = null;
  private still: ImageBitmap | null = null;
  private bufferNode: AudioBufferSourceNode | null = null;
  private pending: VideoFrame[] = [];
  private current: VideoFrame | null = null;
  private time_us = 0;
  private playing = false;
  private frame = 0;
  private pumpTimer = 0;
  private dirty = false;
  private context: AudioContext | null = null;
  private gain: GainNode | null = null;
  private clockStart = 0;
  private clockMedia_us = 0;
  private mutedValue = false;
  private failure: string | null = null;
  private loadGeneration = 0;
  private seekGeneration = 0;

  constructor(private readonly compositor: Compositor, private readonly callbacks: PlayerCallbacks) {}
  private get canvas(): RasterCanvas { return this.compositor.canvas; }

  get duration_us(): number { return sourceDuration(this.source); }
  get time(): number { return this.time_us; }
  get muted(): boolean { return this.mutedValue; }
  set muted(value: boolean) { this.mutedValue = value; if (this.gain) this.gain.gain.value = value ? 0 : 1; }
  get hasVideo(): boolean { return this.video !== null || this.still !== null; }

  private state(state: PlayerState, message: string | null = null): void { this.callbacks.onState(state, message); }
  private clear(): void {
    for (const frame of this.pending) frame.close();
    this.pending = [];
    this.current?.close();
    this.current = null;
  }
  private draw(image: ClipImage | null): void {
    if (!image) { this.compositor.render([]); return; }
    const size = imageSize(image);
    this.compositor.render([{ image, width: size.width, height: size.height, transform: IDENTITY_TRANSFORM, opacity: 1, effects: [] }]);
  }
  private show(frame: VideoFrame | null): void {
    if (frame === this.current) return;
    this.current?.close();
    this.current = frame;
    this.draw(frame);
  }
  private sizeCanvas(): void {
    const size = sourceSize(this.source);
    const width = size?.width ?? 640;
    const height = size?.height ?? 360;
    const scale = Math.min(1, MAX_CANVAS_WIDTH / width);
    this.canvas.width = Math.max(2, Math.round(width * scale));
    this.canvas.height = Math.max(2, Math.round(height * scale));
  }

  async load(source: MediaSource): Promise<void> {
    const generation = ++this.loadGeneration;
    this.stopPlayback();
    this.video?.dispose(); this.audio?.dispose();
    this.video = null; this.audio = null; this.source = null; this.still = null; this.failure = null;
    this.clear();
    this.state("loading");
    const problems: string[] = [];
    if (source.kind === "iso") {
      if (source.iso.video) {
        const problem = await VideoReader.supported(source.iso.video);
        if (problem) problems.push(problem); else this.video = new VideoReader(source.iso, source.iso.video);
      }
      if (source.iso.audio) {
        const problem = await AudioReader.supported(source.iso.audio);
        if (problem) problems.push(problem); else this.audio = new AudioReader(source.iso, source.iso.audio);
      }
    }
    if (generation !== this.loadGeneration) return;
    this.source = source;
    this.time_us = 0;
    this.sizeCanvas();
    if (source.kind === "image") {
      this.still = source.bitmap;
      this.draw(this.still);
      this.callbacks.onTime(0);
      this.state("ready", null);
      return;
    }
    if (source.kind === "iso" && !this.video && !this.audio) { this.state("error", problems.join(" ") || "Nothing in this file can be played."); return; }
    this.failure = problems.length ? problems.join(" ") : null;
    const shown = await this.showFrameAt(0, ++this.seekGeneration);
    if (generation !== this.loadGeneration) return;
    this.callbacks.onTime(0);
    if (shown) this.state("ready", this.failure);
  }
  private async showFrameAt(time_us: number, generation = this.seekGeneration): Promise<boolean> {
    if (!this.video) { this.draw(this.still); return true; }
    this.state("paused", "Seeking…");
    try {
      const frame = await this.video.frameAt(time_us);
      if (generation !== this.seekGeneration) { frame?.close(); return false; }
      this.show(frame); return true;
    } catch (error) { this.state("error", error instanceof Error ? error.message : "The frame could not be decoded."); return false; }
  }

  private clockNow(): number {
    if ((this.audio || this.bufferNode) && this.context) return this.clockMedia_us + Math.max(0, (this.context.currentTime - this.clockStart)) * 1_000_000;
    return this.clockMedia_us + (performance.now() - this.clockStart) * 1000;
  }
  play(): void {
    const source = this.source;
    if (!source || this.playing) return;
    // A still has no length of its own: it is shown, never played.
    if (this.duration_us === 0) { this.state("ready", this.failure); return; }
    if (this.time_us >= this.duration_us) this.time_us = 0;
    this.playing = true;
    this.clear();
    if (this.audio || source.kind === "audio") {
      this.context ??= new AudioContext();
      if (!this.gain) { this.gain = this.context.createGain(); this.gain.connect(this.context.destination); }
      this.gain.gain.value = this.mutedValue ? 0 : 1;
      void this.context.resume();
      if (this.audio) {
        this.audio.start(this.context, this.gain, this.time_us, (message) => this.fail(message));
        this.clockStart = this.audio.startContextTime;
      } else if (source.kind === "audio") {
        this.clockStart = this.context.currentTime + 0.08;
        this.bufferNode = startBuffer(this.context, this.gain, source.buffer, this.clockStart, this.time_us, this.duration_us);
      }
    } else this.clockStart = performance.now();
    this.clockMedia_us = this.time_us;
    this.video?.start(this.time_us, (frame) => { if (this.playing) this.pending.push(frame); else frame.close(); }, (message) => this.fail(message));
    this.state("playing", this.failure);
    // Decoders are fed on a timer so throttled animation frames cannot starve them.
    this.pumpTimer = window.setInterval(() => this.pumpStreams(), PUMP_INTERVAL_MS);
    this.frame = requestAnimationFrame(() => this.tick());
  }
  /** Advances the clock, drops frames the clock has passed and keeps the readers fed; runs on a timer so throttled animation frames only delay drawing. */
  private pumpStreams(): void {
    if (!this.playing) return;
    const now = this.clockNow();
    this.time_us = Math.min(Math.round(now), this.duration_us);
    let chosen: VideoFrame | null = null;
    while (this.pending.length && this.pending[0]!.timestamp <= now) { chosen?.close(); chosen = this.pending.shift()!; }
    if (chosen) { this.current?.close(); this.current = chosen; this.dirty = true; }
    this.audio?.pump();
    if (this.video && this.pending.length < MAX_PENDING) this.video.pump(MAX_PENDING - this.pending.length);
  }
  private fail(message: string): void { this.stopPlayback(); this.state("error", message); }
  private tick(): void {
    if (!this.playing) return;
    this.pumpStreams();
    if (this.dirty) { this.dirty = false; this.draw(this.current); }
    this.callbacks.onTime(this.time_us);
    const videoDone = !this.video || (this.video.exhausted && this.pending.length === 0 && this.video.pendingDecodes === 0);
    if (this.time_us >= this.duration_us && videoDone) { this.stopPlayback(); this.time_us = this.duration_us; this.callbacks.onTime(this.time_us); this.state("ended", this.failure); return; }
    this.frame = requestAnimationFrame(() => this.tick());
  }
  private stopPlayback(): void {
    this.playing = false;
    cancelAnimationFrame(this.frame);
    window.clearInterval(this.pumpTimer);
    this.video?.stop();
    this.audio?.stop();
    if (this.bufferNode) { try { this.bufferNode.stop(); } catch { /* not started */ } this.bufferNode.disconnect(); this.bufferNode = null; }
    for (const frame of this.pending) frame.close();
    this.pending = [];
  }
  pause(): void {
    if (!this.playing) return;
    this.stopPlayback();
    this.state("paused", this.failure);
  }
  /** Pauses and discards any frame still on its way to the canvas, so the other monitor mode can take it over. */
  suspend(): void {
    this.loadGeneration++;
    this.seekGeneration++;
    this.pause();
  }
  async seek(time_us: number): Promise<void> {
    if (!this.source) return;
    const target = Math.max(0, Math.min(this.duration_us, Math.round(time_us)));
    const wasPlaying = this.playing;
    this.stopPlayback();
    this.time_us = target;
    this.callbacks.onTime(target);
    if (wasPlaying) { this.play(); return; }
    const generation = ++this.seekGeneration;
    const shown = await this.showFrameAt(target, generation);
    if (shown && this.source && generation === this.seekGeneration) this.state(target >= this.duration_us && this.duration_us > 0 ? "ended" : "paused", this.failure);
  }
  dispose(): void {
    this.loadGeneration++;
    this.stopPlayback();
    this.video?.dispose(); this.audio?.dispose();
    this.video = null; this.audio = null; this.source = null; this.still = null;
    this.clear();
    void this.context?.close();
    this.context = null; this.gain = null;
  }
}
