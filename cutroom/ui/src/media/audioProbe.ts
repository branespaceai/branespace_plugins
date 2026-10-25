/** Cheap duration and channel probes for plain audio containers, read from the first and last bytes of a file. The probe
 *  exists so a file can be refused before decodeAudioData allocates its whole decoded length in memory. */
export interface AudioProbe {
  container: "wav" | "flac" | "mp3" | "ogg" | null;
  codec: string | null;
  duration_us: number | null;
  sampleRate: number | null;
  channels: number | null;
}
/** How much of each end of a file the probes read. */
export const PROBE_BYTES = 65_536;
const UNKNOWN: AudioProbe = { container: null, codec: null, duration_us: null, sampleRate: null, channels: null };
const MPEG1_L3_KBPS = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0];
const MPEG2_L3_KBPS = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0];
const SAMPLE_RATES: Record<number, number[]> = { 3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000] };

const ascii = (bytes: Uint8Array, offset: number, length: number): string => String.fromCharCode(...bytes.subarray(offset, offset + length));
const le32 = (bytes: Uint8Array, offset: number): number => (bytes[offset]! | (bytes[offset + 1]! << 8) | (bytes[offset + 2]! << 16)) + bytes[offset + 3]! * 16_777_216;
const le16 = (bytes: Uint8Array, offset: number): number => bytes[offset]! | (bytes[offset + 1]! << 8);
const be32 = (bytes: Uint8Array, offset: number): number => bytes[offset]! * 16_777_216 + ((bytes[offset + 1]! << 16) | (bytes[offset + 2]! << 8) | bytes[offset + 3]!);
const microseconds = (samples: number, rate: number): number | null => rate > 0 && samples > 0 ? Math.round((samples / rate) * 1_000_000) : null;

/** RIFF WAVE: the fmt chunk gives channels and byte rate, the data chunk size gives the length. */
export function probeWav(head: Uint8Array, size: number): AudioProbe | null {
  if (head.length < 12 || ascii(head, 0, 4) !== "RIFF" || ascii(head, 8, 4) !== "WAVE") return null;
  let channels: number | null = null; let sampleRate: number | null = null; let byteRate = 0; let dataBytes: number | null = null; let format = 1;
  for (let offset = 12; offset + 8 <= head.length;) {
    const id = ascii(head, offset, 4); const length = le32(head, offset + 4);
    if (id === "fmt " && offset + 24 <= head.length) { format = le16(head, offset + 8); channels = le16(head, offset + 10); sampleRate = le32(head, offset + 12); byteRate = le32(head, offset + 16); }
    if (id === "data") { dataBytes = length === 0 || length === 0xffffffff ? Math.max(0, size - offset - 8) : Math.min(length, size - offset - 8); break; }
    offset += 8 + length + (length % 2);
  }
  if (dataBytes === null && byteRate > 0) dataBytes = Math.max(0, size - 44);
  const codec = format === 3 ? "pcm_f32" : format === 1 ? "pcm" : format === 0xfffe ? "pcm" : `wave_${format}`;
  return { container: "wav", codec, duration_us: byteRate > 0 && dataBytes !== null ? Math.round((dataBytes / byteRate) * 1_000_000) : null, sampleRate, channels };
}
/** Reads the STREAMINFO block that opens every FLAC stream (bytes 10 to 17 hold rate, channels, depth and total samples). */
function streamInfo(bytes: Uint8Array, at: number): { sampleRate: number; channels: number; duration_us: number | null } | null {
  if (at + 18 > bytes.length) return null;
  const sampleRate = (bytes[at + 10]! << 12) | (bytes[at + 11]! << 4) | (bytes[at + 12]! >> 4);
  const channels = ((bytes[at + 12]! >> 1) & 7) + 1;
  const total = (bytes[at + 13]! & 0x0f) * 4_294_967_296 + bytes[at + 14]! * 16_777_216 + ((bytes[at + 15]! << 16) | (bytes[at + 16]! << 8) | bytes[at + 17]!);
  return { sampleRate, channels, duration_us: microseconds(total, sampleRate) };
}
export function probeFlac(head: Uint8Array): AudioProbe | null {
  if (head.length < 8 || ascii(head, 0, 4) !== "fLaC" || (head[4]! & 0x7f) !== 0) return null;
  const info = streamInfo(head, 8);
  return info ? { container: "flac", codec: "flac", ...info } : { ...UNKNOWN, container: "flac", codec: "flac" };
}
/** MPEG-1/2/2.5 Layer III: the first frame header, a Xing/Info or VBRI frame count when present, else a constant-bitrate estimate. */
export function probeMp3(head: Uint8Array, size: number): AudioProbe | null {
  let start = 0;
  if (head.length >= 10 && ascii(head, 0, 3) === "ID3") {
    start = 10 + ((head[6]! << 21) | (head[7]! << 14) | (head[8]! << 7) | head[9]!) + (head[5]! & 0x10 ? 10 : 0);
  }
  for (let offset = start; offset + 4 <= head.length; offset++) {
    if (head[offset] !== 0xff || (head[offset + 1]! & 0xe0) !== 0xe0) continue;
    const version = (head[offset + 1]! >> 3) & 3; const layer = (head[offset + 1]! >> 1) & 3;
    const bitrateIndex = head[offset + 2]! >> 4; const rateIndex = (head[offset + 2]! >> 2) & 3; const padding = (head[offset + 2]! >> 1) & 1;
    if (version === 1 || layer !== 1 || bitrateIndex === 0 || bitrateIndex === 15 || rateIndex === 3) continue;
    const mpeg1 = version === 3;
    const kbps = (mpeg1 ? MPEG1_L3_KBPS : MPEG2_L3_KBPS)[bitrateIndex]!;
    const sampleRate = SAMPLE_RATES[version]![rateIndex]!;
    const channels = head[offset + 3]! >> 6 === 3 ? 1 : 2;
    const frameLength = Math.floor(((mpeg1 ? 144_000 : 72_000) * kbps) / sampleRate) + padding;
    const next = offset + frameLength;
    if (next + 2 <= head.length && (head[next] !== 0xff || (head[next + 1]! & 0xe0) !== 0xe0)) continue;
    const samplesPerFrame = mpeg1 ? 1152 : 576;
    let frames: number | null = null;
    const xing = offset + 4 + (mpeg1 ? (channels === 1 ? 17 : 32) : channels === 1 ? 9 : 17);
    if (xing + 12 <= head.length && ["Xing", "Info"].includes(ascii(head, xing, 4)) && be32(head, xing + 4) & 1) frames = be32(head, xing + 8);
    const vbri = offset + 4 + 32;
    if (frames === null && vbri + 18 <= head.length && ascii(head, vbri, 4) === "VBRI") frames = be32(head, vbri + 14);
    const duration_us = frames !== null ? microseconds(frames * samplesPerFrame, sampleRate) : Math.round(((size - start) * 8_000) / kbps);
    return { container: "mp3", codec: "mp3", duration_us, sampleRate, channels };
  }
  return null;
}
/** Ogg: the identification header names the codec, channels and rate; the last page's granule position is the length. */
export function probeOgg(head: Uint8Array, tail: Uint8Array): AudioProbe | null {
  if (head.length < 28 || ascii(head, 0, 4) !== "OggS") return null;
  const payload = 27 + head[26]!;
  const has = (length: number): boolean => payload + length <= head.length;
  let codec: string | null = null; let sampleRate: number | null = null; let channels: number | null = null; let preskip = 0;
  if (has(16) && head[payload] === 1 && ascii(head, payload + 1, 6) === "vorbis") { codec = "vorbis"; channels = head[payload + 11]!; sampleRate = le32(head, payload + 12); }
  else if (has(12) && ascii(head, payload, 8) === "OpusHead") { codec = "opus"; channels = head[payload + 9]!; preskip = le16(head, payload + 10); sampleRate = 48000; }
  else if (has(5) && head[payload] === 0x7f && ascii(head, payload + 1, 4) === "FLAC") { const info = streamInfo(head, payload + 17); codec = "flac"; if (info) { sampleRate = info.sampleRate; channels = info.channels; } }
  let duration_us: number | null = null;
  for (let offset = tail.length - 27; offset >= 0 && sampleRate; offset--) {
    if (ascii(tail, offset, 4) !== "OggS" || tail[offset + 4] !== 0) continue;
    const low = le32(tail, offset + 6); const high = le32(tail, offset + 10);
    if (high === 0xffffffff && low === 0xffffffff) continue;
    duration_us = microseconds(high * 4_294_967_296 + low - preskip, sampleRate);
    break;
  }
  return { container: "ogg", codec, duration_us, sampleRate, channels };
}
/** Identifies the container from its first bytes and reports what the headers say; unknown containers report nulls. */
export function probeAudio(head: Uint8Array, tail: Uint8Array, size: number): AudioProbe {
  return probeWav(head, size) ?? probeFlac(head) ?? probeOgg(head, tail) ?? probeMp3(head, size) ?? UNKNOWN;
}
export async function probeAudioFile(file: File): Promise<AudioProbe> {
  const head = new Uint8Array(await file.slice(0, PROBE_BYTES).arrayBuffer());
  const tail = file.size > PROBE_BYTES ? new Uint8Array(await file.slice(Math.max(PROBE_BYTES, file.size - PROBE_BYTES)).arrayBuffer()) : head;
  return probeAudio(head, tail, file.size);
}
