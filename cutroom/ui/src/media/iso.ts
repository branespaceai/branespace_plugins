import { createFile, DataStream, Endianness, MP4BoxBuffer, type ISOFile, type Movie, type Sample, type Track } from "mp4box";

/** One encoded sample: where its bytes live and when it plays. Times are integer microseconds. */
export interface SampleRef { offset: number; size: number; cts_us: number; dts_us: number; duration_us: number; sync: boolean }
export interface VideoTrackInfo {
  id: number; codec: string; width: number; height: number; description: Uint8Array | null;
  duration_us: number; frameRateMilli: number | null; samples: SampleRef[];
}
export interface AudioTrackInfo {
  id: number; codec: string; sampleRate: number; channels: number; description: Uint8Array | null;
  duration_us: number; samples: SampleRef[];
}
/** A parsed ISO base media file (MP4, MOV, M4A). Sample bytes stay in the file until a reader asks for them; plain data plus the File, so it can cross into a worker. */
export interface IsoMedia { file: File; container: string; duration_us: number; fragmented: boolean; video: VideoTrackInfo | null; audio: AudioTrackInfo | null }

const CHUNK_BYTES = 4 * 1_048_576;
type BoxLike = { write(stream: DataStream): void };
type EntryLike = Record<string, unknown> & { avcC?: BoxLike; hvcC?: BoxLike; esds?: { esd?: { descs?: Array<{ descs?: Array<{ data?: Uint8Array }> }> } } };

function microseconds(value: number, timescale: number): number { return Math.round((value * 1_000_000) / timescale); }
/** Serialises a configuration box and returns its payload without the 8-byte box header. */
function boxPayload(box: BoxLike | undefined): Uint8Array | null {
  if (!box) return null;
  const stream = new DataStream(undefined, 0, Endianness.BIG_ENDIAN);
  box.write(stream);
  const bytes = new Uint8Array(stream.buffer, 0, stream.byteLength);
  return bytes.length > 8 ? bytes.slice(8) : null;
}
function sampleEntry(parser: ISOFile, trackId: number): EntryLike | undefined {
  const trak = parser.getTrackById(trackId) as unknown as { mdia?: { minf?: { stbl?: { stsd?: { entries?: EntryLike[] } } } } };
  return trak.mdia?.minf?.stbl?.stsd?.entries?.[0];
}
export function webCodecsName(codec: string): string {
  const lower = codec.toLowerCase();
  if (lower.startsWith("opus")) return "opus";
  if (lower.startsWith("mp3") || lower === ".mp3") return "mp3";
  if (lower.startsWith("flac")) return "flac";
  if (lower.startsWith("alac")) return "alac";
  return codec;
}
function sampleRefs(samples: Sample[]): SampleRef[] {
  return samples.map((sample) => ({
    offset: sample.offset, size: sample.size, cts_us: microseconds(sample.cts, sample.timescale),
    dts_us: microseconds(sample.dts, sample.timescale), duration_us: microseconds(sample.duration, sample.timescale), sync: sample.is_sync,
  }));
}
function frameRateMilli(track: Track): number | null {
  if (!track.nb_samples || !track.samples_duration || !track.timescale) return null;
  return Math.round((track.nb_samples * track.timescale * 1000) / track.samples_duration);
}
function videoInfo(parser: ISOFile, track: Track): VideoTrackInfo {
  const entry = sampleEntry(parser, track.id);
  const description = boxPayload(entry?.avcC) ?? boxPayload(entry?.hvcC);
  const samples = sampleRefs(parser.getTrackSamplesInfo(track.id));
  return { id: track.id, codec: webCodecsName(track.codec), width: track.video?.width ?? track.track_width, height: track.video?.height ?? track.track_height,
    description, duration_us: microseconds(track.duration, track.timescale), frameRateMilli: frameRateMilli(track), samples };
}
function audioInfo(parser: ISOFile, track: Track): AudioTrackInfo {
  const entry = sampleEntry(parser, track.id);
  const specific = entry?.esds?.esd?.descs?.[0]?.descs?.[0]?.data;
  const description = specific instanceof Uint8Array && specific.length ? specific.slice() : null;
  const samples = sampleRefs(parser.getTrackSamplesInfo(track.id));
  return { id: track.id, codec: webCodecsName(track.codec), sampleRate: track.audio?.sample_rate ?? 48000, channels: track.audio?.channel_count ?? 2,
    description, duration_us: microseconds(track.duration, track.timescale), samples };
}

/** Parses the movie header and, for fragmented files, every fragment. Follows mp4box's next-position hints so a trailing moov is reached without reading the mdat. */
export function openIsoMedia(file: File, onProgress?: (fraction: number) => void): Promise<IsoMedia> {
  return new Promise((resolve, reject) => {
    const parser = createFile(false);
    let movie: Movie | null = null;
    let settled = false;
    const fail = (error: unknown) => { if (!settled) { settled = true; reject(error instanceof Error ? error : new Error(String(error))); } };
    const finish = () => {
      if (settled || !movie) return;
      settled = true;
      try {
        const video = movie.videoTracks[0] ? videoInfo(parser, movie.videoTracks[0]) : null;
        const audio = movie.audioTracks[0] ? audioInfo(parser, movie.audioTracks[0]) : null;
        const duration = movie.timescale ? microseconds(movie.duration, movie.timescale) : Math.max(video?.duration_us ?? 0, audio?.duration_us ?? 0);
        resolve({ file, container: movie.brands.includes("qt  ") ? "mov" : "mp4", duration_us: duration, fragmented: movie.isFragmented, video, audio });
      } catch (error) { reject(error instanceof Error ? error : new Error(String(error))); }
    };
    parser.onError = (module, message) => fail(new Error(`${module}: ${message}`));
    parser.onReady = (info) => { movie = info; if (!info.isFragmented) finish(); };
    const pump = async () => {
      let offset = 0;
      try {
        while (!settled && offset < file.size) {
          const end = Math.min(file.size, offset + CHUNK_BYTES);
          const chunk = await file.slice(offset, end).arrayBuffer();
          const next = parser.appendBuffer(MP4BoxBuffer.fromArrayBuffer(chunk, offset), end >= file.size);
          onProgress?.(end / file.size);
          offset = typeof next === "number" && next > end ? next : end;
          if (movie && !movie.isFragmented) break;
        }
        if (!settled) {
          if (movie) { parser.flush(); finish(); }
          else fail(new Error("No movie header was found in this file."));
        }
      } catch (error) { fail(error); }
    };
    void pump();
  });
}

/** Index of the sample displayed at the given time, searching presentation order. */
export function sampleIndexAt(samples: readonly SampleRef[], time_us: number): number {
  let best = -1; let bestCts = -1;
  for (let index = 0; index < samples.length; index++) {
    const cts = samples[index]!.cts_us;
    if (cts <= time_us && cts >= bestCts) { best = index; bestCts = cts; }
  }
  return best === -1 ? 0 : best;
}
/** Index of the sync sample at or before the given decode index. */
export function syncIndexBefore(samples: readonly SampleRef[], index: number): number {
  for (let cursor = Math.min(index, samples.length - 1); cursor >= 0; cursor--) if (samples[cursor]!.sync) return cursor;
  return 0;
}
