/**
 * Rendered frames as a WebM video: the browser's own encoder (WebCodecs, VP9 or else VP8) compresses them and
 * a small writer here puts the result in a Matroska/WebM file: an EBML header, the segment's info and its one
 * video track, then clusters of simple blocks, a new cluster at each key frame (one every two seconds). There
 * are no cues, so players find their place by reading through, as they do for streamed WebM. Browsers without
 * WebCodecs cannot do this; the frames can still be saved as PNG images.
 */

export class VideoError extends Error {}

/** One compressed frame: its bytes, its time in milliseconds and whether it starts a group of pictures. */
export interface VideoChunk { readonly data: Uint8Array<ArrayBuffer>; readonly time: number; readonly key: boolean }
export interface VideoTrack { readonly width: number; readonly height: number; readonly fps: number; readonly codec: "V_VP9" | "V_VP8" }

/** Whether this browser can encode video. */
export const canEncodeVideo = (): boolean => typeof globalThis.VideoEncoder === "function" && typeof globalThis.VideoFrame === "function";

/** Bits per second for a frame size and rate: enough for clean renders, within what encoders accept. */
const bitrate = (width: number, height: number, fps: number) => Math.round(Math.min(40e6, Math.max(1e6, width * height * fps * 0.12)));

/** The PNG frames as a WebM video at `fps` frames a second; `progress` hears how many are encoded. */
export async function encodeWebm(frames: readonly Blob[], fps: number, progress?: (done: number) => void): Promise<Blob> {
  if (!canEncodeVideo()) throw new VideoError("This browser cannot encode video; Save Frames saves the frames as PNG images instead.");
  if (frames.length === 0) throw new VideoError("There are no frames to encode.");
  const first = await createImageBitmap(frames[0]!);
  // Encoders want even sizes; an odd last row or column is left out.
  const width = first.width & ~1, height = first.height & ~1;
  first.close();
  if (width < 2 || height < 2) throw new VideoError("The frames are too small to encode.");
  let chosen: { config: VideoEncoderConfig; codec: VideoTrack["codec"] } | undefined;
  for (const [codec, id] of [["vp09.00.10.08", "V_VP9"], ["vp8", "V_VP8"]] as const) {
    const config: VideoEncoderConfig = { codec, width, height, bitrate: bitrate(width, height, fps), framerate: fps };
    if ((await VideoEncoder.isConfigSupported(config)).supported) { chosen = { config, codec: id }; break; }
  }
  if (!chosen) throw new VideoError("This browser has no VP9 or VP8 encoder for frames of this size.");
  const chunks: VideoChunk[] = [];
  let failure: unknown;
  const encoder = new VideoEncoder({
    output: (chunk) => {
      const data = new Uint8Array(chunk.byteLength);
      chunk.copyTo(data);
      chunks.push({ data, time: Math.round(chunk.timestamp / 1000), key: chunk.type === "key" });
    },
    error: (error) => { failure = error; },
  });
  try {
    encoder.configure(chosen.config);
    const keyEvery = Math.max(1, Math.round(fps * 2));
    for (const [index, png] of frames.entries()) {
      if (failure) break;
      const bitmap = await createImageBitmap(png);
      const frame = new VideoFrame(bitmap, { timestamp: Math.round((index * 1e6) / fps), duration: Math.round(1e6 / fps), visibleRect: { x: 0, y: 0, width, height } });
      encoder.encode(frame, { keyFrame: index % keyEvery === 0 });
      frame.close();
      bitmap.close();
      // Let the encoder catch up rather than queueing every frame at once.
      while (encoder.encodeQueueSize > 4) await new Promise((resolve) => setTimeout(resolve, 1));
      progress?.(index + 1);
    }
    await encoder.flush();
  } finally {
    if (encoder.state !== "closed") encoder.close();
  }
  if (failure) throw new VideoError(`The encoder stopped: ${failure instanceof Error ? failure.message : String(failure)}`);
  return new Blob([webm({ width, height, fps, codec: chosen.codec }, chunks)], { type: "video/webm" });
}

// EBML: each element is its ID, its size as a variable-length integer (always eight bytes here) and its body.
type Part = Uint8Array<ArrayBuffer>;
const join = (parts: readonly Part[]): Part => {
  const out = new Uint8Array(parts.reduce((total, part) => total + part.length, 0));
  let at = 0;
  for (const part of parts) { out.set(part, at); at += part.length; }
  return out;
};
const idBytes = (id: number): Part => {
  const bytes: number[] = [];
  for (let value = id; value > 0; value = Math.floor(value / 256)) bytes.unshift(value & 0xff);
  return Uint8Array.from(bytes);
};
const sizeBytes = (size: number): Part => {
  const out = new Uint8Array(8);
  out[0] = 0x01;
  let value = size;
  for (let index = 7; index >= 1; index -= 1) { out[index] = value % 256; value = Math.floor(value / 256); }
  return out;
};
const element = (id: number, ...body: Part[]): Part => { const content = join(body); return join([idBytes(id), sizeBytes(content.length), content]); };
const uint = (id: number, value: number): Part => {
  const bytes: number[] = [];
  let rest = Math.max(0, Math.round(value));
  do { bytes.unshift(rest % 256); rest = Math.floor(rest / 256); } while (rest > 0);
  return element(id, Uint8Array.from(bytes));
};
const float = (id: number, value: number): Part => { const bytes = new Uint8Array(8); new DataView(bytes.buffer).setFloat64(0, value); return element(id, bytes); };
const ascii = (id: number, text: string): Part => element(id, Uint8Array.from(text, (character) => character.charCodeAt(0) & 0x7f));

/** A WebM file of one video track from its compressed frames, in order. */
export function webm(track: VideoTrack, chunks: readonly VideoChunk[]): Uint8Array<ArrayBuffer> {
  const header = element(0x1a45dfa3, uint(0x4286, 1), uint(0x42f7, 1), uint(0x42f2, 4), uint(0x42f3, 8), ascii(0x4282, "webm"), uint(0x4287, 4), uint(0x4285, 2));
  const frameMs = 1000 / track.fps;
  const info = element(0x1549a966, uint(0x2ad7b1, 1_000_000), ascii(0x4d80, "Shumbark Studio 3D"), ascii(0x5741, "Shumbark Studio 3D"),
    float(0x4489, chunks.length * frameMs));
  const tracks = element(0x1654ae6b, element(0xae, uint(0xd7, 1), uint(0x73c5, 1), uint(0x83, 1), ascii(0x86, track.codec), uint(0x9c, 0),
    uint(0x23e383, Math.round(1e9 / track.fps)), element(0xe0, uint(0xb0, track.width), uint(0xba, track.height))));
  const clusters: Part[] = [];
  let open: { time: number; blocks: Part[] } | undefined;
  const close = () => { if (open) clusters.push(element(0x1f43b675, uint(0xe7, open.time), ...open.blocks)); };
  for (const chunk of chunks) {
    // A block's time is a signed 16-bit offset from its cluster's, so clusters start at key frames and within 30 s.
    if (!open || chunk.key || chunk.time - open.time > 30_000) { close(); open = { time: chunk.time, blocks: [] }; }
    const head = new Uint8Array(4);
    head[0] = 0x81;
    new DataView(head.buffer).setInt16(1, chunk.time - open.time);
    head[3] = chunk.key ? 0x80 : 0;
    open.blocks.push(element(0xa3, head, chunk.data));
  }
  close();
  return join([header, element(0x18538067, info, tracks, ...clusters)]);
}
