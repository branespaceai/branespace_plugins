import { describe, expect, it, vi } from "vitest";
import type { RenderFacts } from "../../src/export/renderer";
import { isWorkerReply, renderInWorker, serializeSources, workerSources } from "../../src/export/workerClient";
import type { IsoMedia } from "../../src/media/iso";
import type { MediaSource, SourceLookup } from "../../src/media/source";
import { emptyTimeline, type TimelineDocument, type TimelineMedia } from "../../src/timeline/model";

class FakeWorker extends EventTarget {
  postMessage = vi.fn();
  terminate = vi.fn();
  emit(data: unknown) { this.dispatchEvent(new MessageEvent("message", { data })); }
  crash(message: string) { this.dispatchEvent(new ErrorEvent("error", { message })); }
}
const file = (name: string) => new File([new Uint8Array([1, 2, 3])], name, { type: "video/mp4" });
function media(id: string, extra: Partial<TimelineMedia> = {}): TimelineMedia {
  return { id, name: `${id}.bin`, size_bytes: 3, fingerprint: "", duration_us: 1_000_000, width: null, height: null, has_video: true, has_audio: false, ...extra };
}
const facts: RenderFacts = { width: 2, height: 2, fps: 30, frames: 1, duration_ms: 33, size_bytes: 3, video_codec: "avc1.640028", audio_codec: null, video_bitrate: 1, render_ms: 1 };
const job = () => ({ document: emptyTimeline(), sources: [], options: { width: 2, height: 2, fps: 30, videoBitrate: 1, audioBitrate: 1 }, audio: null });
const worker = () => { const fake = new FakeWorker(); return { fake, asWorker: fake as unknown as Worker }; };

describe("render worker sources", () => {
  it("carries ISO files with their tables and stills with their bitmaps, and leaves decoded audio behind", () => {
    const isoFile = file("take.mp4");
    const iso: IsoMedia = { file: isoFile, container: "mp4", duration_us: 1_000_000, fragmented: false, video: null, audio: null };
    const bitmap = {} as ImageBitmap;
    const stillFile = file("still.png");
    const sources: Record<string, MediaSource> = {
      v: { kind: "iso", file: isoFile, iso },
      i: { kind: "image", file: stillFile, bitmap, width: 4, height: 3 },
      a: { kind: "audio", file: file("tone.wav"), buffer: {} as AudioBuffer, duration_us: 1, sampleRate: 48000, channels: 1 },
    };
    const lookup: SourceLookup = { media: (id) => sources[id] ?? null };
    const document: TimelineDocument = { ...emptyTimeline(), media: [media("v"), media("i", { kind: "image" }), media("a", { kind: "audio", has_video: false, has_audio: true }), media("t", { kind: "title" })] };
    const list = serializeSources(document, lookup);
    expect(list.map((source) => source.id)).toEqual(["v", "i"]);
    const inWorker = workerSources(list);
    expect(inWorker.media("v")).toEqual({ kind: "iso", file: isoFile, iso });
    expect(inWorker.media("i")).toEqual({ kind: "image", file: stillFile, bitmap, width: 4, height: 3 });
    expect(inWorker.media("a")).toBeNull();
    expect(inWorker.media("t")).toBeNull();
    expect(isWorkerReply({ kind: "progress" })).toBe(true);
    expect(isWorkerReply(null)).toBe(false);
  });
});

describe("renderInWorker", () => {
  it("posts the job, relays progress and resolves with the finished file", async () => {
    const { fake, asWorker } = worker();
    const onProgress = vi.fn();
    const promise = renderInWorker(asWorker, job(), onProgress);
    expect(fake.postMessage).toHaveBeenCalledWith(expect.objectContaining({ kind: "render", sources: [] }), []);
    fake.emit({ kind: "progress", fraction: 0.5, stage: "Encoding frame 1 of 2" });
    expect(onProgress).toHaveBeenCalledWith(0.5, "Encoding frame 1 of 2");
    const rendered = file("cutroom-render-2p.mp4");
    fake.emit({ kind: "done", file: rendered, facts });
    await expect(promise).resolves.toEqual({ file: rendered, facts });
    expect(fake.terminate).not.toHaveBeenCalled();
  });

  it("rejects on a reported failure or a crashed worker", async () => {
    const first = worker();
    const failed = renderInWorker(first.asWorker, job());
    first.fake.emit({ kind: "failed", message: "The decoder stalled during the render." });
    await expect(failed).rejects.toThrow("The decoder stalled during the render.");
    const second = worker();
    const crashed = renderInWorker(second.asWorker, job());
    second.fake.crash("ReferenceError: boom");
    await expect(crashed).rejects.toThrow("ReferenceError: boom");
  });

  it("terminates the worker when cancelled and transfers each audio buffer once", async () => {
    const { fake, asWorker } = worker();
    const controller = new AbortController();
    const promise = renderInWorker(asWorker, job(), undefined, controller.signal);
    controller.abort();
    await expect(promise).rejects.toThrow("Render cancelled.");
    expect(fake.terminate).toHaveBeenCalledTimes(1);
    const mono = new Float32Array(8);
    const stereo = worker();
    renderInWorker(stereo.asWorker, { ...job(), audio: { left: mono, right: mono, sampleRate: 48000 } }).catch(() => undefined);
    expect(stereo.fake.postMessage.mock.calls[0]![1]).toHaveLength(1);
    const separate = worker();
    renderInWorker(separate.asWorker, { ...job(), audio: { left: new Float32Array(8), right: new Float32Array(8), sampleRate: 48000 } }).catch(() => undefined);
    expect(separate.fake.postMessage.mock.calls[0]![1]).toHaveLength(2);
  });
});
