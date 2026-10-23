import { AudioReader } from "./audioReader";
import type { IsoMedia } from "./iso";
import { VideoReader } from "./videoReader";
import type { Compositor } from "../render/compositor";
import { IDENTITY_TRANSFORM } from "../timeline/model";

export type PlayerState = "idle" | "loading" | "ready" | "playing" | "paused" | "ended" | "error";
export interface PlayerCallbacks { onTime(time_us: number): void; onState(state: PlayerState, message: string | null): void }
const MAX_PENDING = 12;
const MAX_CANVAS_WIDTH = 1280;
const PUMP_INTERVAL_MS = 40;

/** Plays one parsed file on a canvas: video frames from the VideoReader, audio through Web Audio, one shared clock. */
export class Player {
  private media: IsoMedia | null = null;
  private video: VideoReader | null = null;
  private audio: AudioReader | null = null;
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
  private get canvas(): HTMLCanvasElement { return this.compositor.canvas; }

  get duration_us(): number { return this.media?.duration_us ?? 0; }
  get time(): number { return this.time_us; }
  get muted(): boolean { return this.mutedValue; }
  set muted(value: boolean) { this.mutedValue = value; if (this.gain) this.gain.gain.value = value ? 0 : 1; }
  get hasVideo(): boolean { return this.video !== null; }

  private state(state: PlayerState, message: string | null = null): void { this.callbacks.onState(state, message); }
  private clear(): void {
    for (const frame of this.pending) frame.close();
    this.pending = [];
    this.current?.close();
    this.current = null;
  }
  private draw(frame: VideoFrame | null): void {
    if (!frame) { this.compositor.render([]); return; }
    this.compositor.render([{ image: frame, width: frame.displayWidth, height: frame.displayHeight, transform: IDENTITY_TRANSFORM, opacity: 1, effects: [] }]);
  }
  private show(frame: VideoFrame | null): void {
    if (frame === this.current) return;
    this.current?.close();
    this.current = frame;
    this.draw(frame);
  }
  private sizeCanvas(): void {
    const video = this.video?.track;
    const width = video?.width ?? 640;
    const height = video?.height ?? 360;
    const scale = Math.min(1, MAX_CANVAS_WIDTH / width);
    this.canvas.width = Math.max(2, Math.round(width * scale));
    this.canvas.height = Math.max(2, Math.round(height * scale));
  }

  async load(media: IsoMedia): Promise<void> {
    const generation = ++this.loadGeneration;
    this.stopPlayback();
    this.video?.dispose(); this.audio?.dispose();
    this.video = null; this.audio = null; this.media = null; this.failure = null;
    this.clear();
    this.state("loading");
    const problems: string[] = [];
    if (media.video) {
      const problem = await VideoReader.supported(media.video);
      if (problem) problems.push(problem); else this.video = new VideoReader(media, media.video);
    }
    if (media.audio) {
      const problem = await AudioReader.supported(media.audio);
      if (problem) problems.push(problem); else this.audio = new AudioReader(media, media.audio);
    }
    if (generation !== this.loadGeneration) return;
    this.media = media;
    this.time_us = 0;
    this.sizeCanvas();
    if (!this.video && !this.audio) { this.state("error", problems.join(" ") || "Nothing in this file can be played."); return; }
    this.failure = problems.length ? problems.join(" ") : null;
    const shown = await this.showFrameAt(0, ++this.seekGeneration);
    if (generation !== this.loadGeneration) return;
    this.callbacks.onTime(0);
    if (shown) this.state("ready", this.failure);
  }
  private async showFrameAt(time_us: number, generation = this.seekGeneration): Promise<boolean> {
    if (!this.video) { this.draw(null); return true; }
    this.state("paused", "Seeking…");
    try {
      const frame = await this.video.frameAt(time_us);
      if (generation !== this.seekGeneration) { frame?.close(); return false; }
      this.show(frame); return true;
    } catch (error) { this.state("error", error instanceof Error ? error.message : "The frame could not be decoded."); return false; }
  }

  private clockNow(): number {
    if (this.audio && this.context) return this.clockMedia_us + Math.max(0, (this.context.currentTime - this.clockStart)) * 1_000_000;
    return this.clockMedia_us + (performance.now() - this.clockStart) * 1000;
  }
  play(): void {
    if (!this.media || this.playing) return;
    if (this.time_us >= this.duration_us) this.time_us = 0;
    this.playing = true;
    this.clear();
    if (this.audio) {
      this.context ??= new AudioContext();
      if (!this.gain) { this.gain = this.context.createGain(); this.gain.connect(this.context.destination); }
      this.gain.gain.value = this.mutedValue ? 0 : 1;
      void this.context.resume();
      this.audio.start(this.context, this.gain, this.time_us, (message) => this.fail(message));
      this.clockStart = this.audio.startContextTime;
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
    if (!this.media) return;
    const target = Math.max(0, Math.min(this.duration_us, Math.round(time_us)));
    const wasPlaying = this.playing;
    this.stopPlayback();
    this.time_us = target;
    this.callbacks.onTime(target);
    if (wasPlaying) { this.play(); return; }
    const generation = ++this.seekGeneration;
    const shown = await this.showFrameAt(target, generation);
    if (shown && this.media && generation === this.seekGeneration) this.state(target >= this.duration_us ? "ended" : "paused", this.failure);
  }
  dispose(): void {
    this.loadGeneration++;
    this.stopPlayback();
    this.video?.dispose(); this.audio?.dispose();
    this.video = null; this.audio = null; this.media = null;
    this.clear();
    void this.context?.close();
    this.context = null; this.gain = null;
  }
}
