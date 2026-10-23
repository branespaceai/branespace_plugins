import { ArrayBufferTarget, Muxer } from "mp4-muxer";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { mediaType } from "../src/app/config";
import type { ContextBridge } from "../src/contextual/bridge";
import { MediaPlayer, type Playback, type PlaybackFactory } from "../src/contextual/MediaPlayer";
import { fingerprint } from "../src/media/inspect";
import type { IsoMedia } from "../src/media/iso";
import type { PlayerCallbacks } from "../src/media/player";
import { contextRead, fakeBridge } from "./projectCard.test";

const cleanups: (() => void)[] = [];
beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

/** A real MP4 (mp4-muxer, synthetic samples) so relinking runs the demuxer and the fingerprint for real. */
function synthetic(name = "take3.mp4", seed = 31): File {
  const muxer = new Muxer({ target: new ArrayBufferTarget(), fastStart: "in-memory", video: { codec: "avc", width: 320, height: 180 }, audio: { codec: "aac", numberOfChannels: 2, sampleRate: 48000 } });
  for (let index = 0; index < 30; index++) {
    const bytes = new Uint8Array(40 + index); for (let i = 0; i < bytes.length; i++) bytes[i] = (index * seed + i) & 255;
    muxer.addVideoChunkRaw(bytes, index % 10 === 0 ? "key" : "delta", index * 33_333, 33_333, index === 0 ? { decoderConfig: { codec: "avc1.640028", description: new Uint8Array([1, 0x64, 0, 0x28, 0xff, 0xe0, 0]) } } : undefined);
  }
  for (let index = 0; index < 20; index++) {
    const bytes = new Uint8Array(12 + index); for (let i = 0; i < bytes.length; i++) bytes[i] = (index * 7 + i * 3) & 255;
    muxer.addAudioChunkRaw(bytes, "key", index * 21_333, 21_333, index === 0 ? { decoderConfig: { codec: "mp4a.40.2", description: new Uint8Array([0x11, 0x90]), sampleRate: 48000, numberOfChannels: 2 } } : undefined);
  }
  muxer.finalize();
  return new File([muxer.target.buffer!], name, { type: "video/mp4" });
}
/** A playback double: jsdom has neither WebGL2 nor WebCodecs, so the view's transport is driven through this port. */
function fakePlayback() {
  let callbacks: PlayerCallbacks | null = null;
  let media: IsoMedia | null = null;
  const port: Playback & { time(value: number): void } = {
    muted: false, get duration_us() { return media?.duration_us ?? 0; },
    load: vi.fn(async (value: IsoMedia) => { media = value; callbacks?.onState("ready", null); callbacks?.onTime(0); }),
    play: vi.fn(() => callbacks?.onState("playing", null)), pause: vi.fn(() => callbacks?.onState("paused", null)),
    seek: vi.fn(async (time_us: number) => { callbacks?.onTime(time_us); callbacks?.onState("paused", null); }), dispose: vi.fn(),
    time: (value) => callbacks?.onTime(value),
  };
  const factory: PlaybackFactory = (_canvas, given) => { callbacks = given; return port; };
  return { factory, port };
}
function mount(bridge: ContextBridge, factory: PlaybackFactory) {
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <MediaPlayer bridge={bridge} createPlayback={factory} />, root));
}
function button(label: string): HTMLButtonElement {
  const element = [...document.querySelectorAll<HTMLButtonElement>("button")].find((candidate) => candidate.getAttribute("aria-label") === label || candidate.textContent === label);
  if (!element) throw new Error(`Missing button: ${label}`);
  return element;
}
function dropFile(file: File) {
  const stage = document.querySelector<HTMLElement>(".ctx-stage")!;
  const event = new Event("drop", { bubbles: true, cancelable: true }) as DragEvent;
  Object.defineProperty(event, "dataTransfer", { value: { types: ["Files"], files: [file] } });
  stage.dispatchEvent(event);
}
function setLabel(value: string) { const input = document.querySelector<HTMLInputElement>('input[aria-label="Mark label"]')!; input.value = value; input.dispatchEvent(new Event("input", { bubbles: true })); }
const record = { name: "take3.mp4", kind: "video", description: "", tags: ["interview"], notes: "Second interview", marks: [{ label: "intro", in_ms: 0, out_ms: 400 }] };

describe("media player and trimmer", () => {
  it("starts offline, refuses a file whose fingerprint differs, and links the verified one", async () => {
    const file = synthetic();
    const print = await fingerprint(file);
    const stored = { ...record, container: "mp4", video_codec: "avc1.640028", audio_codec: "mp4a.40.2", duration_ms: 1000, width: 320, height: 180, size_bytes: file.size, fingerprint: print, yield_text: "stale" };
    const { bridge } = fakeBridge(contextRead(stored, 2, mediaType.id));
    const { factory, port } = fakePlayback();
    mount(bridge, factory);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Re-open take3.mp4 to play it."));
    expect(document.body.textContent).toContain("Offline");
    expect(button("Play").disabled).toBe(true);
    dropFile(synthetic("other.mp4", 17));
    await vi.waitFor(() => expect(document.body.textContent).toContain("other.mp4 is not the file this asset describes"));
    expect(port.load).not.toHaveBeenCalled();
    dropFile(file);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Linked · verified by fingerprint"));
    expect(port.load).toHaveBeenCalledTimes(1);
    await vi.waitFor(() => expect(button("Play").disabled).toBe(false));
    expect(document.body.textContent).toContain("No unsaved changes.");
    expect(document.body.textContent).not.toContain("(record:");
    expect(button("Review & save").disabled).toBe(true);
    expect(document.querySelector<HTMLElement>(".ctx-stage")!.style.getPropertyValue("--ctx-aspect")).toBe("320 / 180");
  });
  it("binds a record without a fingerprint, trims a mark from the transport and proposes the full document at the record revision", async () => {
    const file = synthetic();
    const print = await fingerprint(file);
    const { bridge } = fakeBridge(contextRead(record, 2, mediaType.id));
    const { factory, port } = fakePlayback();
    mount(bridge, factory);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Re-open take3.mp4"));
    dropFile(file);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Linked · not verified"));
    expect(document.body.textContent).toContain("No fingerprint is recorded yet");
    expect(document.body.textContent).toContain("Changes to save");
    expect(document.body.textContent).toContain(`Fingerprint: not set → ${print}`);
    port.time(250_000); button("Set in").click();
    port.time(800_000); button("Set out").click();
    expect(button("Add mark").disabled).toBe(true);
    setLabel("best answer");
    expect(button("Add mark").disabled).toBe(false);
    button("Add mark").click();
    expect(document.body.textContent).toContain("best answer");
    expect(document.body.textContent).toContain("1 new mark");
    button("Remove intro").click();
    expect(document.body.textContent).toContain("1 mark removed");
    button("Review & save").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Save cancelled. Your draft is preserved."));
    expect(bridge.proposeUpdate).toHaveBeenCalledTimes(1);
    const [revision, proposed] = vi.mocked(bridge.proposeUpdate).mock.calls[0]!;
    expect(revision).toBe(2);
    expect(proposed).toEqual({ name: "take3.mp4", kind: "video", description: "", tags: ["interview"], notes: "Second interview", container: "mp4", video_codec: "avc1.640028", audio_codec: "mp4a.40.2",
      duration_ms: 1000, width: 320, height: 180, size_bytes: file.size, fingerprint: print, marks: [{ label: "best answer", in_ms: 250, out_ms: 800 }],
      yield_text: "take3.mp4\ninterview\nbest answer\nSecond interview" });
    expect(document.body.textContent).toContain("best answer");
    expect(document.body.textContent).toContain("Linked · not verified");
  });
  it("keeps the draft on conflict until an explicit reload, then re-verifies the file against the new revision", async () => {
    const file = synthetic();
    const print = await fingerprint(file);
    const { bridge } = fakeBridge(contextRead(record, 2, mediaType.id));
    const { factory, port } = fakePlayback();
    mount(bridge, factory);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Re-open take3.mp4"));
    dropFile(file);
    await vi.waitFor(() => expect(button("Play").disabled).toBe(false));
    port.time(100_000); button("Set in").click(); port.time(200_000); button("Set out").click(); setLabel("hook"); button("Add mark").click();
    vi.mocked(bridge.proposeUpdate).mockResolvedValueOnce({ outcome: "conflict" });
    button("Review & save").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("changed elsewhere"));
    expect(button("Review & save").disabled).toBe(true);
    expect(document.body.textContent).toContain("hook");
    vi.mocked(bridge.readContext).mockResolvedValueOnce(contextRead({ ...record, fingerprint: print, notes: "Edited elsewhere" }, 3, mediaType.id));
    button("Reload latest").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Reloaded the latest revision."));
    expect(document.body.textContent).not.toContain("hook");
    expect(document.body.textContent).toContain("Linked · verified by fingerprint");
    expect(document.body.textContent).toContain("Revision 3");
    port.time(100_000); button("Set in").click(); port.time(200_000); button("Set out").click(); setLabel("hook"); button("Add mark").click();
    expect(button("Review & save").disabled).toBe(false);
  });
  it("locks saving after an uncertain outcome and after a missing reply, even across reloads", async () => {
    for (const failure of ["outcome_unknown", "missing"] as const) {
      const { bridge } = fakeBridge(contextRead(record, 2, mediaType.id));
      const { factory } = fakePlayback();
      mount(bridge, factory);
      await vi.waitFor(() => expect(document.body.textContent).toContain("Re-open take3.mp4"));
      button("Remove intro").click();
      if (failure === "missing") vi.mocked(bridge.proposeUpdate).mockRejectedValueOnce(new Error("Disconnected"));
      else vi.mocked(bridge.proposeUpdate).mockResolvedValueOnce({ outcome: "outcome_unknown" });
      button("Review & save").click();
      await vi.waitFor(() => expect(document.body.textContent).toContain("Do not repeat it."));
      expect(button("Review & save").disabled).toBe(true);
      expect(document.body.textContent).not.toContain("intro →");
      button("Reload latest").click();
      await vi.waitFor(() => expect(document.body.textContent).toContain("intro"));
      button("Remove intro").click();
      expect(button("Review & save").disabled).toBe(true);
      expect(bridge.proposeUpdate).toHaveBeenCalledTimes(1);
      for (const cleanup of cleanups.splice(0)) cleanup();
      document.body.replaceChildren();
    }
  });
  it("re-reads the record after a completed save and resets the draft to what was stored", async () => {
    const { bridge } = fakeBridge(contextRead(record, 2, mediaType.id));
    const { factory } = fakePlayback();
    mount(bridge, factory);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Re-open take3.mp4"));
    vi.mocked(bridge.proposeUpdate).mockResolvedValueOnce({ outcome: "completed" });
    vi.mocked(bridge.readContext).mockResolvedValueOnce(contextRead({ ...record, marks: [] }, 3, mediaType.id));
    button("Remove intro").click();
    button("Review & save").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Revision 3"));
    expect(bridge.readContext).toHaveBeenCalledTimes(2);
    expect(document.body.textContent).toContain("No marks yet.");
    expect(document.body.textContent).toContain("No unsaved changes.");
  });
});
