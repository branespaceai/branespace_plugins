import { readRanges } from "./bytes";
import { sampleIndexAt, type AudioTrackInfo, type IsoMedia } from "./iso";

const PREFETCH = 32;
const AHEAD_SECONDS = 1.5;

/** Decodes one audio track with WebCodecs and schedules it into a Web Audio graph relative to a play start. */
export class AudioReader {
  readonly track: AudioTrackInfo;
  private readonly media: IsoMedia;
  private decoder: AudioDecoder | null = null;
  private generation = 0;
  private cursor = 0;
  private scheduledUntil = 0;
  private feeding = false;
  private sources: AudioBufferSourceNode[] = [];
  private context: AudioContext | null = null;
  private gain: GainNode | null = null;
  private startContextTime_ = 0;
  private startMedia_us = 0;
  private end_us = Number.MAX_SAFE_INTEGER;

  constructor(media: IsoMedia, track: AudioTrackInfo) { this.media = media; this.track = track; }

  static async supported(track: AudioTrackInfo): Promise<string | null> {
    if (typeof AudioDecoder === "undefined") return "WebCodecs audio decoding is not available in this browser.";
    try {
      const support = await AudioDecoder.isConfigSupported(AudioReader.config(track));
      return support.supported ? null : `The browser cannot decode ${track.codec} audio.`;
    } catch (error) { return error instanceof Error ? error.message : "The audio decoder configuration was rejected."; }
  }
  private static config(track: AudioTrackInfo): AudioDecoderConfig {
    const config: AudioDecoderConfig = { codec: track.codec, sampleRate: track.sampleRate, numberOfChannels: track.channels };
    if (track.description) config.description = track.description;
    return config;
  }
  private toBuffer(data: AudioData): AudioBuffer | null {
    const context = this.context;
    if (!context || !data.numberOfFrames) return null;
    const channels = data.numberOfChannels;
    const buffer = context.createBuffer(channels, data.numberOfFrames, data.sampleRate);
    const interleaved = data.format === "f32" || data.format === "s16" || data.format === "s32" || data.format === "u8";
    if (interleaved) {
      const samples = new Float32Array(data.numberOfFrames * channels);
      data.copyTo(samples, { planeIndex: 0, format: "f32" });
      for (let channel = 0; channel < channels; channel++) {
        const plane = buffer.getChannelData(channel);
        for (let frame = 0; frame < data.numberOfFrames; frame++) plane[frame] = samples[frame * channels + channel]!;
      }
    } else {
      for (let channel = 0; channel < channels; channel++) data.copyTo(buffer.getChannelData(channel), { planeIndex: channel, format: "f32-planar" });
    }
    return buffer;
  }
  private schedule(data: AudioData): void {
    const context = this.context; const gain = this.gain;
    if (!context || !gain) { data.close(); return; }
    const when = this.startContextTime_ + (data.timestamp - this.startMedia_us) / 1_000_000;
    const buffer = this.toBuffer(data);
    data.close();
    if (!buffer) return;
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(gain);
    if (when >= context.currentTime) source.start(when);
    else if (when + buffer.duration > context.currentTime) source.start(context.currentTime, context.currentTime - when);
    else return;
    source.onended = () => { this.sources = this.sources.filter((item) => item !== source); };
    this.sources.push(source);
    this.scheduledUntil = Math.max(this.scheduledUntil, when + buffer.duration);
  }

  /** Starts decoding from the media time and plays through the context; call stop() to silence. */
  start(context: AudioContext, gain: GainNode, time_us: number, onFailure: (message: string) => void, options: { originContextTime?: number; end_us?: number } = {}): void {
    this.stop();
    const generation = ++this.generation;
    this.context = context; this.gain = gain;
    this.startContextTime_ = options.originContextTime ?? context.currentTime + 0.08;
    this.end_us = options.end_us ?? Number.MAX_SAFE_INTEGER;
    this.startMedia_us = time_us;
    this.scheduledUntil = this.startContextTime_;
    const samples = this.track.samples;
    this.cursor = Math.max(0, sampleIndexAt(samples, time_us));
    while (this.cursor > 0 && !samples[this.cursor]!.sync) this.cursor--;
    this.decoder = new AudioDecoder({
      output: (data) => { if (generation === this.generation) this.schedule(data); else data.close(); },
      error: (error) => { if (generation === this.generation) onFailure(error.message); },
    });
    this.decoder.configure(AudioReader.config(this.track));
    void this.feed(generation);
  }
  /** Keeps about a second and a half of audio scheduled ahead of the clock. */
  async feed(generation: number): Promise<void> {
    if (this.feeding || generation !== this.generation || !this.context) return;
    this.feeding = true;
    try {
      const samples = this.track.samples;
      while (generation === this.generation && this.decoder && this.decoder.state === "configured" && this.cursor < samples.length
        && samples[this.cursor]!.cts_us < this.end_us && this.scheduledUntil < this.context.currentTime + AHEAD_SECONDS) {
        const batch = await readRanges(this.media.file, samples.slice(this.cursor, Math.min(samples.length, this.cursor + PREFETCH)));
        if (generation !== this.generation || !this.decoder || this.decoder.state !== "configured") return;
        for (const data of batch) {
          const sample = samples[this.cursor]!;
          this.decoder.decode(new EncodedAudioChunk({ type: "key", timestamp: sample.cts_us, duration: sample.duration_us, data }));
          this.cursor++;
        }
        await this.decoder.flush().catch(() => undefined);
      }
    } finally { this.feeding = false; }
  }
  /** Keeps the schedule topped up; the player calls this on a timer, independent of animation frames. */
  pump(): void { void this.feed(this.generation); }
  /** Context time at which the media start time plays; the player's clock origin. */
  get startContextTime(): number { return this.startContextTime_; }
  get exhausted(): boolean { return this.cursor >= this.track.samples.length; }
  stop(): void {
    this.generation++;
    for (const source of this.sources) { try { source.stop(); } catch { /* not started */ } }
    this.sources = [];
    if (this.decoder && this.decoder.state !== "closed") { try { this.decoder.close(); } catch { /* already closed */ } }
    this.decoder = null;
  }
  dispose(): void { this.stop(); this.context = null; this.gain = null; }
}

/** Plays a decoded buffer's range through Web Audio so that media time `media_us` sounds at `originContextTime`; a late start skips ahead instead of drifting. */
export function startBuffer(context: BaseAudioContext, destination: AudioNode, buffer: AudioBuffer, originContextTime: number, media_us: number, end_us: number): AudioBufferSourceNode {
  const node = context.createBufferSource();
  node.buffer = buffer;
  node.connect(destination);
  const late = Math.max(0, context.currentTime - originContextTime);
  const offset = media_us / 1_000_000 + late;
  const duration = Math.min(buffer.duration, end_us / 1_000_000) - offset;
  if (duration > 0) node.start(Math.max(context.currentTime, originContextTime), offset, duration);
  return node;
}
