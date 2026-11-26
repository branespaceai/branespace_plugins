import { describe, expect, it } from "vitest";
import { stageEdits } from "../../src/agent/edits";
import { MAX_EDITS } from "../../src/agent/fields";
import { clipDuration, clipEnd, clipsOnTrack, emptyTimeline, toFrameGrid, validateTimeline, type TimelineDocument, type TimelineMedia } from "../../src/timeline/model";
import { addClip, addTitle, setAnimated, setTrackFlags } from "../../src/timeline/operations";
import { DEFAULT_TITLE } from "../../src/timeline/effects";
import { storedProblem } from "../../src/timeline/storage";

const V2 = 0, V1 = 1, A1 = 2;
const file = (id: string, seconds: number, extra: Partial<TimelineMedia> = {}): TimelineMedia =>
  ({ id, name: `${id}.mp4`, size_bytes: 1, fingerprint: "", duration_us: Math.round(seconds * 1_000_000), width: 1920, height: 1080, has_video: true, has_audio: true, ...extra });
/** Freezes a cut all the way down, so an edit that touched the open cut instead of a copy would throw. */
function frozen<T>(value: T): T {
  if (typeof value === "object" && value !== null && !Object.isFrozen(value)) { Object.freeze(value); for (const item of Object.values(value)) frozen(item); }
  return value;
}
function place(doc: TimelineDocument, media: TimelineMedia, track: number, start_us: number): TimelineDocument {
  const result = addClip(doc, media, track, start_us);
  if (!result.ok) throw new Error(result.reason);
  return result.document;
}
/** The cut of the person's first request: one 16-second clip and a frame on the first video track. */
const teaser = () => frozen(place(emptyTimeline(), file("teaser", 16.033333), V1, 0));
const grid = (doc: TimelineDocument, seconds: number) => toFrameGrid(Math.round(seconds * 1_000_000), doc.settings);
const stage = (doc: TimelineDocument, ...edits: unknown[]) => stageEdits(doc, { edits });
function staged(doc: TimelineDocument, ...edits: unknown[]) {
  const outcome = stage(doc, ...edits);
  if (!outcome.ok) throw new Error(outcome.reason);
  expect(validateTimeline(outcome.staged)).toBeNull();
  expect(storedProblem(outcome.staged)).toBeNull();
  expect(outcome.lines).toHaveLength(edits.length);
  return outcome;
}
function refused(doc: TimelineDocument, ...edits: unknown[]): string {
  const outcome = stage(doc, ...edits);
  if (outcome.ok) throw new Error(`Staged: ${outcome.lines.join("; ")}`);
  expect(new TextEncoder().encode(outcome.reason).byteLength).toBeLessThanOrEqual(512);
  expect(outcome.reason.length).toBeGreaterThan(0);
  return outcome.reason;
}
const only = (doc: TimelineDocument) => doc.clips[0]!;

describe("cutting and arranging", () => {
  it("splits the first video track every two seconds, the request that could not be honoured before", () => {
    const base = teaser();
    const { staged: next, lines } = staged(base, { op: "split", track: "V1", every_ms: 2000 });
    const pieces = clipsOnTrack(next, V1);
    expect(pieces).toHaveLength(9);
    expect(pieces.map((clip) => clip.start_us)).toEqual([0, 2, 4, 6, 8, 10, 12, 14, 16].map((second) => grid(base, second)));
    // The pieces carry on from one another on the timeline and in the source, and together they are the clip.
    pieces.slice(1).forEach((clip, index) => { expect(clip.start_us).toBe(clipEnd(pieces[index]!)); expect(clip.in_us).toBe(pieces[index]!.out_us); });
    expect(clipEnd(pieces[8]!)).toBe(clipEnd(only(base)));
    expect(new Set(pieces.map((clip) => clip.id)).size).toBe(9);
    expect(lines[0]).toMatch(/^Split .teaser\.mp4. on V1 into 9 clips at 2\.00 s, 4\.00 s, 6\.00 s, 8\.00 s, 10\.00 s, 12\.00 s and 2 more$/);
    // The open cut is untouched: the edits ran on a copy.
    expect(base.clips).toHaveLength(1);
    // Track names are matched as people type them.
    expect(staged(base, { op: "split", track: " v1 ", every_ms: 2000 }).staged.clips).toHaveLength(9);
  });

  it("cuts a clip at given times and lets later edits address the pieces by name", () => {
    const base = teaser();
    const id = only(base).id;
    const { staged: next, lines } = staged(base, { op: "split", clip: id, at_ms: [6000, 4000, 4000], as: "part" }, { op: "remove", clip: "part2", close_gap: true }, { op: "set_clip", clip: "part3", fade_in_ms: 500 });
    const pieces = clipsOnTrack(next, V1);
    expect(pieces.map((clip) => [clip.start_us, clipEnd(clip)])).toEqual([[0, grid(base, 4)], [grid(base, 4), clipEnd(only(base)) - (grid(base, 6) - grid(base, 4))]]);
    expect(pieces[0]!.id).toBe(id);
    expect(pieces[1]!.fade_in_us).toBe(500_000);
    expect(lines[1]).toMatch(/^Remove .teaser\.mp4. on V1 \(4\.00 s to 6\.00 s\), closing the gap$/);
    // Counted from the clip's own start, not from the timeline's.
    const late = frozen(place(emptyTimeline(), file("late", 5), V1, 3_000_000));
    expect(clipsOnTrack(staged(late, { op: "split", clip: only(late).id, every_ms: 2000 }).staged, V1).map((clip) => clip.start_us)).toEqual([3, 5, 7].map((second) => grid(late, second)));
    // On a track the count starts at the timeline's zero, and every clip the times fall in is cut.
    const two = frozen(place(late, file("early", 2.5), V1, 0));
    const both = staged(two, { op: "split", track: "V1", every_ms: 2000 });
    expect(clipsOnTrack(both.staged, V1).map((clip) => clip.start_us)).toEqual([0, 2, 3, 4, 6].map((second) => grid(two, second)));
    expect(both.lines[0]).toMatch(/^Split 2 clips on V1 into 5 at 2\.00 s, 4\.00 s, 6\.00 s$/);
  });

  it("answers a split it cannot make with what to send instead", () => {
    const base = teaser();
    const id = only(base).id;
    expect(refused(base, { op: "split", clip: id, at_ms: [20_000] })).toMatch(/Edit 1 \(split\): 20000 ms is outside this clip, which runs from 0 ms to 16033 ms\./);
    expect(refused(base, { op: "split", clip: id, at_ms: [0] })).toContain("the clip's own edges");
    expect(refused(base, { op: "split", clip: id, every_ms: 20 })).toContain("at least one frame, 34 ms");
    // The number the correction gives is one that passes.
    const brief = frozen(place(emptyTimeline(), file("brief", 1), V1, 0));
    expect(staged(brief, { op: "split", clip: only(brief).id, every_ms: 34 }).staged.clips).toHaveLength(29);
    expect(refused(base, { op: "split", track: "V2", every_ms: 2000 })).toContain("V2 has no clips to split");
    // Times on a clip's edges cut nothing; a time where no clip is means the Agent has the cut wrong.
    expect(refused(base, { op: "split", track: "V1", at_ms: [16_033, 0] })).toContain("a cut needs a frame of the clip on each side");
    expect(refused(base, { op: "split", track: "V1", at_ms: [2000, 30_000] })).toContain("no clip on V1 is at 30000 ms; cut times must fall inside a clip");
    expect(refused(base, { op: "split", clip: id, every_ms: 40 })).toContain("that makes more clips than a cut holds (256 at most). Use fewer cuts.");
    expect(refused(base, { op: "split", clip: id, track: "V1", every_ms: 2000 })).toContain("give clip or track, one of the two");
    expect(refused(base, { op: "split", clip: id })).toContain("give at_ms or every_ms, one of the two");
    expect(refused(base, { op: "split", track: "V1", every_ms: 2000, as: "part" })).toContain("as names the pieces of one clip");
    expect(refused(base, { op: "split", track: "V3", every_ms: 2000 })).toMatch(/there is no track .V3.\. Tracks: V2, V1, A1, A2\./);
    expect(refused(base, { op: "split", clip: "clip-nowhere", every_ms: 2000 })).toMatch(/there is no clip .clip-nowhere.\. Use a clip id exactly as describe lists it\./);
  });

  it("trims a clip's edges and says how far they can go", () => {
    const base = teaser();
    const id = only(base).id;
    const shorter = only(staged(base, { op: "trim", clip: id, start_ms: 2000, end_ms: 10_000 }).staged);
    expect([shorter.start_us, clipEnd(shorter), shorter.in_us]).toEqual([grid(base, 2), grid(base, 10), grid(base, 2)]);
    expect(clipDuration(only(staged(base, { op: "trim", clip: id, duration_ms: 5000 }).staged))).toBe(grid(base, 5));
    expect(staged(base, { op: "trim", clip: id, end_ms: 8000 }).lines[0]).toMatch(/^Trim .teaser\.mp4. on V1 to run from 0\.00 s to 8\.00 s$/);
    expect(refused(base, { op: "trim", clip: id, end_ms: 20_000 })).toMatch(/this clip can end at 16033 ms at the latest: its media ends there\./);
    expect(refused(base, { op: "trim", clip: id, end_ms: 8000, duration_ms: 8000 })).toContain("give end_ms or duration_ms, not both");
    expect(refused(base, { op: "trim", clip: id })).toContain("give start_ms, end_ms or duration_ms");
    expect(refused(base, { op: "trim", clip: id, start_ms: 17_000 })).toContain("start_ms must be at least one frame before the clip's end at 16033 ms");
    expect(refused(base, { op: "trim", clip: id, end_ms: 10 })).toContain("the clip must keep at least one frame after its start at 0 ms");
    // No cut and no trim leaves a sliver shorter than a frame: 16033 ms is 160 microseconds short of this clip's end.
    expect(refused(base, { op: "split", clip: id, at_ms: [16_033] })).toContain("the clip's own edges");
    expect(refused(base, { op: "trim", clip: id, start_ms: 16_033 })).toContain("at least one frame before the clip's end");
    // A clip trimmed at its head cannot be pulled out further than its media goes; a neighbour stops it too.
    const trimmed = frozen(staged(base, { op: "trim", clip: id, start_ms: 4000 }, { op: "move", clip: id, start_ms: 6000 }).staged);
    expect(refused(trimmed, { op: "trim", clip: id, start_ms: 0 })).toMatch(/can start at 2000 ms at the earliest: its media begins there\./);
    const crowded = frozen(place(trimmed, file("before", 3), V1, 0));
    expect(refused(crowded, { op: "trim", clip: id, start_ms: 1000 })).toMatch(/can start at 3000 ms at the earliest: the clip before it ends there\./);
    expect(refused(crowded, { op: "trim", clip: crowded.clips[1]!.id, end_ms: 9000 })).toMatch(/can end at 3000 ms at the latest: its media ends there\./);
    const next = frozen(place(emptyTimeline(), file("long", 30), V1, 0));
    const pair = frozen(place(staged(next, { op: "trim", clip: only(next).id, end_ms: 4000 }).staged, file("after", 3), V1, 6_000_000));
    expect(refused(pair, { op: "trim", clip: pair.clips[0]!.id, end_ms: 9000 })).toMatch(/can end at 6000 ms at the latest: the next clip starts there\./);
  });

  it("moves a clip and never lets the timeline relocate it silently", () => {
    const base = frozen(place(teaser(), file("second", 4), V2, 0));
    const [first, second] = base.clips as [TimelineDocument["clips"][number], TimelineDocument["clips"][number]];
    const moved = staged(base, { op: "move", clip: second.id, track: "V1", start_ms: 20_000 });
    expect(moved.staged.clips.find((clip) => clip.id === second.id)).toMatchObject({ track: V1, start_us: grid(base, 20) });
    expect(moved.lines[0]).toMatch(/^Move .second\.mp4. on V2 to V1 at 20\.00 s$/);
    expect(refused(base, { op: "move", clip: second.id, track: "V1" })).toMatch(/V1 is occupied at 0 ms for this clip's 4000 ms\. The nearest free start is 16033 ms; use it, another start or another track\./);
    expect(refused(base, { op: "move", clip: first.id, track: "A1" })).toMatch(/this clip stays on a video track: V2, V1\./);
    expect(refused(base, { op: "move", clip: first.id })).toContain("give start_ms, track or both");
  });

  it("cuts a time range out of a track, with or without closing the gap", () => {
    const base = frozen(place(teaser(), file("tail", 4), V1, 20_000_000));
    const lifted = staged(base, { op: "remove", track: "V1", from_ms: 4000, to_ms: 6000 });
    expect(clipsOnTrack(lifted.staged, V1).map((clip) => [clip.start_us, clipEnd(clip)])).toEqual([[0, grid(base, 4)], [grid(base, 6), clipEnd(only(base))], [grid(base, 20), grid(base, 20) + 4_000_000]]);
    expect(lifted.lines[0]).toBe("Cut 4.00 s to 6.00 s out of V1");
    const closed = staged(base, { op: "remove", track: "V1", from_ms: 4000, to_ms: 6000, close_gap: true });
    const gap = grid(base, 6) - grid(base, 4);
    expect(clipsOnTrack(closed.staged, V1).map((clip) => clip.start_us)).toEqual([0, grid(base, 4), grid(base, 20) - gap]);
    expect(closed.lines[0]).toBe("Cut 4.00 s to 6.00 s out of V1, closing the gap");
    // A range that swallows a whole clip and reaches into the next one.
    const wide = staged(base, { op: "remove", track: "V1", from_ms: 10_000, to_ms: 22_000 });
    expect(clipsOnTrack(wide.staged, V1).map((clip) => [clip.start_us, clipEnd(clip)])).toEqual([[0, grid(base, 10)], [grid(base, 22), grid(base, 20) + 4_000_000]]);
    expect(refused(base, { op: "remove", track: "V1", from_ms: 17_000, to_ms: 19_000 })).toContain("nothing on V1 lies between 17000 ms and 19000 ms");
    expect(refused(base, { op: "remove", track: "V1", from_ms: 6000, to_ms: 4000 })).toContain("to_ms must be after from_ms");
    expect(refused(base, { op: "remove", track: "V1" })).toContain("track needs from_ms and to_ms");
    expect(refused(base, { op: "remove", clip: only(base).id, from_ms: 0, to_ms: 10 })).toContain("from_ms and to_ms go with track, not with clip");
    expect(refused(base, { op: "remove" })).toContain("give clip, or track with from_ms and to_ms");
  });
});

describe("clip edges between frames", () => {
  // Media is rarely a whole number of frames long, and a clip added after another starts where that one ends. So most
  // edges in a real cut lie between frames, while the page shows them rounded to a millisecond and an edit snaps to a
  // frame. These are the cases an independent review broke the first engine with.
  const second = file("second", 4), third = file("third", 3);
  /** teaser 0 to 16033.333 ms, then second to 20033.333 and third to 23033.333, each starting where the last one ends. */
  function appended(...media: TimelineMedia[]): TimelineDocument {
    let doc = emptyTimeline();
    for (const item of media) doc = place(doc, item, V1, doc.clips.reduce((latest, clip) => Math.max(latest, clipEnd(clip)), 0));
    return frozen(doc);
  }
  const three = () => appended(file("teaser", 16.033333), second, third);
  const spans = (doc: TimelineDocument) => clipsOnTrack(doc, V1).map((clip) => [clip.start_us, clipEnd(clip)]);
  /**
   * The render samples the cut at whole frames. A clip dropped after another starts on the first frame after it, so the
   * gap between them, under a frame, holds no frame. A gap under a frame that does hold one is a dropped frame.
   */
  function droppedFrames(doc: TimelineDocument): number[] {
    const frame = Math.round((1_000_000 * doc.settings.fps_den) / doc.settings.fps_num);
    const clips = clipsOnTrack(doc, V1);
    return clips.slice(1).flatMap((clip, index) => {
      const end = clipEnd(clips[index]!);
      const sample = Math.ceil(end / frame) * frame;
      return clip.start_us - end < frame && sample < clip.start_us ? [sample] : [];
    });
  }
  const soundJoins = (doc: TimelineDocument, label = "") => expect(droppedFrames(doc), label).toEqual([]);

  it("closes a gap so that what follows a range starts exactly where what precedes it ends", () => {
    const base = three();
    expect(spans(base)).toEqual([[0, 16_033_333], [16_033_333, 20_033_333], [20_033_333, 23_033_333]]);
    // The range ends on the first clip's end as the page shows it (16033 ms): that edge, not the frame before it.
    const tail = staged(base, { op: "remove", track: "V1", from_ms: 10_000, to_ms: 16_033, close_gap: true }).staged;
    expect(spans(tail)).toEqual([[0, grid(base, 10)], [grid(base, 10), grid(base, 10) + 4_000_000], [grid(base, 10) + 4_000_000, grid(base, 10) + 7_000_000]]);
    // The first two seconds of the second clip: the first clip stays whole and the rest meets it.
    const head = staged(base, { op: "remove", track: "V1", from_ms: 16_033, to_ms: 18_033, close_gap: true }).staged;
    expect(spans(head).slice(0, 2)).toEqual([[0, 16_033_333], [16_033_333, 16_033_333 + 4_000_000 - (clipsOnTrack(head, V1)[1]!.in_us)]]);
    soundJoins(head);
    // A whole clip named by its two edges goes entirely, and the third clip takes its place.
    const middle = staged(base, { op: "remove", track: "V1", from_ms: 16_033, to_ms: 20_033, close_gap: true }).staged;
    expect(spans(middle)).toEqual([[0, 16_033_333], [16_033_333, 19_033_333]]);
    // Without closing, nothing else moves.
    expect(spans(staged(base, { op: "remove", track: "V1", from_ms: 16_033, to_ms: 20_033 }).staged)).toEqual([[0, 16_033_333], [20_033_333, 23_033_333]]);
    // A clip removed by its id: what follows takes its place, up against what came before it.
    expect(spans(staged(base, { op: "remove", clip: base.clips[1]!.id, close_gap: true }).staged)).toEqual([[0, 16_033_333], [16_033_333, 19_033_333]]);
    // Clips dropped one after another by hand start on the next whole frame, a little after the clip before. Taking
    // one out moves the rest by a length that is not whole frames; they close up instead of letting a frame fall between.
    let dropped = emptyTimeline({ fps_num: 24 });
    for (const [name, length] of [["a", 9.896384], ["b", 4.412416], ["c", 7.483776], ["d", 3.1]] as const) dropped = place(dropped, file(name, length), V1, Math.ceil(dropped.clips.reduce((latest, clip) => Math.max(latest, clipEnd(clip)), 0) / 41_667) * 41_667);
    const gaps = (doc: TimelineDocument) => spans(doc).slice(1).map(([start], index) => start! - spans(doc)[index]![1]!);
    expect(gaps(dropped).every((gap) => gap > 0 && gap < 41_667)).toBe(true);
    soundJoins(frozen(dropped));
    const closed = staged(dropped, { op: "remove", clip: dropped.clips[1]!.id, close_gap: true }).staged;
    soundJoins(closed);
    expect(gaps(closed)).toEqual([0, 0]);
  });

  it("keeps the order, leaves no gap under a frame and no overlap, whatever the frame rate and the edges", () => {
    let seed = 20261126;
    const random = (limit: number) => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % limit; };
    for (const [fps_num, fps_den] of [[24, 1], [24000, 1001], [25, 1], [30, 1], [60, 1]] as const) {
      for (let round = 0; round < 120; round++) {
        let doc = emptyTimeline({ fps_num, fps_den });
        const count = 2 + random(3);
        for (let index = 0; index < count; index++) doc = place(doc, file(`m${index}`, (2_000_000 + random(9_000_000)) / 1_000_000), V1, doc.clips.reduce((latest, clip) => Math.max(latest, clipEnd(clip)), 0));
        const base = frozen(doc);
        // Ends of the range as the Agent would send them: clip edges as the page shows them, or any millisecond.
        const edges = clipsOnTrack(base, V1).flatMap((clip) => [Math.round(clip.start_us / 1000), Math.round(clipEnd(clip) / 1000)]);
        const pick = () => random(3) === 0 ? random(edges[edges.length - 1]! + 500) : edges[random(edges.length)]!;
        const [from_ms, to_ms] = [pick(), pick()].sort((left, right) => left - right) as [number, number];
        if (to_ms <= from_ms) continue;
        const outcome = stage(base, { op: "remove", track: "V1", from_ms, to_ms, close_gap: true });
        const label = `${fps_num}/${fps_den} round ${round}: ${from_ms}..${to_ms}`;
        soundJoins(base, label);
        if (!outcome.ok) { expect(outcome.reason, label).toMatch(/nothing on V1 lies between|at least one frame after from_ms/); continue; }
        expect(validateTimeline(outcome.staged), label).toBeNull();
        soundJoins(outcome.staged, label);
        // What was kept keeps its order, and the track is shorter by what went.
        const kept = clipsOnTrack(outcome.staged, V1).map((clip) => clip.media_id);
        expect([...kept].sort(), label).toEqual(kept);
        expect(clipEnd(clipsOnTrack(outcome.staged, V1).at(-1) ?? { start_us: 0, in_us: 0, out_us: 0 } as never), label).toBeLessThan(clipEnd(clipsOnTrack(base, V1).at(-1)!));
      }
    }
  });

  it("leaves an edge where it is when the edge is sent back as the page shows it", () => {
    const base = three();
    const [first, next] = base.clips as [TimelineDocument["clips"][number], TimelineDocument["clips"][number]];
    // The end restated from the page with a new start: the end stays on the second clip's start, with no frame lost between them.
    const trimmed = staged(base, { op: "trim", clip: first.id, start_ms: 2000, end_ms: 16_033 }).staged;
    expect(spans(trimmed)[0]).toEqual([grid(base, 2), 16_033_333]);
    // A clip's own start among the cut times is passed over, not called outside the clip.
    expect(clipsOnTrack(staged(base, { op: "split", clip: next.id, at_ms: [16_033, 18_000] }).staged, V1).map((clip) => clip.start_us)).toEqual([0, 16_033_333, grid(base, 18), 20_033_333]);
    // Trimming to a neighbour's edge meets the neighbour exactly, by hand or through the Agent.
    const shortened = frozen(staged(base, { op: "trim", clip: first.id, end_ms: 9000 }).staged);
    expect(spans(staged(shortened, { op: "trim", clip: first.id, end_ms: 16_033 }).staged)[0]).toEqual([0, 16_033_333]);
    // Moving a clip to start where another ends does the same.
    const moved = staged(base, { op: "remove", clip: next.id }, { op: "move", clip: base.clips[2]!.id, start_ms: 16_033 }).staged;
    expect(spans(moved)).toEqual([[0, 16_033_333], [16_033_333, 19_033_333]]);
    // A length equal to the one shown keeps the end; a length under a frame is refused rather than left as a sliver.
    expect(spans(staged(base, { op: "trim", clip: next.id, duration_ms: 4000 }, { op: "set_track", track: "A1", muted: true }).staged)[1]).toEqual([16_033_333, 20_033_333]);
    const short = stage(base, { op: "trim", clip: next.id, duration_ms: 33 });
    if (short.ok) expect(clipDuration(clipsOnTrack(short.staged, V1)[1]!)).toBeGreaterThanOrEqual(33_333);
    // A start past the present end is possible once the end has moved out: the order of the two is not the Agent's worry.
    const card = addTitle(emptyTimeline(), { ...DEFAULT_TITLE, text: "Card" }, V2, 0, 5_000_000);
    if (!card.ok) throw new Error(card.reason);
    const late = only(staged(frozen(card.document), { op: "trim", clip: card.clipId, start_ms: 6000, end_ms: 9000 }).staged);
    expect([late.start_us, clipEnd(late)]).toEqual([grid(base, 6), grid(base, 9)]);
  });

  it("places a title right after another on the same track without naming it", () => {
    const base = teaser();
    const { staged: next } = staged(base, { op: "add_title", text: "One", start_ms: 0 }, { op: "add_title", text: "Two", start_ms: 5000 });
    const [one, two] = [next.clips[1]!, next.clips[2]!];
    expect([one.track, two.track]).toEqual([V2, V2]);
    expect(two.start_us).toBe(clipEnd(one));
    // After a title made by hand, whose five seconds end between frames, the next one still follows on that track.
    const hand = addTitle(base, { ...DEFAULT_TITLE, text: "By hand" }, V2, 0);
    if (!hand.ok) throw new Error(hand.reason);
    const after = staged(frozen(hand.document), { op: "add_title", text: "Next", start_ms: 5000 }).staged.clips[2]!;
    expect([after.track, after.start_us]).toEqual([V2, 5_000_000]);
  });

  it("accepts a fade or a transition as long as the clip the page shows", () => {
    const base = teaser();
    const cut = { op: "split", clip: only(base).id, every_ms: 2000, as: "p" };
    // The second piece is 1,999,980 microseconds; the page shows it as 2000 ms long.
    const both = staged(base, cut, { op: "set_clip", clip: "p2", fade_in_ms: 1000, fade_out_ms: 1000 }).staged.clips[1]!;
    expect(both.fade_in_us + both.fade_out_us).toBe(clipDuration(both));
    expect(staged(base, cut, { op: "set_clip", clip: "p2", fade_in_ms: 2000 }).staged.clips[1]!.fade_in_us).toBe(1_999_980);
    expect(staged(base, cut, { op: "set_clip", clip: "p2", transition: "cross_dissolve", transition_ms: 2000 }).staged.clips[1]!.transition_in).toEqual({ type: "cross_dissolve", duration_us: 1_999_980 });
    expect(refused(base, cut, { op: "set_clip", clip: "p2", fade_in_ms: 2001 })).toContain("together may be at most 2000");
    expect(refused(base, cut, { op: "set_clip", clip: "p2", transition: "wipe_left", transition_ms: 2001 })).toContain("transition_ms may be at most 2000");
  });

  it("cuts and trims a clip that carries fades without leaving a fade longer than its piece", () => {
    const base = teaser();
    const id = only(base).id;
    const dressed = frozen(staged(base, { op: "set_clip", clip: id, fade_in_ms: 1000, fade_out_ms: 1000, transition: "cross_dissolve", transition_ms: 1000 }).staged);
    // The last piece is one frame long. A cut makes no new fade: the fade in and the dissolve stay with the first
    // piece, the fade out with the last, fitted to its length.
    const pieces = clipsOnTrack(staged(dressed, { op: "split", track: "V1", every_ms: 2000 }).staged, V1);
    expect(pieces).toHaveLength(9);
    expect(pieces.map((clip) => [clip.fade_in_us, clip.fade_out_us, clip.transition_in?.duration_us ?? 0])).toEqual([[1_000_000, 0, 1_000_000], ...Array.from({ length: 7 }, () => [0, 0, 0]), [0, clipDuration(pieces[8]!), 0]]);
    // Fades and a trim in one list: the fade follows the clip down.
    const short = only(staged(base, { op: "set_clip", clip: id, fade_out_ms: 3000 }, { op: "trim", clip: id, end_ms: 2000 }).staged);
    expect([clipDuration(short), short.fade_out_us]).toEqual([grid(base, 2), grid(base, 2)]);
    const wiped = staged(base, { op: "set_clip", clip: id, transition: "wipe_left", transition_ms: 3000 }, { op: "split", clip: id, at_ms: [2000] }).staged;
    expect(clipsOnTrack(wiped, V1).map((clip) => clip.transition_in?.duration_us ?? 0)).toEqual([grid(base, 2), 0]);
  });
});

describe("titles, shapes and how a clip looks", () => {
  it("adds a title above the picture, styled and faded in one edit", () => {
    const base = teaser();
    const { staged: next, lines } = staged(base, { op: "add_title", text: "Launch day", start_ms: 2000, duration_ms: 3000, color: "#FFCC00", font_px: 120, position_pct: 85, align: "left", weight: "normal", background: "none", fade_in_ms: 500, opacity_pct: 90 });
    const clip = next.clips[1]!;
    const media = next.media.find((item) => item.id === clip.media_id)!;
    // No track named: the topmost video track that is free for the span.
    expect(clip).toMatchObject({ track: V2, start_us: grid(base, 2), fade_in_us: 500_000, opacity_milli: 900 });
    expect(clipDuration(clip)).toBe(grid(base, 3));
    expect(media.title).toEqual({ ...DEFAULT_TITLE, text: "Launch day", color: "#ffcc00", font_px: 120, y_milli: 850, align: "left", weight: "normal", background: null });
    expect(lines[0]).toMatch(/^Add the title .Launch day. on V2 at 2\.00 s for 3\.00 s: 120 px, colour #ffcc00, no background, aligned left, 85 % from the top, normal weight, opacity 90 %, fade in 0\.50 s$/);
    // Without a length a title lasts five seconds, to the frame.
    expect(clipDuration(staged(base, { op: "add_title", text: "Plain", start_ms: 0 }).staged.clips[1]!)).toBe(grid(base, 5));
    // A name set with as serves later edits of the same list.
    const chained = staged(base, { op: "add_title", text: "Opening", start_ms: 0, as: "opening" }, { op: "set_title", clip: "opening", text: "Closing", background: "#000000" }, { op: "move", clip: "opening", start_ms: 10_000 });
    expect(chained.staged.media[1]!.title).toMatchObject({ text: "Closing", background: "#000000" });
    expect(chained.staged.clips[1]!.start_us).toBe(grid(base, 10));
    expect(chained.lines[1]).toMatch(/^Change the title .Opening. on V2: text .Closing., background #000000$/);
  });

  it("changes the one title or shape an edit names, though a cut made its pieces share their text and look", () => {
    const made = addTitle(emptyTimeline(), { ...DEFAULT_TITLE, text: "Opening" }, V2, 0, 4_000_000);
    if (!made.ok) throw new Error(made.reason);
    const base = frozen(made.document);
    const { staged: next, lines } = staged(base, { op: "split", clip: made.clipId, at_ms: [2000], as: "half" }, { op: "set_title", clip: "half2", text: "Second half", color: "#ff0000" });
    const texts = next.clips.map((clip) => next.media.find((item) => item.id === clip.media_id)!.title);
    expect(texts.map((title) => [title!.text, title!.color])).toEqual([["Opening", "#ffffff"], ["Second half", "#ff0000"]]);
    expect(next.media).toHaveLength(2);
    expect(lines[1]).toMatch(/^Change the title .Opening. on V2: text .Second half., colour #ff0000$/);
    // A title that only one clip uses keeps its entry: nothing piles up.
    expect(staged(base, { op: "set_title", clip: made.clipId, text: "Alone" }).staged.media).toHaveLength(1);
    // The same for a shape cut in two earlier, by hand or by the Agent.
    const cutShape = frozen(staged(emptyTimeline(), { op: "add_shape", shape: "ellipse", start_ms: 0, duration_ms: 4000, as: "disc" }, { op: "split", clip: "disc", at_ms: [2000] }).staged);
    const recoloured = staged(cutShape, { op: "set_shape", clip: cutShape.clips[1]!.id, fill: "#00ff00", shape: "star" }).staged;
    expect(recoloured.clips.map((clip) => { const shape = recoloured.media.find((item) => item.id === clip.media_id)!.shape!; return [shape.type, shape.fill]; })).toEqual([["ellipse", "#4f9cf7"], ["star", "#00ff00"]]);
  });

  it("refuses a title it cannot place where it was asked for", () => {
    const base = teaser();
    expect(refused(base, { op: "add_title", text: "On the clip", start_ms: 1000, track: "V1" })).toMatch(/V1 is occupied at 1000 ms for 5000 ms\. The nearest free start is 16033 ms; use it, another start or another video track\./);
    expect(refused(base, { op: "add_title", text: "On audio", start_ms: 0, track: "A1" })).toMatch(/Titles go on a video track: V2, V1\./);
    expect(refused(base, { op: "add_title", text: "   ", start_ms: 0 })).toContain("text must be text of 1 to 400 characters");
    expect(refused(base, { op: "add_title", text: "x".repeat(401), start_ms: 0 })).toContain("text must be text of 1 to 400 characters");
    expect(refused(base, { op: "add_title", text: "No start" })).toContain("needs text and start_ms");
    expect(refused(base, { op: "add_title", text: "Taken", start_ms: 0, as: "one" }, { op: "add_title", text: "Again", start_ms: 6000, as: "one" })).toMatch(/Edit 2 \(add_title\): the name .one. is already taken/);
    // Every video track busy: the correction names where the top one has room.
    const full = frozen(place(base, file("above", 20), V2, 0));
    expect(refused(full, { op: "add_title", text: "No room", start_ms: 1000 })).toMatch(/no unlocked, shown video track is free at 1000 ms for 5000 ms\. V2 is free from 20000 ms\./);
    // A hidden track is passed over as a locked one is: a title nobody sees helps nobody.
    const hiddenTop = setTrackFlags(base, V2, { hidden: true });
    if (!hiddenTop.ok) throw new Error(hiddenTop.reason);
    expect(staged(frozen(hiddenTop.document), { op: "add_title", text: "Shown", start_ms: 20_000 }).staged.clips[1]!.track).toBe(V1);
  });

  it("adds and changes shapes in the units the Agent uses", () => {
    const base = teaser();
    const { staged: next, lines } = staged(base, { op: "add_shape", shape: "star", start_ms: 1000, duration_ms: 2000, fill: "none", stroke: "#FF0000", stroke_px: 12, width_pct: 40, height_pct: 40, points: 6, inner_pct: 45, x_pct: 30, y_pct: -20, scale_pct: 150, rotation_deg: 45, as: "star" },
      { op: "set_shape", clip: "star", shape: "rectangle", corner_pct: 25, fill: "#00ff00" });
    const clip = next.clips[1]!;
    expect(next.media[1]!.shape).toEqual({ type: "rectangle", fill: "#00ff00", stroke: "#ff0000", stroke_px: 12, radius_milli: 250, points: 6, inner_milli: 450, width_milli: 400, height_milli: 400 });
    expect(clip.transform).toEqual({ x_milli: 300, y_milli: -200, scale_milli: 1500, rotation_millideg: 45_000 });
    expect(lines[0]).toMatch(/^Add a star on V2 at 1\.00 s for 2\.00 s: no fill, stroke #ff0000, stroke 12 px, 40 % wide, 40 % high, 6 points, inner radius 45 %, offset 30 %, -20 %, scale 150 %, rotation 45 deg$/);
    expect(lines[1]).toMatch(/^Change the shape .Star. on V2: rectangle, fill #00ff00, corners 25 %$/);
    expect(refused(base, { op: "set_shape", clip: only(base).id, fill: "#000000" })).toContain("this clip is not a shape");
    expect(refused(base, { op: "set_title", clip: only(base).id, text: "Nope" })).toContain("this clip is not a title");
    expect(refused(base, { op: "add_shape", shape: "blob", start_ms: 0 })).toContain("shape must be one of rectangle, ellipse, polygon, star");
    expect(refused(base, { op: "add_shape", shape: "star", start_ms: 0, points: 2 })).toContain("points must be a whole number from 3 to 12");
  });

  it("sets levels, fades, a transition and the transform of a clip", () => {
    const base = teaser();
    const id = only(base).id;
    const { staged: next, lines } = staged(base, { op: "set_clip", clip: id, volume_pct: 150, opacity_pct: 50, fade_in_ms: 1000, fade_out_ms: 2000, transition: "cross_dissolve", x_pct: 10, scale_pct: 120, rotation_deg: -90 });
    expect(only(next)).toMatchObject({ gain_milli: 1500, opacity_milli: 500, fade_in_us: 1_000_000, fade_out_us: 2_000_000, transition_in: { type: "cross_dissolve", duration_us: 1_000_000 },
      transform: { x_milli: 100, y_milli: 0, scale_milli: 1200, rotation_millideg: -90_000 } });
    expect(lines[0]).toMatch(/^Set .teaser\.mp4. on V1: volume 150 %, opacity 50 %, fade in 1\.00 s, fade out 2\.00 s, cross dissolve for 1\.00 s, offset 10 %, 0 %, scale 120 %, rotation -90 deg$/);
    const again = frozen(next);
    // A length alone changes the transition the clip has; none removes it.
    expect(only(staged(again, { op: "set_clip", clip: id, transition_ms: 2500 }).staged).transition_in).toEqual({ type: "cross_dissolve", duration_us: 2_500_000 });
    expect(only(staged(again, { op: "set_clip", clip: id, transition: "none", fade_in_ms: 0 }).staged)).toMatchObject({ transition_in: null, fade_in_us: 0 });
    expect(refused(base, { op: "set_clip", clip: id, transition_ms: 500 })).toContain("transition_ms needs a transition");
    expect(refused(base, { op: "set_clip", clip: id, transition: "none", transition_ms: 500 })).toContain("transition none takes no transition_ms");
    expect(refused(base, { op: "set_clip", clip: id, transition: "wipe_left", transition_ms: 17_000 })).toContain("this clip is 16033 ms long, so transition_ms may be at most 16033.");
    expect(refused(again, { op: "set_clip", clip: id, fade_in_ms: 15_000 })).toContain("this clip is 16033 ms long, so fade_in_ms and fade_out_ms together may be at most 16033.");
    expect(refused(base, { op: "set_clip", clip: id })).toContain("give at least one field to set");
    expect(refused(base, { op: "set_clip", clip: id, opacity_pct: 101 })).toContain("opacity_pct must be a whole number from 0 to 100");
    expect(refused(base, { op: "set_clip", clip: id, opacity_pct: 50.5 })).toContain("opacity_pct must be a whole number from 0 to 100");
    // A full turn is no turn, and the line says so; more than one turn is not offered.
    const turned = staged(base, { op: "set_clip", clip: id, rotation_deg: 360, scale_pct: 90 });
    expect(only(turned.staged).transform.rotation_millideg).toBe(0);
    expect(turned.lines[0]).toContain("rotation 0 deg");
    expect(refused(base, { op: "set_clip", clip: id, rotation_deg: 450 })).toContain("rotation_deg must be a whole number from -360 to 360");
  });

  it("keeps sound, picture and keyframes to the clips that have them", () => {
    const sound = file("score", 10, { has_video: false, width: null, height: null });
    const titled = addTitle(place(teaser(), sound, A1, 0), { ...DEFAULT_TITLE, text: "Card" }, V2, 0);
    if (!titled.ok) throw new Error(titled.reason);
    const [picture, score, card] = titled.document.clips as [TimelineDocument["clips"][number], TimelineDocument["clips"][number], TimelineDocument["clips"][number]];
    const base = frozen(titled.document);
    expect(refused(base, { op: "set_clip", clip: card.id, volume_pct: 50 })).toContain("volume_pct needs a clip with sound");
    expect(refused(base, { op: "set_clip", clip: score.id, opacity_pct: 50 })).toContain("opacity_pct changes the picture, and this clip is on an audio track");
    expect(refused(base, { op: "set_clip", clip: score.id, transition: "wipe_left" })).toContain("transition changes the picture");
    expect(refused(base, { op: "set_effect", clip: score.id, effect: "blur" })).toContain("effects change the picture");
    // Sound levels and fades do apply to an audio clip.
    expect(staged(base, { op: "set_clip", clip: score.id, volume_pct: 40, fade_out_ms: 3000 }).staged.clips[1]).toMatchObject({ gain_milli: 400, fade_out_us: 3_000_000 });
    const animated = setAnimated(titled.document, picture.id, "opacity_milli", true, 0);
    if (!animated.ok) throw new Error(animated.reason);
    expect(refused(frozen(animated.document), { op: "set_clip", clip: picture.id, opacity_pct: 50 })).toMatch(/the opacity is animated with keyframes on this clip, and the Agent cannot change keyframes\./);
    // Another property of the same clip is still open to the Agent.
    expect(staged(frozen(animated.document), { op: "set_clip", clip: picture.id, scale_pct: 80 }).staged.clips[0]!.transform.scale_milli).toBe(800);
  });

  it("adds, changes and removes effects by their kind", () => {
    const base = teaser();
    const id = only(base).id;
    const { staged: next, lines } = staged(base, { op: "set_effect", clip: id, effect: "blur", params: { radius_px: 12 } }, { op: "set_effect", clip: id, effect: "color", params: { brightness_pct: 20, hue_deg: -30 } },
      { op: "set_effect", clip: id, effect: "blur", enabled: false, params: { radius_px: 20 } }, { op: "set_effect", clip: id, effect: "sepia" });
    expect(only(next).effects.map((effect) => [effect.type, effect.enabled, effect.params])).toEqual([
      ["blur", false, { radius_px: 20 }], ["color", true, { brightness_milli: 200, contrast_milli: 1000, saturation_milli: 1000, hue_millideg: -30_000 }], ["sepia", true, { amount_milli: 1000 }]]);
    expect(lines).toEqual([expect.stringMatching(/^Add gaussian blur on .teaser\.mp4. on V1: radius 12 px$/), expect.stringMatching(/^Add color correction on .* brightness 20 %, hue -30 deg$/),
      expect.stringMatching(/^Change gaussian blur on .*: radius 20 px, turned off$/), expect.stringMatching(/^Add sepia on .teaser\.mp4. on V1$/)]);
    const dressed = frozen(next);
    const cleared = staged(dressed, { op: "remove_effect", clip: id, effect: "blur" });
    expect(only(cleared.staged).effects.map((effect) => effect.type)).toEqual(["color", "sepia"]);
    expect(cleared.lines[0]).toMatch(/^Remove gaussian blur from .teaser\.mp4. on V1$/);
    expect(refused(dressed, { op: "remove_effect", clip: id, effect: "vignette" })).toMatch(/this clip has no vignette effect\. Its effects: blur, color, sepia\./);
    expect(refused(base, { op: "remove_effect", clip: id, effect: "blur" })).toContain("Its effects: none.");
    expect(refused(dressed, { op: "set_effect", clip: id, effect: "sepia" })).toContain("this clip already has sepia; give enabled or params to change it");
    // Turning on what is on changes nothing either; a parameter left null is a parameter left out.
    expect(refused(dressed, { op: "set_effect", clip: id, effect: "sepia", enabled: true })).toContain("this clip already has sepia");
    expect(only(staged(base, { op: "set_effect", clip: id, effect: "blur", params: { radius_px: 12, amount_pct: null } }).staged).effects[0]!.params).toEqual({ radius_px: 12 });
    expect(refused(base, { op: "set_effect", clip: id, effect: "blur", params: { amount_pct: 50 } })).toMatch(/blur has no parameter .amount_pct.\. Its parameters: radius_px 0\.\.60/);
    expect(refused(base, { op: "set_effect", clip: id, effect: "blur", params: { radius_px: 61 } })).toContain("radius_px must be a whole number from 0 to 60");
    expect(refused(base, { op: "set_effect", clip: id, effect: "glow" })).toContain("effect must be one of color, grayscale");
    expect(refused(base, { op: "set_effect", clip: id })).toContain("needs clip and effect");
  });

  it("hides, mutes and locks tracks, and leaves a locked track alone", () => {
    const base = teaser();
    const { staged: next, lines } = staged(base, { op: "set_track", track: "V2", hidden: true, muted: true }, { op: "set_track", track: "A1", muted: true }, { op: "set_track", track: "V1", locked: true });
    expect(next.tracks.map((track) => [track.hidden ?? false, track.muted ?? false, track.locked ?? false])).toEqual([[true, true, false], [false, false, true], [false, true, false], [false, false, false]]);
    expect(lines).toEqual(["Hide and mute V2", "Mute A1", "Lock V1"]);
    expect(refused(base, { op: "set_track", track: "A1", hidden: true })).toContain("A1 is an audio track and cannot be hidden; use muted");
    expect(refused(base, { op: "set_track", track: "A1" })).toContain("give hidden, muted or locked");
    const locked = setTrackFlags(base, V1, { locked: true });
    if (!locked.ok) throw new Error(locked.reason);
    for (const edit of [{ op: "split", track: "V1", every_ms: 2000 }, { op: "set_clip", clip: only(base).id, opacity_pct: 50 }, { op: "remove", clip: only(base).id }, { op: "add_title", text: "Locked", start_ms: 20_000, track: "V1" }]) {
      expect(refused(frozen(locked.document), edit)).toContain("V1 is locked. Ask the person before unlocking a track.");
    }
    // A title placed without a track skips the locked one.
    const upper = setTrackFlags(base, V2, { locked: true });
    if (!upper.ok) throw new Error(upper.reason);
    expect(staged(frozen(upper.document), { op: "add_title", text: "Below", start_ms: 20_000 }).staged.clips[1]!.track).toBe(V1);
    expect(staged(frozen(locked.document), { op: "set_track", track: "V1", locked: false }, { op: "split", track: "V1", every_ms: 8000 }).lines[0]).toBe("Unlock V1");
  });
});

describe("the request as a whole", () => {
  it("reports unrelated mistakes together, each with its edit number", () => {
    const base = teaser();
    const reason = refused(base, { op: "cut", clip: "x" }, { op: "trim", clip: only(base).id, text: "no" }, { op: "set_clip", clip: only(base).id, opacity_pct: 500 }, { op: "move" });
    expect(reason).toMatch(/Edit 1: unknown op .cut.\. Ops: split, trim, move, remove, add_title, add_shape, set_clip, set_title, set_shape, set_effect, remove_effect, set_track\./);
    expect(reason).toMatch(/Edit 2 \(trim\): .text. is not a field of trim\. Its fields: clip, start_ms, end_ms, duration_ms\./);
    expect(reason).toContain("Edit 3 (set_clip): opacity_pct must be a whole number from 0 to 100.");
    expect(reason).toContain("Edit 4 (move): needs clip.");
    expect(refused(base, { op: "set_clip", clip: only(base).id, colour: "red", opacity_pct: 50 })).toMatch(/.colour. is not a field of set_clip/);
  });

  it("stops at the first edit it cannot honour and says the earlier ones were fine", () => {
    const base = teaser();
    const reason = refused(base, { op: "split", track: "V1", every_ms: 4000 }, { op: "set_track", track: "A1", muted: true }, { op: "trim", clip: only(base).id, end_ms: 9000 });
    expect(reason).toMatch(/^Edit 3 \(trim\): this clip can end at 4000 ms at the latest: the next clip starts there\. Edits 1 to 2 were fine; send the whole list again with this one corrected\.$/);
    // The live case: a half-second fade asked of a piece two frames long. The correction gives the number to use,
    // and that number is then taken, though the piece is a few hundred microseconds short of it.
    const cutting = { op: "split", clip: only(base).id, at_ms: [15_953], as: "part" };
    const sliver = refused(base, cutting, { op: "set_clip", clip: "part2", fade_out_ms: 500 });
    expect(sliver).toBe("Edit 2 (set_clip): this clip is 67 ms long, so fade_in_ms and fade_out_ms together may be at most 67. Edit 1 was fine; send the whole list again with this one corrected.");
    const faded = staged(base, cutting, { op: "set_clip", clip: "part2", fade_out_ms: 67 }).staged.clips[1]!;
    expect(faded.fade_out_us).toBe(clipDuration(faded));
    // A name whose clip is gone is not offered as a name to use.
    expect(refused(base, { op: "split", clip: only(base).id, every_ms: 6000, as: "part" }, { op: "remove", clip: "part2" }, { op: "set_clip", clip: "part2", opacity_pct: 50 }))
      .toMatch(/^Edit 3 \(set_clip\): there is no clip .part2.\. Use a clip id exactly as describe lists it, or one of the names set with as: part1, part3\. Edits 1 to 2 were fine/);
  });

  it("refuses a request that is not a list of edits, is too long or changes nothing", () => {
    const base = teaser();
    for (const request of [null, [], "split", {}, { edits: [] }, { edits: "split" }]) {
      const outcome = stageEdits(base, request);
      expect(outcome).toEqual({ ok: false, reason: 'Send {"edits": [...]} with at least one edit.' });
    }
    expect(refused(base, ...Array.from({ length: MAX_EDITS + 1 }, () => ({ op: "set_track", track: "A1", muted: true })))).toBe(`One proposal carries at most ${MAX_EDITS} edits; this one has ${MAX_EDITS + 1}.`);
    expect(refused(base, { op: "set_track", track: "A1", muted: false })).toBe("These edits leave the cut as it is, so there is nothing to preview.");
    expect(refused(base, "split", 7)).toMatch(/^Edit 1: unknown op\. Ops: .* Edit 2: unknown op\. Ops: /);
    // Fields a model pads with null count as left out.
    expect(staged(base, { op: "split", clip: null, track: "V1", at_ms: null, every_ms: 8000, as: null }).staged.clips).toHaveLength(3);
  });

  it("keeps every refusal within the 512 bytes the host carries, whatever the cut's names are", () => {
    const wide = String.fromCodePoint(0x6620).repeat(32);
    const base = emptyTimeline();
    const named = frozen(place({ ...base, tracks: base.tracks.map((track, index) => ({ ...track, name: `${wide}${index}` })) }, file(wide.repeat(4), 10), V1, 0));
    const id = only(named).id;
    const reasons = [
      refused(named, ...Array.from({ length: 12 }, (_, index) => ({ op: "move", clip: id, track: `${wide}x${index}`, start_ms: 0, text: "x" }))),
      refused(named, { op: "split", track: `${wide}9`, every_ms: 1000 }),
      refused(named, { op: "add_title", text: "Hello", start_ms: 0, track: `${wide}1` }),
      refused(named, { op: "set_clip", clip: wide.repeat(2), opacity_pct: 10 }),
    ];
    // Names beyond the basic plane, and a reference that is half a pair: the host's JSON refuses a lone surrogate.
    const clapper = String.fromCodePoint(0x1f3ac);
    const astral = frozen(place({ ...base, tracks: base.tracks.map((track, index) => ({ ...track, name: `${clapper.repeat(30)}${index}` })) }, file(clapper.repeat(60), 10), V1, 0));
    reasons.push(refused(astral, { op: "move", clip: only(astral).id, track: "nowhere" }), refused(astral, { op: "set_clip", clip: clapper.slice(0, 1), opacity_pct: 10 }),
      refused(astral, { op: "set_clip", clip: `${"x".repeat(39)}${clapper}`, opacity_pct: 10 }), refused(astral, { op: "add_title", text: "Hello", start_ms: 0, track: `${clapper.repeat(30)}2` }));
    // Twelve mistakes do not fit: the refusal carries whole ones and counts the rest.
    expect(reasons[0]).toMatch(/\(\d+ more not shown\.\)$/);
    expect(reasons[1]).toContain("there is no track");
    let pairs = 0;
    for (const reason of reasons) for (let index = 0; index < reason.length; index++) {
      const code = reason.charCodeAt(index);
      // Every high half is followed by its low half, and no low half stands alone.
      if (code >= 0xd800 && code <= 0xdbff) { expect(reason.charCodeAt(index + 1) >> 10).toBe(0x37); pairs++; index++; }
      else expect(code >= 0xdc00 && code <= 0xdfff).toBe(false);
    }
    expect(pairs).toBeGreaterThan(20);
  });

  it("holds its promises on thousands of random lists over random cuts", () => {
    // CUTROOM_FUZZ_ROUNDS and CUTROOM_FUZZ_SEED run a longer or another hunt by hand; the suite runs this one.
    const rounds = Number(process.env.CUTROOM_FUZZ_ROUNDS ?? 1500);
    let seed = Number(process.env.CUTROOM_FUZZ_SEED ?? 8_675_309);
    const random = (limit: number) => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % limit; };
    const one = <T,>(items: readonly T[]): T => items[random(items.length)]!;
    /** Frames the render would find empty in a gap shorter than a frame, on any track. */
    const dropped = (doc: TimelineDocument) => doc.tracks.flatMap((_, track) => {
      const frame = Math.round((1_000_000 * doc.settings.fps_den) / doc.settings.fps_num);
      const clips = clipsOnTrack(doc, track);
      return clips.slice(1).filter((clip, index) => { const end = clipEnd(clips[index]!); return clip.start_us - end < frame && Math.ceil(end / frame) * frame < clip.start_us; });
    });
    let stagedCount = 0, refusedCount = 0;
    for (let round = 0; round < rounds; round++) {
      // Rates a project file can hold, with frames of 43,478, 41,667, 40,000, 34,483, 33,333 and 16,667 microseconds.
      const [fps_num, fps_den] = one([[23, 1], [24, 1], [25, 1], [29, 1], [30, 1], [60, 1]] as const);
      let doc = emptyTimeline({ fps_num, fps_den });
      const frame = Math.round((1_000_000 * fps_den) / fps_num);
      // Files dropped one after another on V1, as a person builds a cut, some with a gap; titles above; sound below.
      for (let index = 0, count = 1 + random(4); index < count; index++) {
        const end = doc.clips.reduce((latest, clip) => clip.track === V1 ? Math.max(latest, clipEnd(clip)) : latest, 0);
        doc = place(doc, file(`m${index}`, (1_000_000 + random(9_000_000)) / 1_000_000), V1, Math.ceil(end / frame) * frame + (random(4) === 0 ? random(3_000_000) : 0));
      }
      if (random(2)) { const added = addTitle(doc, { ...DEFAULT_TITLE, text: `Card ${round}` }, V2, random(8_000_000)); if (added.ok) doc = added.document; }
      if (random(3) === 0) doc = place(doc, file("score", 12, { has_video: false, width: null, height: null }), A1, 0);
      if (random(8) === 0) { const locked = setTrackFlags(doc, one([V1, V2]), { locked: true }); if (locked.ok) doc = locked.document; }
      const base = frozen(doc);
      const ids = base.clips.map((clip) => clip.id);
      const edges = base.clips.flatMap((clip) => [Math.round(clip.start_us / 1000), Math.round(clipEnd(clip) / 1000)]);
      const time = () => random(3) === 0 ? one(edges) : random(22_000);
      const clip = () => random(10) === 0 ? one(["part1", "part2", "new", "clip-nowhere"]) : one(ids);
      const track = () => one(["V1", "V2", "A1", "A2", "V1", "v1", "V9"]);
      const make = (): Record<string, unknown> => one([
        () => ({ op: "split", ...(random(2) ? { clip: clip() } : { track: track() }), ...(random(2) ? { every_ms: 200 + random(4000) } : { at_ms: [time(), time()] }), ...(random(3) === 0 ? { as: "part" } : {}) }),
        () => ({ op: "trim", clip: clip(), ...one([{ start_ms: time() }, { end_ms: time() }, { duration_ms: 1 + random(9000) }, { start_ms: time(), end_ms: time() }]) }),
        () => ({ op: "move", clip: clip(), ...one([{ start_ms: time() }, { track: track() }, { start_ms: time(), track: track() }]) }),
        () => ({ op: "remove", ...(random(2) ? { clip: clip() } : { track: track(), from_ms: time(), to_ms: time() }), ...(random(2) ? { close_gap: true } : {}) }),
        () => ({ op: "add_title", text: "Hi", start_ms: time(), ...(random(2) ? { duration_ms: 1 + random(6000) } : {}), ...(random(3) === 0 ? { track: track() } : {}), ...(random(3) === 0 ? { as: "new" } : {}), ...(random(3) === 0 ? { fade_in_ms: random(3000) } : {}) }),
        () => ({ op: "add_shape", shape: one(["rectangle", "star"]), start_ms: time(), ...(random(3) === 0 ? { as: "new" } : {}) }),
        () => ({ op: "set_clip", clip: clip(), ...one([{ opacity_pct: random(101) }, { volume_pct: random(201) }, { fade_in_ms: random(6000), fade_out_ms: random(6000) }, { transition: one(["none", "wipe_left"]), ...(random(2) ? {} : { transition_ms: 1 + random(5000) }) }, { rotation_deg: random(721) - 360, x_pct: random(401) - 200 }]) }),
        () => ({ op: "set_title", clip: clip(), text: "Changed" }),
        () => ({ op: "set_effect", clip: clip(), effect: one(["blur", "color"]), ...(random(2) ? { params: one([{ radius_px: random(61) }, { contrast_pct: random(301) }]) } : {}) }),
        () => ({ op: "remove_effect", clip: clip(), effect: "blur" }),
        () => ({ op: "set_track", track: track(), ...one([{ muted: true }, { hidden: true }, { locked: random(2) === 0 }]) }),
      ])();
      const edits = Array.from({ length: 1 + random(4) }, make);
      const outcome = stageEdits(base, { edits });
      const label = `round ${round}: ${JSON.stringify(edits)}`;
      if (!outcome.ok) {
        refusedCount++;
        expect(new TextEncoder().encode(outcome.reason).byteLength, label).toBeLessThanOrEqual(512);
        expect(outcome.reason, label).not.toMatch(/could not be kept|cannot be kept|Clips overlap/);
        continue;
      }
      stagedCount++;
      expect(outcome.lines, label).toHaveLength(edits.length);
      expect(validateTimeline(outcome.staged), label).toBeNull();
      expect(storedProblem(outcome.staged), label).toBeNull();
      // No clip is left shorter than a frame, and no frame falls into a gap that the base did not have.
      expect(outcome.staged.clips.filter((item) => clipDuration(item) < frame && !base.clips.some((before) => before.id === item.id && clipDuration(before) === clipDuration(item))), label).toEqual([]);
      if (!dropped(base).length) expect(dropped(outcome.staged).map((item) => item.start_us), label).toEqual([]);
    }
    // The generator is worth something only if both outcomes are common.
    expect(stagedCount).toBeGreaterThan(300);
    expect(refusedCount).toBeGreaterThan(300);
  });

  it("will not stage a cut that could no longer be saved", () => {
    const base = frozen(place(emptyTimeline(), file("long", 600), V1, 0));
    // 150 clips fit a project file; 240 pass its 64 KiB, and 300 pass the clips it may hold.
    expect(staged(base, { op: "split", track: "V1", every_ms: 4000 }).staged.clips).toHaveLength(150);
    // The refusal names the edit that went too far.
    expect(refused(base, { op: "set_track", track: "A1", muted: true }, { op: "split", track: "V1", every_ms: 2500 }))
      .toBe("Edit 2 (split): this would leave a cut that cannot be kept: The timeline exceeds the 64 KiB record budget. Edit 1 was fine; send the whole list again with this one corrected.");
    expect(refused(base, { op: "split", track: "V1", every_ms: 2000 })).toContain("that makes more clips than a cut holds (256 at most)");
    // A cut that already cannot be saved is not the proposal's fault: an edit that adds nothing to it still stages.
    let heavy = emptyTimeline();
    for (let index = 0; index < 250; index++) {
      const added = addTitle(heavy, { ...DEFAULT_TITLE, text: `T${index}` }, V2, index * 1_000_000, 500_000);
      if (!added.ok) throw new Error(added.reason);
      heavy = added.document;
    }
    expect(storedProblem(heavy)).toContain("64 KiB");
    expect(stage(frozen(heavy), { op: "set_track", track: "A1", muted: true })).toMatchObject({ ok: true, lines: ["Mute A1"] });
  });
});
