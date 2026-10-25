import { ArrayBufferTarget, Muxer } from "mp4-muxer";
import { describe, expect, it } from "vitest";
import { groupContiguous, readRanges } from "../../src/media/bytes";
import { openIsoMedia, sampleIndexAt, syncIndexBefore, webCodecsName, type SampleRef } from "../../src/media/iso";
import { timecode } from "../../src/media/time";

const AVCC = new Uint8Array([1, 0x64, 0x00, 0x28, 0xff, 0xe0, 0x00]);
const AAC = new Uint8Array([0x11, 0x90]);
const FRAME_US = 33_333;
const AUDIO_US = 21_333;

function synthetic(fastStart: false | "in-memory") {
  const muxer = new Muxer({ target: new ArrayBufferTarget(), fastStart,
    video: { codec: "avc", width: 320, height: 180 }, audio: { codec: "aac", numberOfChannels: 2, sampleRate: 48000 } });
  const videoBytes: Uint8Array[] = []; const audioBytes: Uint8Array[] = [];
  for (let index = 0; index < 30; index++) {
    const bytes = new Uint8Array(40 + index); for (let i = 0; i < bytes.length; i++) bytes[i] = (index * 31 + i) & 255;
    videoBytes.push(bytes);
    muxer.addVideoChunkRaw(bytes, index % 10 === 0 ? "key" : "delta", index * FRAME_US, FRAME_US,
      index === 0 ? { decoderConfig: { codec: "avc1.640028", description: AVCC } } : undefined);
  }
  for (let index = 0; index < 20; index++) {
    const bytes = new Uint8Array(12 + index); for (let i = 0; i < bytes.length; i++) bytes[i] = (index * 7 + i * 3) & 255;
    audioBytes.push(bytes);
    muxer.addAudioChunkRaw(bytes, "key", index * AUDIO_US, AUDIO_US,
      index === 0 ? { decoderConfig: { codec: "mp4a.40.2", description: AAC, sampleRate: 48000, numberOfChannels: 2 } } : undefined);
  }
  muxer.finalize();
  const file = new File([muxer.target.buffer!], "synthetic.mp4", { type: "video/mp4" });
  return { file, videoBytes, audioBytes };
}

describe("ISO demuxer", () => {
  for (const fastStart of [false, "in-memory"] as const) {
    it(`indexes samples with moov ${fastStart ? "first" : "last"} without reading the whole file`, async () => {
      const { file, videoBytes, audioBytes } = synthetic(fastStart);
      const media = await openIsoMedia(file);
      expect(media.container).toBe("mp4");
      expect(media.fragmented).toBe(false);
      expect(media.video?.codec).toBe("avc1.640028");
      expect(media.video?.width).toBe(320);
      expect(media.video?.height).toBe(180);
      expect(Array.from(media.video!.description!)).toEqual(Array.from(AVCC));
      expect(media.video?.samples).toHaveLength(30);
      expect(media.video?.samples.map((sample) => sample.sync)).toEqual(Array.from({ length: 30 }, (_, index) => index % 10 === 0));
      expect(media.video?.samples[1]?.cts_us).toBe(FRAME_US);
      expect(Math.abs((media.video?.frameRateMilli ?? 0) - 30000)).toBeLessThanOrEqual(10);
      expect(media.audio?.codec).toBe("mp4a.40.2");
      expect(media.audio?.sampleRate).toBe(48000);
      expect(media.audio?.channels).toBe(2);
      expect(Array.from(media.audio!.description!)).toEqual(Array.from(AAC));
      expect(media.audio?.samples).toHaveLength(20);
      expect(media.duration_us).toBeGreaterThanOrEqual(29 * FRAME_US);
      const video = await readRanges(file, media.video!.samples);
      video.forEach((bytes, index) => expect(Array.from(bytes)).toEqual(Array.from(videoBytes[index]!)));
      const audio = await readRanges(file, media.audio!.samples);
      audio.forEach((bytes, index) => expect(Array.from(bytes)).toEqual(Array.from(audioBytes[index]!)));
    });
  }
  it("rejects a file without a movie header", async () => {
    const file = new File([new Uint8Array(64)], "junk.mp4", { type: "video/mp4" });
    await expect(openIsoMedia(file)).rejects.toThrow();
  });
});

describe("sample lookup", () => {
  const samples: SampleRef[] = Array.from({ length: 12 }, (_, index) => ({ offset: index * 10, size: 10, cts_us: index * 1000, dts_us: index * 1000, duration_us: 1000, sync: index % 5 === 0 }));
  it("finds the displayed sample and its preceding sync sample", () => {
    expect(sampleIndexAt(samples, 0)).toBe(0);
    expect(sampleIndexAt(samples, 4500)).toBe(4);
    expect(sampleIndexAt(samples, 99_999)).toBe(11);
    expect(syncIndexBefore(samples, 4)).toBe(0);
    expect(syncIndexBefore(samples, 7)).toBe(5);
  });
  it("groups contiguous byte ranges and keeps gaps apart", () => {
    const groups = groupContiguous([{ offset: 0, size: 10 }, { offset: 10, size: 5 }, { offset: 40, size: 2 }]);
    expect(groups).toEqual([{ offset: 0, size: 15, members: [0, 1] }, { offset: 40, size: 2, members: [2] }]);
  });
  it("normalises codec names and formats timecode", () => {
    expect(webCodecsName("Opus")).toBe("opus");
    expect(webCodecsName("avc1.640028")).toBe("avc1.640028");
    expect(timecode(61_500_000, 25_000)).toBe("00:01:01:12");
    expect(timecode(0, null)).toBe("00:00:00:00");
  });
});
