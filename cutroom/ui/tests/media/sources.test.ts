import { describe, expect, it } from "vitest";
import { probeAudio, probeFlac, probeMp3, probeOgg, probeWav } from "../../src/media/audioProbe";
import type { IsoMedia } from "../../src/media/iso";
import { MAX_AUDIO_DURATION_US, MAX_AUDIO_FILE_BYTES, MAX_IMAGE_SIDE, audioProblem, describeSource, fitWithin, isoSource, sourceDuration, sourceHasAudio, sourceHasVideo, sourceSize,
  type AudioSource, type ImageSource } from "../../src/media/source";
import { offlineMedia, relinkVerdict } from "../../src/app/relink";
import type { MediaFacts } from "../../src/media/inspect";
import { bufferPeaks } from "../../src/media/artwork";
import { buildLayers, imageSize } from "../../src/render/layers";
import { emptyTimeline, validateTimeline, type TimelineMedia } from "../../src/timeline/model";
import { addClip, addTitle, trimClipEnd } from "../../src/timeline/operations";
import { DEFAULT_TITLE } from "../../src/timeline/effects";

const ascii = (text: string): number[] => Array.from(text, (char) => char.charCodeAt(0));
const le32 = (value: number): number[] => [value & 255, (value >> 8) & 255, (value >> 16) & 255, (value >>> 24) & 255];
const le16 = (value: number): number[] => [value & 255, (value >> 8) & 255];
const be32 = (value: number): number[] => [(value >>> 24) & 255, (value >> 16) & 255, (value >> 8) & 255, value & 255];
const file = (name: string, type: string, size = 1000): File => new File([new Uint8Array(size)], name, { type });

function fakeIso(options: { video?: boolean; audio?: boolean; duration_us?: number } = {}): IsoMedia {
  const duration_us = options.duration_us ?? 4_000_000;
  return { file: file("take.mp4", "video/mp4"), movie: {} as IsoMedia["movie"], container: "mp4", duration_us, fragmented: false,
    video: options.video === false ? null : { id: 1, codec: "avc1.640028", width: 1280, height: 720, description: null, duration_us, frameRateMilli: 30_000, samples: [] },
    audio: options.audio === false ? null : { id: 2, codec: "mp4a.40.2", sampleRate: 48000, channels: 2, description: null, duration_us, samples: [] } };
}
function fakeImage(width = 6000, height = 4000): ImageSource {
  const fitted = fitWithin(width, height);
  return { kind: "image", file: file("still.png", "image/png", 2048), bitmap: { width: fitted.width, height: fitted.height, close() {} } as unknown as ImageBitmap, width, height };
}
/** A tiny AudioBuffer stand-in: jsdom has no Web Audio, so the planes are plain arrays. */
function fakeAudio(seconds = 2, channels = 2, sampleRate = 48000, fill: (index: number) => number = () => 0): AudioSource {
  const length = Math.round(seconds * sampleRate);
  const planes = Array.from({ length: channels }, () => Float32Array.from({ length }, (_, index) => fill(index)));
  const buffer = { length, numberOfChannels: channels, sampleRate, duration: seconds, getChannelData: (channel: number) => planes[channel]! } as unknown as AudioBuffer;
  return { kind: "audio", file: file("song.mp3", "audio/mpeg", 4096), buffer, duration_us: seconds * 1_000_000, sampleRate, channels };
}
function facts(overrides: Partial<MediaFacts> = {}): MediaFacts {
  return { name: "still.png", kind: "image", size_bytes: 2048, mime: "image/png", container: "png", duration_ms: null, width: 6000, height: 4000,
    video_codec: null, audio_codec: null, frame_rate_milli: null, fingerprint: "sha256:aa", warning: null, ...overrides };
}

describe("media sources", () => {
  it("describes the three kinds for the timeline: streaming files, stills without a length and decoded audio", () => {
    const iso = describeSource("a", isoSource(fakeIso()), "sha256:1");
    expect(iso).toMatchObject({ id: "a", kind: "file", duration_us: 4_000_000, width: 1280, height: 720, has_video: true, has_audio: true, fingerprint: "sha256:1" });
    const audioOnly = describeSource("b", isoSource(fakeIso({ video: false })), "");
    expect(audioOnly).toMatchObject({ has_video: false, has_audio: true, width: null, height: null });
    const still = describeSource("c", fakeImage(), "sha256:2");
    expect(still).toMatchObject({ kind: "image", duration_us: 0, width: 6000, height: 4000, has_video: true, has_audio: false, size_bytes: 2048, name: "still.png" });
    const song = describeSource("d", fakeAudio(3.5), "sha256:3");
    expect(song).toMatchObject({ kind: "audio", duration_us: 3_500_000, width: null, height: null, has_video: false, has_audio: true });
    expect(sourceDuration(null)).toBe(0);
    expect(sourceHasVideo(fakeAudio())).toBe(false);
    expect(sourceHasAudio(fakeImage())).toBe(false);
    expect(sourceSize(fakeAudio())).toBeNull();
  });

  it("keeps stills within the texture ceiling while the facts keep the file's own size", () => {
    expect(fitWithin(1920, 1080)).toEqual({ width: 1920, height: 1080 });
    expect(fitWithin(8192, 4096)).toEqual({ width: MAX_IMAGE_SIDE, height: 2048 });
    expect(fitWithin(3000, 9000)).toEqual({ width: 1365, height: 4096 });
    expect(fitWithin(100_000, 1)).toEqual({ width: 4096, height: 1 });
    const still = fakeImage(6000, 4000);
    expect(still.bitmap.width).toBe(4096);
    expect(imageSize(still.bitmap)).toEqual({ width: 4096, height: 2731 });
    expect(imageSize({ displayWidth: 1280, displayHeight: 720 } as unknown as VideoFrame)).toEqual({ width: 1280, height: 720 });
  });

  it("refuses plain audio beyond the documented ceilings before decoding, and passes unknown lengths to the post-decode check", () => {
    expect(audioProblem(1000, { duration_us: 60_000_000, channels: 2 })).toBeNull();
    expect(audioProblem(MAX_AUDIO_FILE_BYTES + 1, null)).toMatch(/128 MiB/);
    expect(audioProblem(1000, { duration_us: MAX_AUDIO_DURATION_US + 1, channels: 1 })).toMatch(/10 minutes/);
    expect(audioProblem(1000, { duration_us: null, channels: 6 })).toMatch(/two channels/);
    expect(audioProblem(1000, { duration_us: null, channels: null })).toBeNull();
    expect(audioProblem(1000, null)).toBeNull();
  });

  it("draws waveform peaks straight from a decoded buffer", () => {
    const song = fakeAudio(1, 1, 1000, (index) => (index < 500 ? 0.25 : 0.75));
    const peaks = bufferPeaks(song.buffer, 4)!;
    expect(Array.from(peaks)).toEqual([0.25, 0.25, 0.75, 0.75]);
    expect(bufferPeaks({ ...song.buffer, length: 0 } as AudioBuffer, 4)).toBeNull();
  });
});

describe("audio container probes", () => {
  it("reads WAV format and data chunks", () => {
    const dataBytes = 48000 * 4 * 2;
    const head = new Uint8Array([...ascii("RIFF"), ...le32(36 + dataBytes), ...ascii("WAVE"), ...ascii("fmt "), ...le32(16), ...le16(1), ...le16(2), ...le32(48000), ...le32(192_000), ...le16(4), ...le16(16),
      ...ascii("data"), ...le32(dataBytes), 0, 0, 0, 0]);
    expect(probeWav(head, 44 + dataBytes)).toEqual({ container: "wav", codec: "pcm", duration_us: 2_000_000, sampleRate: 48000, channels: 2 });
    const streamed = new Uint8Array(head); streamed.set(le32(0xffffffff), 40);
    expect(probeWav(streamed, 44 + 192_000)?.duration_us).toBe(1_000_000);
    expect(probeWav(new Uint8Array([...ascii("RIFX"), 0, 0, 0, 0]), 8)).toBeNull();
    expect(probeAudio(head, head, 44 + dataBytes).container).toBe("wav");
  });

  it("reads the FLAC stream information block", () => {
    const info = new Uint8Array(34);
    const rate = 44100; const channels = 2; const total = 44100 * 90;
    info[10] = (rate >> 12) & 255; info[11] = (rate >> 4) & 255; info[12] = ((rate & 0x0f) << 4) | ((channels - 1) << 1) | 0;
    info[13] = ((15) << 4) | (Math.floor(total / 2 ** 32) & 0x0f); info[14] = (total >>> 24) & 255; info[15] = (total >> 16) & 255; info[16] = (total >> 8) & 255; info[17] = total & 255;
    const head = new Uint8Array([...ascii("fLaC"), 0x80, 0, 0, 34, ...info, 0xff, 0xf8]);
    expect(probeFlac(head)).toEqual({ container: "flac", codec: "flac", duration_us: 90_000_000, sampleRate: 44100, channels: 2 });
    expect(probeFlac(new Uint8Array(ascii("fLaX")))).toBeNull();
  });

  it("reads MPEG Layer III headers with a Xing frame count, a constant-bitrate estimate and an ID3 tag", () => {
    // MPEG-1 Layer III, 128 kbit/s, 48 kHz, joint stereo: 384-byte frames of 1152 samples.
    const frame = new Uint8Array(384); frame.set([0xff, 0xfb, 0x94, 0x40]);
    const stream = new Uint8Array(384 * 3); for (let index = 0; index < 3; index++) stream.set(frame, index * 384);
    const plain = probeMp3(stream, 384 * 125)!;
    expect(plain).toMatchObject({ container: "mp3", codec: "mp3", sampleRate: 48000, channels: 2 });
    expect(plain.duration_us).toBe(Math.round((384 * 125 * 8_000) / 128));
    const xing = new Uint8Array(stream); xing.set([...ascii("Xing"), ...be32(1), ...be32(1000)], 4 + 32);
    expect(probeMp3(xing, 999_999)?.duration_us).toBe(24_000_000);
    const tagged = new Uint8Array(10 + stream.length); tagged.set([...ascii("ID3"), 4, 0, 0, 0, 0, 0, 0]); tagged.set(xing, 10);
    expect(probeMp3(tagged, 10 + 999_999)?.duration_us).toBe(24_000_000);
    const mono = new Uint8Array(stream); mono[3] = 0xc0;
    expect(probeMp3(mono, 1000)?.channels).toBe(1);
    expect(probeMp3(new Uint8Array([0xff, 0xfb, 0xf4, 0x40, 0, 0]), 100)).toBeNull();
    expect(probeAudio(new Uint8Array(64), new Uint8Array(64), 64)).toEqual({ container: null, codec: null, duration_us: null, sampleRate: null, channels: null });
  });

  it("reads Ogg identification headers and the last page's granule position", () => {
    const page = (payload: number[], granule: number): number[] => [...ascii("OggS"), 0, 2, ...le32(granule), ...le32(0), ...le32(7), ...le32(0), ...le32(0), 1, payload.length, ...payload];
    const vorbis = [1, ...ascii("vorbis"), ...le32(0), 2, ...le32(44100), ...new Array(12).fill(0)];
    const head = new Uint8Array([...page(vorbis, 0), ...new Array(40).fill(0)]);
    const tail = new Uint8Array([...new Array(16).fill(0), ...page([0], 44100 * 30)]);
    expect(probeOgg(head, tail)).toEqual({ container: "ogg", codec: "vorbis", duration_us: 30_000_000, sampleRate: 44100, channels: 2 });
    const opus = [...ascii("OpusHead"), 1, 1, ...le16(312), ...le32(48000), 0, 0, 0];
    expect(probeOgg(new Uint8Array(page(opus, 0)), new Uint8Array(page([0], 48000 * 5 + 312)))).toMatchObject({ codec: "opus", channels: 1, duration_us: 5_000_000, sampleRate: 48000 });
    expect(probeOgg(new Uint8Array(page([9, 9, 9], 0)), new Uint8Array(page([0], 0xffffffff)))).toMatchObject({ container: "ogg", codec: null, duration_us: null });
  });
});

describe("timeline rules for stills and audio files", () => {
  it("places a still on a video track for five seconds, extends it freely, and refuses it on an audio track", () => {
    const still = describeSource("s", fakeImage(), "sha256:s");
    let document = emptyTimeline();
    const added = addClip(document, still, 1, 0);
    expect(added.ok).toBe(true);
    if (!added.ok) return;
    document = added.document;
    expect(document.clips[0]).toMatchObject({ in_us: 0, out_us: 5_000_000 });
    expect(validateTimeline(document)).toBeNull();
    const longer = trimClipEnd(document, added.clipId!, 20_000_000);
    expect(longer.ok && longer.document.clips[0]!.out_us).toBe(19_999_800);
    expect(addClip(document, still, 2, 0)).toEqual({ ok: false, reason: "This media has no audio track." });
  });

  it("places a decoded audio file on an audio track only, bounded by its length", () => {
    const song = describeSource("m", fakeAudio(3), "sha256:m");
    let document = emptyTimeline();
    expect(addClip(document, song, 1, 0)).toEqual({ ok: false, reason: "Audio-only media goes on an audio track." });
    const added = addClip(document, song, 2, 1_000_000);
    expect(added.ok).toBe(true);
    if (!added.ok) return;
    document = added.document;
    expect(document.clips[0]).toMatchObject({ track: 2, start_us: 999_990, in_us: 0, out_us: 3_000_000 });
    expect(trimClipEnd(document, added.clipId!, 9_000_000).ok && validateTimeline(document)).toBeNull();
    const broken = { ...document, media: document.media.map((media) => ({ ...media, kind: "hologram" as unknown as TimelineMedia["kind"] })) };
    expect(validateTimeline(broken)).toMatch(/unknown kind/);
  });

  it("composites a still's bitmap through the same layer path as video frames", () => {
    let document = emptyTimeline();
    const still = describeSource("s", fakeImage(1600, 900), "");
    document = (addClip(document, still, 1, 0) as { document: typeof document }).document;
    const bitmap = fakeImage(1600, 900).bitmap;
    const layers = buildLayers(document, 1_000_000, () => bitmap, 1920, 1080);
    expect(layers).toHaveLength(1);
    expect(layers[0]).toMatchObject({ image: bitmap, width: 1600, height: 900, opacity: 1 });
    expect(buildLayers(document, 1_000_000, () => null, 1920, 1080)).toHaveLength(0);
  });
});

describe("relinking offline media", () => {
  const media: TimelineMedia = describeSource("s", fakeImage(), "sha256:aa");
  it("lists media without an open file, never titles", () => {
    let document = emptyTimeline();
    document = (addClip(document, media, 1, 0) as { document: typeof document }).document;
    document = (addTitle(document, DEFAULT_TITLE, 0, 0) as { document: typeof document }).document;
    expect(offlineMedia(document, { media: () => null }).map((item) => item.id)).toEqual(["s"]);
    expect(offlineMedia(document, { media: (id) => (id === "s" ? fakeImage() : null) })).toEqual([]);
  });
  it("accepts only the file whose fingerprint matches, and only when it plays as the same kind of media", () => {
    expect(relinkVerdict(media, facts(), fakeImage())).toEqual({ ok: true, verified: true, warnings: [] });
    const other = relinkVerdict(media, facts({ fingerprint: "sha256:bb", name: "other.png" }), fakeImage());
    expect(other.ok).toBe(false);
    if (!other.ok) expect(other.reason).toContain("fingerprint differs");
    const unplayable = relinkVerdict(media, facts({ warning: "Large still" }), null);
    expect(unplayable).toEqual({ ok: false, reason: "Large still" });
    const wrongKind = relinkVerdict(media, facts(), fakeAudio());
    expect(wrongKind.ok).toBe(false);
    if (!wrongKind.ok) expect(wrongKind.reason).toContain("different kind of media");
  });
  it("falls back to the contextual rules when no fingerprint was recorded", () => {
    const unprinted = { ...media, fingerprint: "" };
    const verdict = relinkVerdict(unprinted, facts({ name: "renamed.png", size_bytes: 1 }), fakeImage());
    expect(verdict.ok).toBe(true);
    if (verdict.ok) { expect(verdict.verified).toBe(false); expect(verdict.warnings.join(" ")).toMatch(/file name .* differs/); expect(verdict.warnings.join(" ")).toMatch(/size differs/); }
  });
});
