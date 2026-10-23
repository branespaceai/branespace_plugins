import { readRanges } from "../media/bytes";
import { sampleIndexAt, type IsoMedia } from "../media/iso";
import { sourceHasAudio, type SourceLookup } from "../media/source";
import { clipHasGain, gainEnvelope } from "../timeline/keyframes";
import { clipDuration, type TimelineClip, type TimelineDocument } from "../timeline/model";

export type MixSources = SourceLookup;
const CHUNK = 32;

/** Decoded audio handed to a consumer as planar f32 channels; `frame` is the first sample's index counted from `in_us`. */
export interface DecodedAudio { frame: number; count: number; planes: Float32Array[] }

/** Decodes an audio range and streams planar f32 chunks to the consumer; nothing is retained here. */
export async function decodeAudioRange(media: IsoMedia, in_us: number, out_us: number, onData: (chunk: DecodedAudio) => void, signal?: AbortSignal): Promise<boolean> {
  const track = media.audio;
  if (!track || typeof AudioDecoder === "undefined") return false;
  const channels = Math.max(1, Math.min(2, track.channels));
  let failure: string | null = null;
  const decoder = new AudioDecoder({
    output: (data) => {
      const frame = Math.round(((data.timestamp - in_us) / 1_000_000) * track.sampleRate);
      const count = data.numberOfFrames;
      const interleaved = data.format === "f32" || data.format === "s16" || data.format === "s32" || data.format === "u8";
      const planes = Array.from({ length: channels }, () => new Float32Array(count));
      if (interleaved) {
        const samples = new Float32Array(count * data.numberOfChannels);
        data.copyTo(samples, { planeIndex: 0, format: "f32" });
        for (let channel = 0; channel < channels; channel++) {
          const plane = planes[channel]!; const source = Math.min(channel, data.numberOfChannels - 1);
          for (let index = 0; index < count; index++) plane[index] = samples[index * data.numberOfChannels + source]!;
        }
      } else {
        for (let channel = 0; channel < channels; channel++) data.copyTo(planes[channel]!, { planeIndex: Math.min(channel, data.numberOfChannels - 1), format: "f32-planar" });
      }
      data.close();
      onData({ frame, count, planes });
    },
    error: (error) => { failure = error.message; },
  });
  const config: AudioDecoderConfig = { codec: track.codec, sampleRate: track.sampleRate, numberOfChannels: track.channels };
  if (track.description) config.description = track.description;
  decoder.configure(config);
  const samples = track.samples;
  let cursor = sampleIndexAt(samples, in_us);
  while (cursor > 0 && !samples[cursor]!.sync) cursor--;
  while (cursor < samples.length && samples[cursor]!.cts_us < out_us) {
    if (signal?.aborted) { decoder.close(); throw new Error("Render cancelled."); }
    const end = Math.min(samples.length, cursor + CHUNK);
    const bytes = await readRanges(media.file, samples.slice(cursor, end));
    for (let index = cursor; index < end; index++) {
      const sample = samples[index]!;
      decoder.decode(new EncodedAudioChunk({ type: "key", timestamp: sample.cts_us, duration: sample.duration_us, data: bytes[index - cursor]! }));
    }
    cursor = end;
    if (decoder.decodeQueueSize > 64) await decoder.flush().catch(() => undefined);
  }
  await decoder.flush().catch(() => undefined);
  decoder.close();
  if (failure) throw new Error(failure);
  return true;
}
/** Decodes one clip's audio range into a buffer of the target context. Everything stays in memory; lengths are bounded by the caller. */
export async function decodeClipAudio(media: IsoMedia, context: BaseAudioContext, in_us: number, out_us: number, signal?: AbortSignal): Promise<AudioBuffer | null> {
  const track = media.audio;
  if (!track) return null;
  const frames = Math.max(1, Math.ceil(((out_us - in_us) / 1_000_000) * track.sampleRate));
  const channels = Math.max(1, Math.min(2, track.channels));
  const buffer = context.createBuffer(channels, frames, track.sampleRate);
  const planes = Array.from({ length: channels }, (_, channel) => buffer.getChannelData(channel));
  const decoded = await decodeAudioRange(media, in_us, out_us, (chunk) => {
    for (let channel = 0; channel < channels; channel++) {
      const plane = planes[channel]!; const source = chunk.planes[channel]!;
      for (let index = 0; index < chunk.count; index++) { const at = chunk.frame + index; if (at >= 0 && at < frames) plane[at] = source[index]!; }
    }
  }, signal);
  return decoded ? buffer : null;
}
/** Mixes every audible clip on an unmuted track into one stereo buffer with keyframed gains and fades, through an offline context. */
export async function mixTimelineAudio(document: TimelineDocument, sources: MixSources, duration_us: number, sampleRate: number, signal?: AbortSignal, onProgress?: (fraction: number) => void): Promise<AudioBuffer | null> {
  if (typeof OfflineAudioContext === "undefined") return null;
  const length = Math.max(1, Math.ceil((duration_us / 1_000_000) * sampleRate));
  const context = new OfflineAudioContext(2, length, sampleRate);
  const audible = document.clips.filter((clip) => clipHasGain(clip) && !document.tracks[clip.track]?.muted && sourceHasAudio(sources.media(clip.media_id)));
  let done = 0;
  for (const clip of audible) {
    const media = sources.media(clip.media_id)!;
    // ISO audio is decoded for the clip's range; a decoded audio file plays its range straight from its buffer.
    const decoded = media.kind === "iso" ? await decodeClipAudio(media.iso, context, clip.in_us, clip.out_us, signal) : media.kind === "audio" ? media.buffer : null;
    done++;
    onProgress?.(done / Math.max(1, audible.length));
    if (!decoded) continue;
    const source = context.createBufferSource();
    source.buffer = decoded;
    const gain = context.createGain();
    const start = clip.start_us / 1_000_000;
    const [first, ...ramps] = gainEnvelope(clip);
    gain.gain.setValueAtTime(first!.level, start);
    for (const point of ramps) gain.gain.linearRampToValueAtTime(point.level, start + point.t_us / 1_000_000);
    source.connect(gain).connect(context.destination);
    if (media.kind === "audio") source.start(start, clip.in_us / 1_000_000, clipDuration(clip) / 1_000_000); else source.start(start);
  }
  if (!audible.length) return null;
  return context.startRendering();
}
