import { ArrayBufferTarget, Muxer } from "mp4-muxer";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { mediaType, projectType } from "../../src/app/config";
import { StudioWorkspace } from "../../src/app/workspaceHost";
import type { StudioBridge } from "../../src/bridge/client";
import type { RecordPage } from "../../src/bridge/validation";

const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { callback(0); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue(null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

/** A real MP4 (mp4-muxer, synthetic samples) so the Studio's intake runs the demuxer and the fingerprint for real. */
function synthetic(name: string, seed: number): File {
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
function fakeBridge(): StudioBridge {
  const pages: Record<string, RecordPage> = { [projectType.id]: { records: [] }, [mediaType.id]: { records: [] } };
  const query = vi.fn<StudioBridge["query"]>().mockImplementation((typeId) => Promise.resolve(pages[typeId] ?? { records: [] }));
  return { query, read: vi.fn(), present: vi.fn(), isReady: () => true, requestsUsed: () => query.mock.calls.length, onReady: () => () => undefined, onClosed: () => () => undefined, dispose: () => undefined } as unknown as StudioBridge;
}
function mount() {
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <StudioWorkspace bridge={fakeBridge()} />, root));
}
function button(label: string): HTMLButtonElement {
  const element = [...document.querySelectorAll<HTMLButtonElement>("button")].find((candidate) => candidate.getAttribute("aria-label") === label || candidate.textContent === label);
  if (!element) throw new Error(`Missing button: ${label}`);
  return element;
}
/** Chooses files in a hidden file input the way a native dialog would: the list lands on the input and change fires. */
function choose(label: string, file: File) {
  const input = document.querySelector<HTMLInputElement>(`input[type="file"][aria-label="${label}"]`)!;
  Object.defineProperty(input, "files", { value: [file], configurable: true });
  input.dispatchEvent(new Event("change", { bubbles: true }));
}
const status = () => document.querySelector(".studio-status-text")?.textContent ?? "";

describe("relinking offline media in the Studio", () => {
  it("marks a closed file offline, refuses a file whose fingerprint differs, and accepts the original", async () => {
    mount();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Loaded 0 projects"));
    const original = synthetic("take3.mp4", 31);
    choose("Open media files", original);
    await vi.waitFor(() => expect(button("Add take3.mp4 to the timeline").disabled).toBe(false));
    button("Add take3.mp4 to the timeline").click();
    await vi.waitFor(() => expect(document.querySelectorAll(".studio-clip")).toHaveLength(1));
    expect(document.querySelector(".studio-clip-offline")).toBeNull();
    expect(document.querySelector("[aria-label='Offline media']")).toBeNull();
    button("Close take3.mp4").click();
    await vi.waitFor(() => expect(document.querySelector(".studio-clip-offline")).not.toBeNull());
    expect(document.querySelector("[aria-label='Offline media']")!.textContent).toContain("take3.mp4");
    expect(document.querySelector("[aria-label='Offline media']")!.textContent).toContain("Not open in this session");
    // The offline clip and the bin row both open the same chooser.
    const relinkInput = document.querySelector<HTMLInputElement>('input[type="file"][aria-label="Choose the original file to relink"]')!;
    const clicks = vi.spyOn(relinkInput, "click").mockImplementation(() => undefined);
    (document.querySelector(".studio-clip-relink") as HTMLButtonElement).click();
    button("Relink take3.mp4").click();
    expect(clicks).toHaveBeenCalledTimes(2);
    choose("Choose the original file to relink", synthetic("other.mp4", 17));
    await vi.waitFor(() => expect(status()).toContain("other.mp4 is not the file this asset describes"));
    expect(document.querySelector(".studio-clip-offline")).not.toBeNull();
    expect(relinkInput.value).toBe("");
    button("Relink take3.mp4").click();
    // The same bytes under another name: mp4-muxer stamps the creation time, so a fresh mux would differ.
    choose("Choose the original file to relink", new File([original], "take3-copy.mp4", { type: "video/mp4" }));
    await vi.waitFor(() => expect(status()).toContain("Relinked take3.mp4, verified by fingerprint."));
    expect(document.querySelector(".studio-clip-offline")).toBeNull();
    expect(document.querySelector("[aria-label='Offline media']")).toBeNull();
    expect(document.body.textContent).toContain("take3-copy.mp4");
    expect(document.querySelectorAll(".studio-clip")).toHaveLength(1);
  });
});
