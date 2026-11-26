import { createRoot, createSignal } from "solid-js";
import { describe, expect, it, vi } from "vitest";
import { PREVIEW_LOCK, createAgentPreview, difference } from "../../src/agent/preview";
import { documentLabel } from "../../src/agent/text";
import { createTimelineState } from "../../src/app/timelineState";
import { emptyTimeline, type TimelineMedia } from "../../src/timeline/model";
import { addClip } from "../../src/timeline/operations";
import type { AppAgentDocument, BraneView } from "../../src/types/braneView";

type Handler = AppAgentDocument<{ offset: number }, { page: string }, unknown>;
const edits = (...list: unknown[]) => ({ edits: list });
const title = (text: string, start_ms = 0, extra: Record<string, unknown> = {}) => edits({ op: "add_title", text, start_ms, duration_ms: 2000, ...extra });
const teaser: TimelineMedia = { id: "media-teaser", name: "teaser.mp4", size_bytes: 1, fingerprint: "", duration_us: 16_033_333, width: 1920, height: 1080, has_video: true, has_audio: true };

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
  const page = async (offset = 0) => JSON.parse((await current().handlers.describe({ offset }, call())).page) as Record<string, unknown>;
  /** Opens the cut of the person's first request: one clip of sixteen seconds on V1. */
  const openTeaser = () => { const placed = addClip(emptyTimeline(), teaser, 1, 0); if (!placed.ok) throw new Error(placed.reason); made.timeline.openCut(placed.document); };
  return { ...made, documents, current, call, page, report, setLabel, openTeaser };
}

describe("the cut as the Agent's live document", () => {
  it("stages a list of edits, takes a revised list in its place and records one undo step on Apply", async () => {
    const { timeline, preview, current, call, page, report, openTeaser, dispose } = await setup();
    try {
      openTeaser();
      const original = timeline.document();
      const request = edits({ op: "split", track: "V1", every_ms: 4000 }, { op: "set_track", track: "A1", muted: true });
      expect(await current().handlers.propose(request, call("first"))).toEqual({ status: "previewed" });
      // The page still lists the cut as it is; the preview is described beside it with the request that made it.
      const read = await page();
      expect(read.clips).toHaveLength(1);
      expect(read.preview).toEqual({ pending: [expect.stringMatching(/^Split .teaser\.mp4. on V1 into 5 clips at 4\.00 s, 8\.00 s, 12\.00 s, 16\.00 s$/), "Mute A1"], edits: request.edits });
      expect(preview.pending()).toMatchObject({ id: "first" });
      expect(preview.pending()!.changed.size).toBe(5);
      expect([...preview.pending()!.tracks]).toEqual([2]);
      // The viewer and the timeline are given the staged cut; the cut itself has not moved.
      expect(preview.document()).toBe(preview.pending()!.staged);
      expect(preview.document().clips).toHaveLength(5);
      expect(timeline.document()).toBe(original);
      expect(report).toHaveBeenLastCalledWith(expect.stringMatching(/^Agent preview: 2 edits, starting with: Split .* Apply or Discard it at the top of the viewer\.$/));
      // A rejected revision keeps the earlier preview; an accepted one replaces it.
      expect((await current().handlers.propose(edits({ op: "split", track: "V9", every_ms: 4000 }), call("next", "first"))).status).toBe("invalid");
      expect(preview.pending()?.id).toBe("first");
      expect(await current().handlers.propose(edits({ op: "split", track: "V1", every_ms: 8000 }), call("next", "first"))).toEqual({ status: "previewed" });
      current().handlers.discardPreview("first");
      expect(preview.pending()).toMatchObject({ id: "next", lines: [expect.stringContaining("into 3 clips")] });
      expect(timeline.document()).toBe(original);
      preview.complete(true);
      expect(current().finishPreview).toHaveBeenCalledWith("next");
      expect(timeline.document().clips).toHaveLength(3);
      expect(timeline.document().tracks[2]!.muted).toBeUndefined();
      expect(preview.document()).toBe(timeline.document());
      expect(report).toHaveBeenLastCalledWith(expect.stringMatching(/^Applied the Agent.s edit: Split .* One Undo reverts it\.$/));
      await Promise.resolve();
      // Applying is not an edit against the preview: no withdrawal message follows it.
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("One Undo reverts it."));
      timeline.undo();
      expect(timeline.document()).toEqual(original);
    } finally { dispose(); }
  });

  it("applies several edits as one undo step and says how many", async () => {
    const { timeline, preview, current, call, report, openTeaser, dispose } = await setup();
    try {
      openTeaser();
      const original = timeline.document();
      await current().handlers.propose(edits({ op: "remove", track: "V1", from_ms: 4000, to_ms: 6000, close_gap: true }, { op: "add_title", text: "Launch", start_ms: 0, as: "launch" }, { op: "set_clip", clip: "launch", fade_in_ms: 500 }), call("one"));
      expect(preview.pending()).toMatchObject({ lines: [expect.stringContaining("closing the gap"), expect.stringContaining("Add the title"), expect.stringContaining("fade in 0.50 s")] });
      preview.complete(true);
      expect(report).toHaveBeenLastCalledWith(expect.stringMatching(/^Applied the Agent.s 3 edits\. One Undo reverts them all\.$/));
      expect(timeline.document().clips).toHaveLength(3);
      timeline.undo();
      expect(timeline.document()).toEqual(original);
      expect(timeline.historyState().canRedo).toBe(true);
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
      expect(documentLabel(`  ${"n".repeat(300)}${String.fromCharCode(7)} `)).toHaveLength(120);
      expect(documentLabel(String.fromCharCode(0x202e, 0))).toBe("Untitled cut");
      // The host's sharing review refuses a lone surrogate: a name cut inside an emoji, or a malformed one, stays well formed.
      const clapper = String.fromCodePoint(0x1f3ac);
      const replacement = String.fromCharCode(0xfffd);
      expect(documentLabel(`${"n".repeat(119)}${clapper}.cutroom.json`)).toBe(`${"n".repeat(119)}${replacement}`);
      expect(documentLabel(`take ${String.fromCharCode(0xdfac)} one`)).toBe(`take ${replacement} one`);
      expect(documentLabel(`${clapper} teaser`)).toBe(`${clapper} teaser`);
    } finally { dispose(); }
  });

  it("answers an unusable proposal with a correction, never an exception, and stages nothing", async () => {
    const { timeline, preview, current, call, report, openTeaser, dispose } = await setup();
    try {
      openTeaser();
      const before = timeline.document();
      const reply = await current().handlers.propose(edits({ op: "split", track: "V2", every_ms: 2000 }), call("attempt"));
      expect(reply).toEqual({ status: "invalid", reason: "Edit 1 (split): V2 has no clips to split." });
      // The person is told as well: otherwise nothing in the Studio says why no preview came.
      expect(report).toHaveBeenLastCalledWith("Not staged. The Agent was told: Edit 1 (split): V2 has no clips to split.");
      // The host treats a thrown handler as an unknown outcome and ends the attachment; a request that breaks the reader still gets a refusal.
      const hostile = new Proxy({}, { get() { throw new Error("boom"); } });
      expect(await current().handlers.propose(hostile, call("attempt"))).toEqual({ status: "invalid", reason: "Cutroom could not stage these edits. Describe the cut again and send a simpler list." });
      // Without the id of the pending preview a proposal is out of date.
      await current().handlers.propose(title("Staged"), call("one"));
      expect(await current().handlers.propose(title("Blind"), call("two"))).toEqual({ status: "invalid", reason: "Read the open cut again with describe before changing the preview." });
      expect(preview.pending()?.id).toBe("one");
      expect(timeline.document()).toBe(before);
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
      expect(await current().handlers.propose(title("Staged", 6000), call("one"))).toEqual({ status: "previewed" });
      expect(current().handlers.revision()).toBe(read);
      preview.complete(true);
      expect(current().handlers.revision()).not.toBe(read);
      const applied = current().handlers.revision();
      timeline.undo();
      expect(current().handlers.revision()).not.toBe(applied);
    } finally { dispose(); }
  });

  it("lets the playhead reach material staged after the cut's end and returns it when the preview ends", async () => {
    const { timeline, preview, current, call, dispose } = await setup();
    try {
      timeline.newTitle("Existing");
      const end = timeline.duration();
      const inside = end + 2_000_000;
      timeline.setPlayhead(inside);
      expect(timeline.playhead()).toBe(end);
      const closing = title("Closing", end / 1000, { duration_ms: 3000 });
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
      expect(timeline.duration()).toBeGreaterThan(end + 2_900_000);
    } finally { dispose(); }
  });

  it("holds the person's own edits while a preview waits, so a stray key cannot lose it", async () => {
    const { timeline, preview, current, call, report, openTeaser, dispose } = await setup();
    try {
      openTeaser();
      timeline.setPlayhead(5_000_000);
      expect(timeline.canSplit()).toBe(true);
      await current().handlers.propose(title("Staged"), call("one"));
      const before = timeline.document();
      expect(timeline.editLock()).toBe(PREVIEW_LOCK);
      expect(timeline.canSplit()).toBe(false);
      // Every way a person edits the cut: toolbar, keyboard, inspector, track heads, history.
      const attempts: (() => void)[] = [() => timeline.newTitle("By hand"), () => timeline.newShape(), () => timeline.split(), () => timeline.undo(), () => timeline.redo(), () => timeline.setTrackFlag(0, "muted", true),
        () => { timeline.setSelectedClipId(before.clips[0]!.id); timeline.remove(); }, () => timeline.editClip({ opacity_milli: 500 }, false), () => timeline.trimToPlayhead("end"), () => timeline.addClipEffect("blur"),
        () => timeline.previewEdit({ kind: "move", clipId: before.clips[0]!.id, start_us: 2_000_000, track: 1 })];
      for (const attempt of attempts) {
        report.mockClear();
        attempt();
        expect(report).toHaveBeenLastCalledWith(PREVIEW_LOCK, true);
        expect(timeline.document()).toBe(before);
      }
      expect(preview.pending()?.id).toBe("one");
      expect(current().finishPreview).not.toHaveBeenCalled();
      // Looking is free: the playhead and the selection are not edits.
      timeline.setPlayhead(1_000_000);
      expect(timeline.playhead()).toBe(1_000_000);
      // The person's decision ends the hold.
      preview.complete(false);
      expect(timeline.editLock()).toBeNull();
      timeline.newTitle("By hand");
      expect(timeline.document().clips).toHaveLength(2);
    } finally { dispose(); }
  });

  it("records an edit that is in flight when the preview arrives, so Apply still works and the history stays whole", async () => {
    const { timeline, preview, current, call, report, openTeaser, dispose } = await setup();
    try {
      openTeaser();
      const original = timeline.document();
      const id = original.clips[0]!.id;
      timeline.setSelectedClipId(id);
      // The person is dragging the opacity slider: every value on the way is a transient edit, not yet a history entry.
      timeline.editClip({ opacity_milli: 700 }, true);
      timeline.editClip({ opacity_milli: 500 }, true);
      expect(await current().handlers.propose(title("Staged"), call("one"))).toEqual({ status: "previewed" });
      // The slider's release arrives while the cut is held, and is refused; the value it had when the hold began stands.
      timeline.editClip({ opacity_milli: 300 }, false);
      expect(report).toHaveBeenLastCalledWith(PREVIEW_LOCK, true);
      expect(timeline.document().clips[0]!.opacity_milli).toBe(500);
      preview.complete(true);
      expect(report).toHaveBeenLastCalledWith(expect.stringMatching(/^Applied the Agent.s edit: Add the title/));
      expect(current().finishPreview).toHaveBeenCalledWith("one");
      expect(timeline.document().clips).toHaveLength(2);
      expect(timeline.document().clips[0]!.opacity_milli).toBe(500);
      // Two steps back: the Agent's edit, then the slider's.
      timeline.undo();
      expect(timeline.document().clips.map((clip) => clip.opacity_milli)).toEqual([500]);
      timeline.undo();
      expect(timeline.document()).toBe(original);
      // A later edit and its Undo behave as ever.
      timeline.newTitle("Later");
      timeline.setSelectedClipId(id);
      timeline.editClip({ opacity_milli: 900 }, false);
      timeline.undo();
      expect(timeline.document().clips).toHaveLength(2);
      expect(timeline.document().clips[0]!.opacity_milli).toBe(1000);
      // Apply needs the very cut the preview was staged on, and never happens in the middle of a drag.
      const now = timeline.document();
      expect(timeline.acceptPreview(original, now)).toBe(false);
      timeline.setSelectedClipId(id);
      timeline.editClip({ opacity_milli: 400 }, true);
      expect(timeline.acceptPreview(timeline.document(), original)).toBe(false);
      expect(timeline.document().clips[0]!.opacity_milli).toBe(400);
    } finally { dispose(); }
  });

  it("withdraws a preview when the host changes the cut under it or takes the preview back", async () => {
    const { timeline, preview, current, call, report, dispose } = await setup();
    try {
      await current().handlers.propose(title("Staged"), call("one"));
      // The project the cut follows changes its frame: that is the host's doing and is never held back.
      timeline.applySettings({ width: 1280, height: 720 });
      expect(timeline.document().settings.width).toBe(1280);
      expect(preview.pending()).toBeUndefined();
      expect(current().finishPreview).toHaveBeenCalledWith("one");
      expect(timeline.editLock()).toBeNull();
      await Promise.resolve();
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("The cut changed"));
      expect(timeline.document().clips).toHaveLength(0);
      await current().handlers.propose(title("Again", 6000), call("two"));
      current().handlers.discardPreview("two");
      expect(preview.pending()).toBeUndefined();
      expect(report).toHaveBeenLastCalledWith(expect.stringContaining("withdrew"));
      // Discard is the person's decision and tells the host; the cut and its history stay as they were.
      await current().handlers.propose(title("Third", 6000), call("three"));
      const before = timeline.document();
      preview.complete(false);
      expect(current().finishPreview).toHaveBeenCalledWith("three");
      expect(timeline.document()).toBe(before);
      expect(report).toHaveBeenLastCalledWith(expect.stringMatching(/^Discarded the Agent.s preview; the cut is unchanged\.$/));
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
      // New and Open are the person's way out of a cut and are never held back.
      timeline.openCut(emptyTimeline());
      await Promise.resolve();
      expect(first.close).toHaveBeenCalledTimes(1);
      expect(documents).toHaveLength(2);
      expect(preview.pending()).toBeUndefined();
      expect(timeline.editLock()).toBeNull();
      // New and Open report for themselves ("Opened ...: 3 media files are offline"); nothing here may replace that.
      expect(report).not.toHaveBeenCalled();
    } finally { dispose(); }
  });

  it("marks what a preview changes: new and altered clips, restyled titles, track switches and removals", async () => {
    const { timeline, preview, current, call, openTeaser, dispose } = await setup();
    try {
      openTeaser();
      timeline.newTitle("Card");
      const [picture, card] = timeline.document().clips;
      await current().handlers.propose(edits({ op: "set_title", clip: card!.id, color: "#ff0000" }, { op: "set_track", track: "V1", locked: true }), call("one"));
      // A title's colour lives in its media entry, yet its clip is the one the person sees change.
      expect([...preview.pending()!.changed]).toEqual([card!.id]);
      expect([...preview.pending()!.tracks]).toEqual([1]);
      preview.complete(false);
      // A removal shows as absence on the timeline; the line in the bar is what names it.
      await current().handlers.propose(edits({ op: "remove", clip: picture!.id }), call("two"));
      expect(preview.pending()!.changed.size).toBe(0);
      expect(preview.pending()!.lines).toEqual([expect.stringMatching(/^Remove .teaser\.mp4. on V1/)]);
      const same = timeline.document();
      expect(difference(same, same)).toEqual({ changed: new Set(), tracks: new Set() });
    } finally { dispose(); }
  });
});
