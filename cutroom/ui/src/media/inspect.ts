import { openIsoMedia, type IsoMedia } from "./iso";

/** Facts about a file the user opened in this session. Bytes never leave the browser. */
export interface MediaFacts {
  name: string;
  kind: "video" | "audio" | "image" | "unknown";
  size_bytes: number;
  mime: string;
  container: string;
  duration_ms: number | null;
  width: number | null;
  height: number | null;
  video_codec: string | null;
  audio_codec: string | null;
  frame_rate_milli: number | null;
  fingerprint: string;
  warning: string | null;
}
export interface Inspection { facts: MediaFacts; iso: IsoMedia | null }
const HEAD_BYTES = 1_048_576;

function hex(bytes: ArrayBuffer): string {
  return Array.from(new Uint8Array(bytes), (byte) => byte.toString(16).padStart(2, "0")).join("");
}
/** SHA-256 over size, first and last mebibyte: cheap, stable, and enough to relink a file. */
export async function fingerprint(file: File): Promise<string> {
  const head = await file.slice(0, HEAD_BYTES).arrayBuffer();
  const tail = file.size > HEAD_BYTES ? await file.slice(Math.max(HEAD_BYTES, file.size - HEAD_BYTES)).arrayBuffer() : new ArrayBuffer(0);
  const sizeBytes = new TextEncoder().encode(`${file.size}:`);
  const joined = new Uint8Array(sizeBytes.length + head.byteLength + tail.byteLength);
  joined.set(sizeBytes, 0);
  joined.set(new Uint8Array(head), sizeBytes.length);
  joined.set(new Uint8Array(tail), sizeBytes.length + head.byteLength);
  return `sha256:${hex(await crypto.subtle.digest("SHA-256", joined))}`;
}
export function kindOf(file: File): MediaFacts["kind"] {
  if (file.type.startsWith("video/")) return "video";
  if (file.type.startsWith("audio/")) return "audio";
  if (file.type.startsWith("image/")) return "image";
  const name = file.name.toLowerCase();
  if (/\.(mp4|m4v|mov|webm|mkv)$/.test(name)) return "video";
  if (/\.(mp3|m4a|aac|wav|ogg|flac)$/.test(name)) return "audio";
  if (/\.(png|jpe?g|webp|gif|avif)$/.test(name)) return "image";
  return "unknown";
}
export function isIsoFile(file: File): boolean {
  return /\.(mp4|m4v|mov|m4a|3gp)$/i.test(file.name) || /^(video|audio)\/(mp4|quicktime|x-m4a|x-m4v|3gpp)$/.test(file.type);
}
function baseFacts(file: File, print: string): MediaFacts {
  return { name: file.name, kind: kindOf(file), size_bytes: file.size, mime: file.type || "(none)", container: "",
    duration_ms: null, width: null, height: null, video_codec: null, audio_codec: null, frame_rate_milli: null,
    fingerprint: print, warning: null };
}
export async function inspectFile(file: File): Promise<Inspection> {
  const facts = baseFacts(file, await fingerprint(file));
  let iso: IsoMedia | null = null;
  try {
    if (facts.kind === "image") {
      const bitmap = await createImageBitmap(file);
      facts.width = bitmap.width; facts.height = bitmap.height; facts.container = file.type.replace("image/", "") || "image";
      bitmap.close();
      return { facts, iso };
    }
    if (isIsoFile(file)) {
      iso = await openIsoMedia(file);
      facts.container = iso.container;
      facts.duration_ms = Math.round(iso.duration_us / 1000);
      if (iso.video) {
        facts.kind = "video"; facts.video_codec = iso.video.codec; facts.width = iso.video.width; facts.height = iso.video.height;
        facts.frame_rate_milli = iso.video.frameRateMilli;
      } else if (iso.audio) facts.kind = "audio";
      if (iso.audio) facts.audio_codec = iso.audio.codec;
      if (!iso.video && !iso.audio) facts.warning = "No video or audio track was found.";
      if (iso.fragmented) facts.warning = "Fragmented file: the whole file was scanned to index it.";
      return { facts, iso };
    }
    if (facts.kind === "audio") {
      const context = new OfflineAudioContext(1, 1, 48000);
      const decoded = await context.decodeAudioData(await file.arrayBuffer());
      facts.duration_ms = Math.round(decoded.duration * 1000); facts.container = file.type.replace("audio/", "") || "audio";
      facts.audio_codec = facts.container;
      facts.warning = "Playback of this format arrives with the audio timeline; MP4 and M4A play today.";
      return { facts, iso };
    }
    facts.warning = "This container is not supported yet (MP4, MOV and M4A play; WebM and MKV come later).";
  } catch (error) {
    facts.warning = error instanceof Error ? error.message : "The file could not be inspected.";
  }
  return { facts, iso };
}
