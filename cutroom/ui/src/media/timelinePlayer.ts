import { AudioReader } from "./audioReader";
import type { IsoMedia } from "./iso";
import type { PlayerCallbacks, PlayerState } from "./player";
import { VideoReader } from "./videoReader";
import type { Compositor, Layer } from "../render/compositor";
import { buildLayers, clipsNeededAt, mediaTimeFor } from "../render/layers";
import { clipEnd, clipsOnTrack, timelineDuration, type TimelineClip, type TimelineDocument, type TimelineMedia } from "../timeline/model";

export interface ProgramSources { media(id: string): IsoMedia | null }
const MAX_PENDING = 12;
const LOOKAHEAD_US = 500_000;
const PUMP_INTERVAL_MS = 40;
const MAX_CANVAS_WIDTH = 1280;
interface VideoLane { clip: TimelineClip; reader: VideoReader; pending: VideoFrame[]; current: VideoFrame | null; holdUntil_us: number }
interface AudioLane { clip: TimelineClip; reader: AudioReader; gain: GainNode }

/** Plays a timeline: every visible video clip composited bottom to top, every audible clip mixed through Web Audio. */
export class ProgramPlayer {
  private document: TimelineDocument | null = null;
  private sources: ProgramSources | null = null;
  private video = new Map<string, VideoLane>();
  private audio = new Map<string, AudioLane>();
  private scrubReaders = new Map<string, VideoReader>();
  private scrubFrames = new Map<string, VideoFrame>();
  private time_us = 0;
  private playing = false;
  private frame = 0;
  private pumpTimer = 0;
  private dirty = false;
  private context: AudioContext | null = null;
  private master: GainNode | null = null;
  private clockStart = 0;
  private clockMedia_us = 0;
  private mutedValue = false;
  private failure: string | null = null;
  private seekGeneration = 0;

  constructor(private readonly compositor: Compositor, private readonly callbacks: PlayerCallbacks) {}

  get duration_us(): number { return this.document ? timelineDuration(this.document) : 0; }
  get time(): number { return this.time_us; }
  get isPlaying(): boolean { return this.playing; }
  get muted(): boolean { return this.mutedValue; }
  set muted(value: boolean) { this.mutedValue = value; if (this.master) this.master.gain.value = value ? 0 : 1; }

  private state(state: PlayerState, message: string | null = null): void { this.callbacks.onState(state, message); }
  private sizeCanvas(): void {
    const settings = this.document?.settings;
    const width = settings?.width ?? 1920; const height = settings?.height ?? 1080;
    const scale = Math.min(1, MAX_CANVAS_WIDTH / width);
    const targetWidth = Math.max(2, Math.round(width * scale)); const targetHeight = Math.max(2, Math.round(height * scale));
    const canvas = this.compositor.canvas;
    if (canvas.width !== targetWidth || canvas.height !== targetHeight) { canvas.width = targetWidth; canvas.height = targetHeight; }
  }
  private media(clip: TimelineClip): TimelineMedia | undefined { return this.document?.media.find((item) => item.id === clip.media_id); }
  private clipMediaTime(clip: TimelineClip, timeline_us: number): number { return mediaTimeFor(clip, timeline_us); }
  private clipTimelineTime(clip: TimelineClip, media_us: number): number { return media_us - clip.in_us + clip.start_us; }

  private layersAt(time_us: number, frameFor: (clip: TimelineClip) => VideoFrame | null): Layer[] {
    if (!this.document) return [];
    return buildLayers(this.document, time_us, frameFor, this.compositor.canvas.width, this.compositor.canvas.height);
  }
  private draw(layers: Layer[]): void { this.compositor.render(layers); }

  /** Installs a new document; while playing, streams restart from the current time. */
  setDocument(document: TimelineDocument, sources: ProgramSources): void {
    const wasPlaying = this.playing;
    this.document = document; this.sources = sources;
    this.sizeCanvas();
    if (wasPlaying) { this.stopStreams(); this.startStreams(); return; }
    const clamped = Math.min(this.time_us, this.duration_us);
    if (clamped !== this.time_us) { this.time_us = clamped; this.callbacks.onTime(clamped); }
    void this.showAt(this.time_us);
  }
  private clockNow(): number {
    if (this.context) return this.clockMedia_us + Math.max(0, this.context.currentTime - this.clockStart) * 1_000_000;
    return this.clockMedia_us + (performance.now() - this.clockStart) * 1000;
  }
  private contextTimeFor(timeline_us: number): number { return this.clockStart + (timeline_us - this.clockMedia_us) / 1_000_000; }
  /** A clip keeps streaming while visible, including while it is the outgoing side of a transition. */
  private activeWindow(clip: TimelineClip): [number, number] {
    const document = this.document!;
    let end = clipEnd(clip);
    const next = clipsOnTrack(document, clip.track).find((item) => item.start_us >= end && item.transition_in);
    if (next && next.start_us === end && next.transition_in) end += next.transition_in.duration_us;
    return [clip.start_us - LOOKAHEAD_US, end];
  }
  private ensureLanes(now: number): void {
    const document = this.document; const sources = this.sources;
    if (!document || !sources) return;
    for (const clip of document.clips) {
      const [from, until] = this.activeWindow(clip);
      const active = from <= now && now < until;
      const track = document.tracks[clip.track]!;
      const media = sources.media(clip.media_id);
      const info = this.media(clip);
      if (track.kind === "video" && !track.hidden && media?.video && info?.kind !== "title") {
        const lane = this.video.get(clip.id);
        if (active && !lane) {
          const reader = new VideoReader(media, media.video);
          const entry: VideoLane = { clip, reader, pending: [], current: null, holdUntil_us: until };
          this.video.set(clip.id, entry);
          const mediaStart = this.clipMediaTime(clip, Math.max(now, clip.start_us));
          const mediaEnd = Math.min(media.duration_us || Number.MAX_SAFE_INTEGER, this.clipMediaTime(clip, until));
          reader.start(mediaStart, (frame) => { if (this.playing && this.video.get(clip.id) === entry) entry.pending.push(frame); else frame.close(); },
            (message) => this.fail(message), mediaEnd);
        } else if (!active && lane) this.dropVideoLane(clip.id);
      }
      if (media?.audio && clip.gain_milli > 0 && !track.muted && this.context && this.master && info?.kind !== "title") {
        const lane = this.audio.get(clip.id);
        const audible = clip.start_us - LOOKAHEAD_US <= now && now < clipEnd(clip);
        if (audible && !lane) {
          const gain = this.context.createGain();
          this.scheduleGain(gain, clip);
          gain.connect(this.master);
          const reader = new AudioReader(media, media.audio);
          this.audio.set(clip.id, { clip, reader, gain });
          const mediaStart = this.clipMediaTime(clip, Math.max(now, clip.start_us));
          reader.start(this.context, gain, mediaStart, (message) => this.fail(message),
            { originContextTime: this.contextTimeFor(this.clipTimelineTime(clip, mediaStart)), end_us: clip.out_us });
        } else if (!audible && lane) this.dropAudioLane(clip.id);
      }
    }
    for (const id of [...this.video.keys()]) if (!document.clips.some((clip) => clip.id === id)) this.dropVideoLane(id);
    for (const id of [...this.audio.keys()]) if (!document.clips.some((clip) => clip.id === id)) this.dropAudioLane(id);
  }
  /** Gain automation for fades, computed in context time from the clip's timeline position. */
  private scheduleGain(gain: GainNode, clip: TimelineClip): void {
    const level = clip.gain_milli / 1000;
    const start = this.contextTimeFor(clip.start_us); const end = this.contextTimeFor(clipEnd(clip));
    const now = this.context!.currentTime;
    gain.gain.cancelScheduledValues(0);
    if (clip.fade_in_us > 0) {
      const fadeEnd = this.contextTimeFor(clip.start_us + clip.fade_in_us);
      if (fadeEnd > now) { gain.gain.setValueAtTime(start >= now ? 0 : level * ((now - start) / (fadeEnd - start)), Math.max(now, start)); gain.gain.linearRampToValueAtTime(level, fadeEnd); }
      else gain.gain.setValueAtTime(level, now);
    } else gain.gain.setValueAtTime(level, now);
    if (clip.fade_out_us > 0) {
      const fadeStart = this.contextTimeFor(clipEnd(clip) - clip.fade_out_us);
      if (fadeStart > now) { gain.gain.setValueAtTime(level, fadeStart); gain.gain.linearRampToValueAtTime(0, end); }
      else if (end > now) { gain.gain.setValueAtTime(level * ((end - now) / (end - fadeStart)), now); gain.gain.linearRampToValueAtTime(0, end); }
    }
  }
  private dropVideoLane(id: string): void {
    const lane = this.video.get(id);
    if (!lane) return;
    lane.reader.dispose();
    for (const frame of lane.pending) frame.close();
    lane.current?.close();
    this.video.delete(id);
  }
  private dropAudioLane(id: string): void {
    const lane = this.audio.get(id);
    if (!lane) return;
    lane.reader.dispose(); lane.gain.disconnect();
    this.audio.delete(id);
  }
  private pumpStreams(): void {
    if (!this.playing || !this.document) return;
    const now = this.clockNow();
    // Integer microseconds: the timeline state stores the reported time rounded, and a fractional report would read back as an external seek and restart the streams on every tick.
    this.time_us = Math.min(Math.round(now), this.duration_us);
    this.ensureLanes(now);
    for (const lane of this.video.values()) {
      let chosen: VideoFrame | null = null;
      while (lane.pending.length && this.clipTimelineTime(lane.clip, lane.pending[0]!.timestamp) <= now) { chosen?.close(); chosen = lane.pending.shift()!; }
      if (chosen) { lane.current?.close(); lane.current = chosen; this.dirty = true; }
      if (lane.pending.length < MAX_PENDING) lane.reader.pump(MAX_PENDING - lane.pending.length);
    }
    for (const lane of this.audio.values()) lane.reader.pump();
  }
  private tick(): void {
    if (!this.playing) return;
    this.pumpStreams();
    const now = this.time_us;
    const layers = this.layersAt(now, (clip) => this.video.get(clip.id)?.current ?? null);
    if (this.dirty || layers.some((layer) => !(layer.image instanceof VideoFrame))) { this.dirty = false; this.draw(layers); }
    this.callbacks.onTime(this.time_us);
    if (this.time_us >= this.duration_us) { this.stopStreams(); this.time_us = this.duration_us; this.callbacks.onTime(this.time_us); this.state("ended", this.failure); return; }
    this.frame = requestAnimationFrame(() => this.tick());
  }
  private startStreams(): void {
    this.playing = true;
    this.context ??= typeof AudioContext === "undefined" ? null : new AudioContext();
    if (this.context && !this.master) { this.master = this.context.createGain(); this.master.connect(this.context.destination); }
    if (this.master) this.master.gain.value = this.mutedValue ? 0 : 1;
    void this.context?.resume();
    this.clockStart = this.context ? this.context.currentTime + 0.08 : performance.now();
    this.clockMedia_us = this.time_us;
    this.dirty = true;
    this.ensureLanes(this.time_us);
    this.pumpTimer = window.setInterval(() => this.pumpStreams(), PUMP_INTERVAL_MS);
    this.frame = requestAnimationFrame(() => this.tick());
  }
  private stopStreams(): void {
    this.playing = false;
    cancelAnimationFrame(this.frame);
    window.clearInterval(this.pumpTimer);
    for (const id of [...this.video.keys()]) this.dropVideoLane(id);
    for (const id of [...this.audio.keys()]) this.dropAudioLane(id);
  }
  private fail(message: string): void { this.stopStreams(); this.failure = message; this.state("error", message); }

  play(): void {
    if (!this.document || this.playing) return;
    if (this.duration_us === 0) { this.state("ready", "Add a clip to the timeline to play it."); return; }
    if (this.time_us >= this.duration_us) this.time_us = 0;
    this.failure = null;
    this.startStreams();
    this.state("playing", null);
  }
  pause(): void {
    if (!this.playing) return;
    this.stopStreams();
    this.state("paused", this.failure);
    void this.showAt(this.time_us);
  }
  /** Pauses and discards any composite still on its way to the canvas, so the Source monitor can take it over. */
  suspend(): void {
    this.pause();
    this.seekGeneration++;
  }
  /** Draws the composite at a timeline time while paused, decoding each visible clip through a cached scrub reader. */
  async showAt(time_us: number): Promise<void> {
    const document = this.document; const sources = this.sources;
    if (!document || !sources) return;
    const generation = ++this.seekGeneration;
    const needed = clipsNeededAt(document, time_us).filter((clip) => this.media(clip)?.kind !== "title");
    const frames = new Map<string, VideoFrame | null>();
    await Promise.all(needed.map(async (clip) => {
      const media = sources.media(clip.media_id);
      if (!media?.video) { frames.set(clip.id, null); return; }
      let reader = this.scrubReaders.get(clip.media_id);
      if (!reader) { reader = new VideoReader(media, media.video); this.scrubReaders.set(clip.media_id, reader); }
      try { frames.set(clip.id, await reader.frameAt(this.clipMediaTime(clip, time_us))); }
      catch (error) { frames.set(clip.id, null); if (generation === this.seekGeneration) this.state("error", error instanceof Error ? error.message : "The frame could not be decoded."); }
    }));
    if (generation !== this.seekGeneration) { for (const frame of frames.values()) frame?.close(); return; }
    for (const frame of this.scrubFrames.values()) frame.close();
    this.scrubFrames.clear();
    for (const [id, frame] of frames) if (frame) this.scrubFrames.set(id, frame);
    this.draw(this.layersAt(time_us, (clip) => this.scrubFrames.get(clip.id) ?? null));
  }
  async seek(time_us: number): Promise<void> {
    if (!this.document) return;
    const target = Math.max(0, Math.min(this.duration_us, Math.round(time_us)));
    const wasPlaying = this.playing;
    this.stopStreams();
    this.time_us = target;
    this.callbacks.onTime(target);
    if (wasPlaying) { this.startStreams(); this.state("playing", null); return; }
    await this.showAt(target);
    this.state(target >= this.duration_us && this.duration_us > 0 ? "ended" : "paused", this.failure);
  }
  dispose(): void {
    this.seekGeneration++;
    this.stopStreams();
    for (const reader of this.scrubReaders.values()) reader.dispose();
    this.scrubReaders.clear();
    for (const frame of this.scrubFrames.values()) frame.close();
    this.scrubFrames.clear();
    void this.context?.close();
    this.context = null; this.master = null; this.document = null; this.sources = null;
  }
}
