import { createRoot, createSignal } from "solid-js";
import { describe, expect, it, vi } from "vitest";
import { createAgentPreview, documentLabel, type TitleChange } from "../../src/app/agentPreview";
import { createTimelineState } from "../../src/app/timelineState";
import { emptyTimeline, type TimelineMedia } from "../../src/timeline/model";
import { addClip } from "../../src/timeline/operations";
import type { AppAgentDocument, BraneView } from "../../src/types/braneView";

type Handler = AppAgentDocument<{ offset: number }, { page: string }, TitleChange>;
const title = (text: string, extra: Partial<TitleChange> = {}): TitleChange => ({ text, track: 0, start_us: 0, duration_us: 2_000_000, ...extra });

/**
 * The Studio's agent adapter over a fake v6 host that records every registered document. The timeline and the
 * adapter share one status line, as they do in the Studio.
 */
async function setup(initialLabel = "Untitled cut") {
  const documents: { handlers: Handler; finishPreview: ReturnType<typeof vi.fn>; close: ReturnType<typeof vi.fn> }[] = [];
  const view = { ready: Promise.resolve(), agent: { openDocument(handlers: Handler) {
    const entry = { handlers, finishPreview: vi.fn(), close: vi.fn() };
    documents.push(entry);
    return entry;
  } } } as unknown as BraneView;
  const report = vi.fn();
  const [label, setLabel] = createSignal(initialLabel);
  const made = createRoot((dispose) => {
    const timeline = createTimelineState({ sources: () => [], report });
    return { timeline, preview: createAgentPreview(timeline, { label, report, view }), dispose };
  });
  await Promise.resolve();
  const current = () => documents[documents.length - 1]!;
  const call = (previewId?: string, replacesPreviewId?: string) =>
    ({ revision: current().handlers.revision(), signal: new AbortController().signal, ...(previewId ? { previewId } : {}), ...(replacesPreviewId ? { replacesPreviewId } : {}) }) as never;
  const raw = async (offset = 0) => (await current().handlers.describe({ offset }, call())).page;
  const page = async (offset = 0) => JSON.parse(await raw(offset)) as Record<string, unknown>;
  return { ...made, documents, current, call, raw, page, report, setLabel };
}

describe("the cut as the Agent's live document", () => {
  it("reads and refines a pending title before recording one timeline edit", async () => {
    const { timeline, preview, current, call, page, report, dispose } = await setup();
    try {
      const original = timeline.document();
      expect(await current().handlers.propose(title("Draft title"), call("first"))).toEqual({ status: "previewed" });
      expect(await page()).toMatchObject({ preview: { text: "Draft title", track: 0, start_us: 0, duration_us: 2_000_000 }, playhead_us: 0, selected: null });
      expect(preview.pending()).toMatchObject({ id: "first", trackName: "V2", start_us: 0, duration_us: 2_000_000 });
      // The viewer is given the staged cut; the cut itself has not moved.
      expect(preview.document()).toBe(preview.pending()!.staged);
      expect(preview.document().clips).toHaveLength(1);
      expect(timeline.document()).toBe(original);
      // A rejected refinement keeps the earlier preview; an accepted one replaces it.
      expect((await current().handlers.propose(title("Draft title", { track: 99 }), call("next", "first"))).status).toBe("invalid");
      expect(preview.pending()?.id).toBe("first");
      expect(await current().handlers.propose(title("Final title"), call("next", "first"))).toEqual({ status: "previewed" });
      current().handlers.discardPreview("first");
      expect(preview.pending()?.text).toBe("Final title");
      expect(timeline.document()).toBe(original);
      preview.complete(true);
      expect(current().finishPreview).toHaveBeenCalledWith("next");
      expect(timeline.document().clips).toHaveLength(1);
      expect(timeline.document().media[0]!.title?.text).toBe("Final title");
      expect(preview.document()).toBe(timeline.document());
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("One Undo removes it."));
      await Promise.resolve();
      // Applying is not an edit against the preview: no withdrawal message follows it.
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("One Undo removes it."));
      timeline.undo();
      expect(timeline.document()).toEqual(original);
    } finally { dispose(); }
  });

  it("names the document after the cut itself and registers again only when another cut opens", async () => {
    const { timeline, documents, setLabel, dispose } = await setup("Untitled cut");
    try {
      expect(documents.map((entry) => entry.handlers.label)).toEqual(["Untitled cut"]);
      // A selection or a save changes the name the host shows; the Agent keeps the document it was given.
      setLabel("teaser.cutroom.json");
      timeline.newTitle("Opening");
      expect(documents).toHaveLength(1);
      expect(documents[0]!.close).not.toHaveBeenCalled();
      timeline.openCut(emptyTimeline());
      expect(documents.map((entry) => entry.handlers.label)).toEqual(["Untitled cut", "teaser.cutroom.json"]);
      expect(documents[0]!.close).toHaveBeenCalledTimes(1);
      expect(documentLabel(`  ${"n".repeat(300)}\u0007 `)).toHaveLength(120);
      expect(documentLabel("\u202e\u0000")).toBe("Untitled cut");
      // The host's sharing review refuses a lone surrogate: a name cut inside an emoji, or a malformed one, stays well formed.
      const cut = documentLabel(`${"n".repeat(119)}\ud83c\udfac.cutroom.json`);
      expect(cut).toBe(`${"n".repeat(119)}\ufffd`);
      expect(documentLabel("take \udfac one")).toBe("take \ufffd one");
      expect(documentLabel("\ud83c\udfac teaser")).toBe("\ud83c\udfac teaser");
    } finally { dispose(); }
  });

  it("answers an unusable proposal with a correction and stages nothing", async () => {
    const { timeline, preview, current, call, dispose } = await setup();
    try {
      timeline.newTitle("Existing");
      const reasons: string[] = [];
      for (const change of [title("   "), title("x".repeat(401)), title("On audio", { track: 2 }), title("Collides", { start_us: 1_000_000 })]) {
        const reply = await current().handlers.propose(change, call("attempt"));
        expect(reply.status).toBe("invalid");
        reasons.push((reply as { reason: string }).reason);
      }
      expect(reasons[0]).toContain("some text");
      expect(reasons[1]).toContain("400 characters");
      expect(reasons[2]).toContain("video track");
      // The timeline would have moved the title behind the existing clip; the Agent is told where there is room instead.
      expect(reasons[3]).toMatch(/V2 is occupied at start_us 1000000\. The nearest free start for this length is 5000000/);
      for (const reason of reasons) expect(new TextEncoder().encode(reason).byteLength).toBeLessThanOrEqual(512);
      expect(preview.pending()).toBeUndefined();
      expect(timeline.document().clips).toHaveLength(1);
      expect(await current().handlers.propose(title("Fits", { start_us: 5_000_000 }), call("fits"))).toEqual({ status: "previewed" });
    } finally { dispose(); }
  });

  it("counts only the cut in its revision, so playing, scrubbing and selecting keep a proposal current", async () => {
    const { timeline, preview, current, call, dispose } = await setup();
    try {
      timeline.newTitle("Existing");
      const read = current().handlers.revision();
      timeline.setPlayhead(1_500_000);
      timeline.setSelectedClipId(timeline.document().clips[0]!.id);
      timeline.setSelectedClipId(null);
      expect(current().handlers.revision()).toBe(read);
      // Staging is not an edit either: the host answers "stale" when the revision moves during a proposal.
      expect(await current().handlers.propose(title("Staged", { start_us: 6_000_000 }), call("one"))).toEqual({ status: "previewed" });
      expect(current().handlers.revision()).toBe(read);
      preview.complete(true);
      expect(current().handlers.revision()).not.toBe(read);
      const applied = current().handlers.revision();
      timeline.undo();
      expect(current().handlers.revision()).not.toBe(applied);
    } finally { dispose(); }
  });

  it("lets the playhead reach a title staged after the cut's end and returns it when the preview ends", async () => {
    const { timeline, preview, current, call, dispose } = await setup();
    try {
      timeline.newTitle("Existing");
      const end = timeline.duration();
      const inside = end + 2_000_000;
      timeline.setPlayhead(inside);
      expect(timeline.playhead()).toBe(end);
      const closing = title("Closing", { start_us: end, duration_us: 3_000_000 });
      expect(await current().handlers.propose(closing, call("one"))).toEqual({ status: "previewed" });
      // The viewer plays the staged cut: its scrubber, the ruler and playback may go into the staged title.
      timeline.setPlayhead(inside);
      expect(timeline.playhead()).toBe(inside);
      expect(timeline.duration()).toBe(end);
      preview.complete(false);
      expect(timeline.playhead()).toBe(end);
      expect(await current().handlers.propose(closing, call("two"))).toEqual({ status: "previewed" });
      timeline.setPlayhead(inside);
      preview.complete(true);
      // Applied, the title is part of the cut and the playhead stays where the person was looking.
      expect(timeline.playhead()).toBe(inside);
      expect(timeline.duration()).toBe(end + 3_000_000);
    } finally { dispose(); }
  });

  it("withdraws a preview when the person edits the cut or the host takes it back", async () => {
    const { timeline, preview, current, call, report, dispose } = await setup();
    try {
      await current().handlers.propose(title("Staged"), call("one"));
      timeline.newTitle("By hand");
      expect(preview.pending()).toBeUndefined();
      expect(current().finishPreview).toHaveBeenCalledWith("one");
      // The edit's own message comes first; the reason follows it, or the status bar would never show it.
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("Added a title on"));
      await Promise.resolve();
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("The cut changed"));
      expect(timeline.document().clips).toHaveLength(1);
      await current().handlers.propose(title("Again", { start_us: 6_000_000 }), call("two"));
      current().handlers.discardPreview("two");
      expect(preview.pending()).toBeUndefined();
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("withdrew"));
      // Discard is the person's decision and tells the host; the cut and its history stay as they were.
      await current().handlers.propose(title("Third", { start_us: 6_000_000 }), call("three"));
      const before = timeline.document();
      preview.complete(false);
      expect(current().finishPreview).toHaveBeenCalledWith("three");
      expect(timeline.document()).toBe(before);
    } finally { dispose(); }
  });

  it("lets a preview go with its cut when another cut opens, without a message of its own", async () => {
    const { timeline, preview, documents, current, call, report, dispose } = await setup();
    try {
      await current().handlers.propose(title("Staged"), call("one"));
      const first = current();
      // The real host discards the document's pending preview when the document closes.
      first.close.mockImplementation(() => first.handlers.discardPreview("one"));
      report.mockClear();
      timeline.openCut(emptyTimeline());
      await Promise.resolve();
      expect(first.close).toHaveBeenCalledTimes(1);
      expect(documents).toHaveLength(2);
      expect(preview.pending()).toBeUndefined();
      // New and Open report for themselves ("Opened ...: 3 media files are offline"); nothing here may replace that.
      expect(report).not.toHaveBeenCalled();
    } finally { dispose(); }
  });

  it("describes the cut in bounded pages of integers without media facts", async () => {
    const { timeline, raw, page, dispose } = await setup();
    try {
      // A file's clip beside the titles: the page may carry its name, never its size, fingerprint or anything like a path.
      const file: TimelineMedia = { id: "media-file", name: `take\u0007one ${"x".repeat(200)}.mp4`, size_bytes: 123_456_789, fingerprint: `sha256:${"ab".repeat(32)}`,
        duration_us: 9_000_000, width: 1920, height: 1080, has_video: true, has_audio: true };
      const withFile = addClip(emptyTimeline(), file, 1, 0);
      if (!withFile.ok) throw new Error(withFile.reason);
      timeline.openCut(withFile.document);
      for (let index = 0; index < 13; index++) timeline.newTitle(`Title ${index} ${"long ".repeat(30)}`);
      const first = await page(0);
      const clips = first.clips as Record<string, unknown>[];
      expect(clips).toHaveLength(12);
      expect(first.next).toBe(12);
      expect(first.tracks).toEqual([{ index: 0, kind: "video", name: "V2" }, { index: 1, kind: "video", name: "V1" }, { index: 2, kind: "audio", name: "A1" }, { index: 3, kind: "audio", name: "A2" }]);
      expect(Object.keys(clips[0]!).sort()).toEqual(["duration_us", "id", "in_us", "kind", "name", "out_us", "start_us", "track"]);
      for (const clip of clips) for (const key of ["start_us", "duration_us", "in_us", "out_us", "track"]) expect(Number.isSafeInteger(clip[key])).toBe(true);
      const fileClip = clips.find((clip) => clip.kind === "file")!;
      // A control character becomes a space, and the name stops at ninety characters.
      expect(fileClip.name).toBe(`take one ${"x".repeat(81)}`);
      const second = await page(12);
      expect(second.clips).toHaveLength(2);
      expect(second.next).toBeNull();
      const text = (await raw(0)) + (await raw(12));
      for (const secret of ["fingerprint", "size_bytes", "path", "123456789", "abababab", "\\u0007"]) expect(text).not.toContain(secret);
    } finally { dispose(); }
  });

  it("keeps a page within the contract's 12,000 characters whatever a cut file holds", async () => {
    const { timeline, raw, dispose } = await setup();
    try {
      for (let index = 0; index < 14; index++) timeline.newTitle(`Title ${index}`);
      // Ids of control characters, far longer than a project file may carry (64): each character costs six in JSON,
      // so twelve such clips would not fit one page.
      const odd = timeline.document();
      const ids = odd.clips.map((_, index) => "\u0001".repeat(198) + String(index).padStart(2, "0"));
      timeline.openCut({ ...odd, clips: odd.clips.map((clip, index) => ({ ...clip, id: ids[index]! })) });
      const seen: string[] = [];
      const sizes: number[] = [];
      let offset: number | null = 0;
      while (offset !== null) {
        const text = await raw(offset);
        expect(text.length).toBeLessThanOrEqual(12_000);
        const value = JSON.parse(text) as { clips: { id: string }[]; next: number | null };
        expect(value.clips.length).toBeGreaterThan(0);
        seen.push(...value.clips.map((clip) => clip.id));
        sizes.push(value.clips.length);
        offset = value.next;
      }
      // Fewer than twelve clips to the first page, none lost and none twice.
      expect(sizes[0]).toBeLessThan(12);
      expect(seen).toEqual(ids);
    } finally { dispose(); }
  });
});
