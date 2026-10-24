import { ArrayBufferTarget, Muxer } from "mp4-muxer";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { Editor } from "../../src/contextual/Editor";
import { applyDraft, buildEditorProposal, cutYieldText, draftChanged, draftOf, parseEditorRecord, printable } from "../../src/contextual/editorModel";
import { projectFrame } from "../../src/app/config";
import { fingerprint } from "../../src/media/inspect";
import { emptyTimeline, type TimelineMedia } from "../../src/timeline/model";
import { addClip, addEffect, addTitle, updateClip } from "../../src/timeline/operations";
import { toStored, type Stored } from "../../src/timeline/storage";
import { contextRead, fakeBridge } from "../projectCard.test";
import { DEFAULT_TITLE } from "../../src/timeline/effects";
import type { Document } from "../../src/bridge/validation";

const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { callback(0); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue(null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});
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
function ok<T extends { ok: boolean }>(result: T): Extract<T, { ok: true }> {
  if (!result.ok) throw new Error((result as unknown as { reason: string }).reason);
  return result as Extract<T, { ok: true }>;
}
const project = { name: "Product trailer", description: "Thirty seconds.", format: "720p", frame_rate: "30", status: "draft", tags: ["promo"], notes: "Use take 3." };
/** A saved cut: the file clip with an effect and a fade, and a title that dissolves in. */
function savedCut(print: string, size: number): Stored {
  const file: TimelineMedia = { id: "m1", name: "take3.mp4", size_bytes: size, fingerprint: print, duration_us: 2_000_000, width: 320, height: 180, has_video: true, has_audio: true };
  let document = emptyTimeline({ width: 1280, height: 720, fps_num: 30 });
  const clip = ok(addClip(document, file, 1, 0)); document = clip.document;
  document = ok(addEffect(document, clip.clipId!, "sepia")).document;
  document = ok(updateClip(document, clip.clipId!, { fade_in_us: 200_000 })).document;
  const title = ok(addTitle(document, { ...DEFAULT_TITLE, text: "Hello" }, 0, 500_000, 1_000_000)); document = title.document;
  document = ok(updateClip(document, title.clipId!, { transition_in: { type: "dip_to_black", duration_us: 300_000 } })).document;
  return toStored(document);
}
function mount(bridge: ReturnType<typeof fakeBridge>["bridge"]) {
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <Editor bridge={bridge} />, root));
}
function button(label: string): HTMLButtonElement {
  const element = [...document.querySelectorAll<HTMLButtonElement>("button")].find((candidate) => candidate.getAttribute("aria-label") === label || candidate.textContent === label);
  if (!element) throw new Error(`Missing button: ${label}`);
  return element;
}
function dropOnBin(file: File) {
  const browser = document.querySelector<HTMLElement>(".studio-browser")!;
  const event = new Event("drop", { bubbles: true, cancelable: true }) as DragEvent;
  Object.defineProperty(event, "dataTransfer", { value: { types: ["Files"], files: [file] } });
  browser.dispatchEvent(event);
}
const footer = () => document.querySelector(".studio-status-meta")?.textContent ?? "";
const status = () => document.querySelector(".studio-status-text")?.textContent ?? "";
const clips = () => document.querySelectorAll(".studio-clip").length;
const offlineClips = () => document.querySelectorAll(".studio-clip-offline").length;

describe("project editor", () => {
  it("loads the saved cut with its clips, effect, transition and title into a fresh mount, with the file offline", async () => {
    const file = synthetic();
    const { bridge } = fakeBridge(contextRead({ ...project, timeline: savedCut(await fingerprint(file), file.size) }));
    mount(bridge);
    await vi.waitFor(() => expect(footer()).toContain("Cut saved at revision 3"));
    expect(clips()).toBe(2);
    expect(offlineClips()).toBe(1);
    expect(document.querySelector("[aria-label='Hello clip']")).not.toBeNull();
    expect(document.querySelector("[aria-label='take3.mp4 clip']")).not.toBeNull();
    expect(document.body.textContent).toContain("Dip to black");
    expect(document.body.textContent).toContain("Product trailer");
    expect(document.body.textContent).toContain("720p (1280 x 720) · 30 fps");
    expect(button("Relink take3.mp4")).toBeTruthy();
    expect(button("Save to Branespace").disabled).toBe(true);
    expect(button("Undo").disabled).toBe(true);
    expect(bridge.proposeUpdate).not.toHaveBeenCalled();
    document.querySelector<HTMLButtonElement>(".studio-library .studio-row-main")!.click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("the other fields change in the Branespace form"));
    expect(document.body.textContent).toContain("Use take 3.");
  });
  it("relinks the file by fingerprint when it is opened, then proposes the complete record with the cut and relevance text", async () => {
    const file = synthetic();
    const { bridge } = fakeBridge(contextRead({ ...project, timeline: savedCut(await fingerprint(file), file.size) }));
    mount(bridge);
    await vi.waitFor(() => expect(clips()).toBe(2));
    dropOnBin(synthetic("other.mp4", 17));
    await vi.waitFor(() => expect(document.body.textContent).toContain("other.mp4"));
    await vi.waitFor(() => expect(document.querySelector(".studio-row-caption")?.textContent).not.toContain("Inspecting"));
    expect(offlineClips()).toBe(1);
    dropOnBin(file);
    await vi.waitFor(() => expect(status()).toBe("Relinked take3.mp4, verified by fingerprint."));
    expect(offlineClips()).toBe(0);
    expect(document.querySelector("[aria-label='Relink take3.mp4']")).toBeNull();
    expect(footer()).toContain("Cut saved at revision 3");
    button("Title").click();
    await vi.waitFor(() => expect(clips()).toBe(3));
    expect(footer()).toContain("Unsaved changes");
    expect(button("Save to Branespace").disabled).toBe(false);
    button("Save to Branespace").click();
    await vi.waitFor(() => expect(status()).toBe("Save cancelled. Your draft is preserved."));
    const [revision, proposed] = vi.mocked(bridge.proposeUpdate).mock.calls[0]!;
    expect(revision).toBe(3);
    const timeline = proposed.timeline as Stored;
    expect((timeline.clips as Stored[]).length).toBe(3);
    expect((timeline.media as Stored[]).map((media) => media.name)).toEqual(["take3.mp4", "Hello", "Title"]);
    expect(proposed.yield_text).toBe("promo · Hello · Title · take3.mp4");
    expect({ ...proposed, timeline: undefined, yield_text: undefined }).toEqual({ ...project, timeline: undefined, yield_text: undefined });
    expect(clips()).toBe(3);
  });
  it("re-reads the record after a completed save and keeps the editing history", async () => {
    const { bridge } = fakeBridge(contextRead({ ...project, timeline: savedCut("sha256:" + "0".repeat(64), 10) }));
    mount(bridge);
    await vi.waitFor(() => expect(clips()).toBe(2));
    button("Title").click();
    await vi.waitFor(() => expect(clips()).toBe(3));
    vi.mocked(bridge.proposeUpdate).mockImplementationOnce(async (_revision, proposed) => {
      vi.mocked(bridge.readContext).mockResolvedValueOnce(contextRead(proposed as Record<string, unknown>, 4));
      return { outcome: "completed" };
    });
    button("Save to Branespace").click();
    await vi.waitFor(() => expect(footer()).toContain("Cut saved at revision 4"));
    expect(bridge.readContext).toHaveBeenCalledTimes(2);
    expect(clips()).toBe(3);
    expect(button("Undo").disabled).toBe(false);
    expect(button("Save to Branespace").disabled).toBe(true);
  });
  it("keeps the draft on conflict until an explicit reload replaces it with the saved cut", async () => {
    const stored = savedCut("sha256:" + "1".repeat(64), 10);
    const { bridge } = fakeBridge(contextRead({ ...project, timeline: stored }));
    mount(bridge);
    await vi.waitFor(() => expect(clips()).toBe(2));
    button("Title").click();
    await vi.waitFor(() => expect(clips()).toBe(3));
    vi.mocked(bridge.proposeUpdate).mockResolvedValueOnce({ outcome: "conflict" });
    button("Save to Branespace").click();
    await vi.waitFor(() => expect(footer()).toContain("The record changed elsewhere"));
    expect(clips()).toBe(3);
    expect(button("Save to Branespace").disabled).toBe(true);
    vi.mocked(bridge.readContext).mockResolvedValueOnce(contextRead({ ...project, notes: "Edited elsewhere", timeline: stored }, 5));
    button("Reload the saved project").click();
    await vi.waitFor(() => expect(status()).toBe("Reloaded the latest revision."));
    expect(clips()).toBe(2);
    expect(footer()).toContain("Cut saved at revision 5");
    button("Title").click();
    await vi.waitFor(() => expect(button("Save to Branespace").disabled).toBe(false));
  });
  it("locks saving for the mount after an uncertain outcome", async () => {
    const { bridge } = fakeBridge(contextRead(project));
    mount(bridge);
    await vi.waitFor(() => expect(footer()).toContain("No cut saved yet"));
    expect(button("Save to Branespace").disabled).toBe(true);
    button("Title").click();
    await vi.waitFor(() => expect(button("Save to Branespace").disabled).toBe(false));
    vi.mocked(bridge.proposeUpdate).mockResolvedValueOnce({ outcome: "outcome_unknown" });
    button("Save to Branespace").click();
    await vi.waitFor(() => expect(footer()).toContain("may have applied"));
    button("Title").click();
    await vi.waitFor(() => expect(clips()).toBe(2));
    expect(button("Save to Branespace").disabled).toBe(true);
    expect(bridge.proposeUpdate).toHaveBeenCalledTimes(1);
    expect((vi.mocked(bridge.proposeUpdate).mock.calls[0]![1].timeline as Stored).clips).toHaveLength(1);
  });
  it("refuses a saved cut it cannot read and leaves the record alone", async () => {
    const { bridge } = fakeBridge(contextRead({ ...project, timeline: { schema: "cutroom.project.timeline.v9" } }));
    mount(bridge);
    await vi.waitFor(() => expect(status()).toContain("The saved timeline is invalid: timeline uses an unknown schema."));
    expect(button("Save to Branespace").disabled).toBe(true);
    expect(footer()).toContain("Waiting for the project record.");
  });
  it("builds relevance text from tags, titles and file names within Core's shared budget and keeps it printable", () => {
    const record = { ...project, notes: "line one\nline two" } as unknown as Document;
    let document = emptyTimeline();
    document = ok(addTitle(document, { ...DEFAULT_TITLE, text: "Hello\nworld" }, 0, 0)).document;
    expect(cutYieldText(record, document, 2048)).toBe("promo · Hello world");
    expect(printable("a\u0000b  c d")).toBe("a b c d");
    const proposal = buildEditorProposal({ ...record, notes: "n".repeat(2030) }, document);
    expect(proposal.yield_text).toBeUndefined();
    const parsed = parseEditorRecord({ ...project, timeline: toStored(document) });
    expect(parsed.timeline!.media[0]!.title!.text).toBe("Hello\nworld");
    expect(parseEditorRecord(project).timeline).toBeNull();
  });
});

describe("project settings in the editor", () => {
  it("edits a custom frame in the inspector, follows it in the readout, refuses to save without a size and proposes the fields with the cut", async () => {
    const { bridge } = fakeBridge(contextRead({ ...project, format: "custom" }));
    mount(bridge);
    await vi.waitFor(() => expect(footer()).toContain("Set a custom width and height"));
    expect(document.body.textContent).toContain("Custom · 30 fps");
    expect(button("Save to Branespace").disabled).toBe(true);
    document.querySelector<HTMLButtonElement>(".studio-library .studio-row-main")!.click();
    await vi.waitFor(() => expect(document.querySelector("[aria-label='Width (px)']")).not.toBeNull());
    expect(document.body.textContent).toContain("Custom (size not set)");
    const width = document.querySelector<HTMLInputElement>("[aria-label='Width (px)']")!;
    const height = document.querySelector<HTMLInputElement>("[aria-label='Height (px)']")!;
    width.value = "1441"; width.dispatchEvent(new Event("change", { bubbles: true }));
    await vi.waitFor(() => expect(footer()).toContain("Set a custom width and height"));
    expect(button("Save to Branespace").disabled).toBe(true);
    height.value = "1080"; height.dispatchEvent(new Event("change", { bubbles: true }));
    await vi.waitFor(() => expect(document.body.textContent).toContain("Custom (1440 x 1080) · 30 fps"));
    expect(footer()).toContain("Unsaved changes");
    expect(button("Save to Branespace").disabled).toBe(false);
    button("Save to Branespace").click();
    await vi.waitFor(() => expect(status()).toBe("Save cancelled. Your draft is preserved."));
    const [, proposed] = vi.mocked(bridge.proposeUpdate).mock.calls[0]!;
    expect(proposed).toMatchObject({ format: "custom", custom_width: 1440, custom_height: 1080, frame_rate: "30" });
    expect((proposed.timeline as Stored).settings).toMatchObject({ width: 1440, height: 1080 });
  });
  it("drops the custom size when a preset is chosen, flags any changed setting and rounds custom sizes to even pixels", () => {
    const record = { ...project, format: "custom", custom_width: 1440, custom_height: 1080 } as unknown as Document;
    const draft = draftOf(parseEditorRecord(record).project);
    expect(draftChanged(record, draft)).toBe(false);
    const preset = applyDraft(record, { ...draft, format: "720p" });
    expect(preset).not.toHaveProperty("custom_width");
    expect(preset.format).toBe("720p");
    expect(draftChanged(record, { ...draft, frame_rate: "25" })).toBe(true);
    expect(projectFrame({ format: "custom", custom_width: 17, custom_height: 8192 })).toEqual({ width: 16, height: 8192, label: "Custom (16 x 8192)" });
    expect(projectFrame({ format: "custom", custom_width: 15, custom_height: 100 })).toBeNull();
    expect(projectFrame({ format: "720p" })).toMatchObject({ width: 1280, height: 720 });
  });
});
