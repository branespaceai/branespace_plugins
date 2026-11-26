import { batch, createEffect, createSignal, onCleanup, untrack } from "solid-js";
import type { createTimelineState } from "../app/timelineState";
import { timelineDuration, type TimelineDocument } from "../timeline/model";
import type { BraneView } from "../types/braneView";
import { stageEdits, type EditOutcome } from "./edits";
import { describePage } from "./page";
import { documentLabel, refusal } from "./text";

/** Edits the Agent staged that the person has neither applied nor discarded. `base` is the cut they were staged on. */
export interface AgentPreview {
  id: string; base: TimelineDocument; staged: TimelineDocument;
  /** What each edit does, in order: the bar lists them and the Agent reads them back. */
  lines: string[];
  /** The edits as they arrived, shown back to the Agent so it can revise the whole list. */
  request: unknown;
  /** Ids of the staged clips that are new or differ from the cut; the timeline marks them. */
  changed: ReadonlySet<string>;
  /** Indexes of the tracks whose hidden, muted or locked state differs from the cut. */
  tracks: ReadonlySet<number>;
}
export interface AgentPreviewOptions {
  /** The open cut's own name: read once when a cut opens, so a selection or a save never renames the document under the Agent. */
  label: () => string;
  report: (text: string, error?: boolean) => void;
  view?: BraneView;
}
type Timeline = ReturnType<typeof createTimelineState>;
/** Shown wherever the person tries to edit while a preview waits: the cut stays as the preview was staged on it. */
export const PREVIEW_LOCK = "Apply or Discard the Agent’s preview first: at the top of the viewer, or in the AI menu.";

const invalid = (reason: string) => ({ status: "invalid" as const, reason: refusal([reason]) });
/** One sentence for the status line: what is staged. */
export function previewSummary(preview: Pick<AgentPreview, "lines">): string {
  const [first = "an edit"] = preview.lines;
  return preview.lines.length > 1 ? `${preview.lines.length} edits, starting with: ${first}` : first;
}
/** What the staged cut changes, for the timeline: the clips that are new or different and the tracks whose state moved. A removal shows as absence; the bar's lines name it. */
export function difference(base: TimelineDocument, staged: TimelineDocument): Pick<AgentPreview, "changed" | "tracks"> {
  const same = (left: unknown, right: unknown) => left === right || JSON.stringify(left) === JSON.stringify(right);
  const clips = new Map(base.clips.map((clip) => [clip.id, clip]));
  const media = new Map(base.media.map((item) => [item.id, item]));
  const changed = new Set<string>();
  for (const clip of staged.clips) {
    const before = clips.get(clip.id);
    // A title's or a shape's look lives in its media entry, so a restyled one counts as changed too.
    if (!before || !same(before, clip) || !same(media.get(clip.media_id), staged.media.find((item) => item.id === clip.media_id))) changed.add(clip.id);
  }
  const tracks = new Set<number>();
  staged.tracks.forEach((track, index) => { if (!same(base.tracks[index], track)) tracks.add(index); });
  return { changed, tracks };
}

/**
 * The open cut as the Shell's Agent sees it (bridge v6): a bounded description in pages, and a list of edits staged as
 * one preview at a time. A proposal runs the timeline's own operations on a copy and is shown as a preview; only the
 * person's Apply records it, as one undo step. While a preview waits the cut is locked against other edits, so nothing
 * the Agent staged is lost to a stray key; a change that still reaches the cut withdraws the preview. Save never touches it.
 */
export function createAgentPreview(timeline: Timeline, options: AgentPreviewOptions) {
  const { view, report } = options;
  const [ready, setReady] = createSignal(false);
  const [pending, setPending] = createSignal<AgentPreview>();
  let closed = false;
  let finish = (_id: string) => {};
  if (view?.agent) void view.ready.then(() => { if (!closed) setReady(true); }, () => {});
  onCleanup(() => { closed = true; });

  /** The cut as it is applied; a pending preview is described beside it, never mixed into it. */
  function describe(offset: number) {
    const current = pending();
    return { page: describePage(timeline.document(), { playhead_us: timeline.playhead(), selected: timeline.selectedClipId(), preview: current ? { lines: current.lines, request: current.request } : null }, offset) };
  }
  function propose(change: unknown, call: { previewId: string; replacesPreviewId?: string }) {
    // An exception anywhere in here would end the attachment with an unknown outcome; a refusal lets the Agent carry on.
    try {
      if (pending()?.id !== call.replacesPreviewId) return invalid("Read the open cut again with describe before changing the preview.");
      const base = timeline.document();
      const outcome: EditOutcome = stageEdits(base, change);
      if (!outcome.ok) {
        // The person sees why nothing appeared, or why the earlier preview is still the one waiting.
        report(`Not staged. The Agent was told: ${outcome.reason}`);
        return { status: "invalid" as const, reason: outcome.reason };
      }
      const staged: AgentPreview = { id: call.previewId, base, staged: outcome.staged, lines: outcome.lines, request: (change as { edits: unknown }).edits, ...difference(base, outcome.staged) };
      setPending(staged);
      report(`Agent preview: ${previewSummary(staged)}. Apply or Discard it at the top of the viewer.`);
      return { status: "previewed" as const };
    } catch { return invalid("Cutroom could not stage these edits. Describe the cut again and send a simpler list."); }
  }

  createEffect(() => {
    timeline.documentEpoch();
    if (!ready() || !view?.agent) return;
    const agent = view.agent;
    const live = untrack(() => {
      let last = timeline.document(), sequence = 0;
      // The revision counts the cut alone. A proposal names its own clips, tracks and times, so playing, scrubbing or
      // selecting between the Agent's read and its proposal must not make the host answer "stale".
      const revision = () => {
        const doc = timeline.document();
        if (doc !== last) { last = doc; sequence++; }
        return String(sequence);
      };
      try {
        return agent.openDocument<{ offset: number }, { page: string }, unknown>({
          label: documentLabel(options.label()), revision,
          describe: ({ offset }) => describe(offset),
          propose,
          discardPreview(id) {
            if (pending()?.id !== id) return;
            setPending(undefined);
            report("The Agent withdrew its preview; the cut is unchanged.");
          },
        });
      } catch { return null; }
    });
    if (!live) return;
    finish = (id) => live.finishPreview(id);
    // Another cut is opening, or the Studio is closing: the preview goes with its cut, before the host is told, so
    // the host's own discard finds nothing left to report and the New or Open message stands.
    onCleanup(() => { finish = () => {}; setPending(undefined); live.close(); });
  });
  // The viewer plays the staged cut, so the playhead may go as far as staged material that ends after the cut.
  createEffect(() => { const current = pending(); untrack(() => timeline.setPreviewEnd(current ? timelineDuration(current.staged) : 0)); });
  createEffect(() => { const locked = pending() !== undefined; untrack(() => timeline.setEditLock(locked ? PREVIEW_LOCK : null)); });
  /** The person's decision on the pending preview. */
  const complete = (apply: boolean) => {
    const current = pending();
    if (!current) return;
    // One batch: the cut and the preview change together, so nothing reads an applied cut as an edit against the preview.
    const applied = batch(() => { const accepted = apply && timeline.acceptPreview(current.base, current.staged); setPending(undefined); return accepted; });
    if (!apply) report("Discarded the Agent’s preview; the cut is unchanged.");
    else if (applied) report(current.lines.length > 1 ? `Applied the Agent’s ${current.lines.length} edits. One Undo reverts them all.` : `Applied the Agent’s edit: ${current.lines[0] ?? "one change"}. One Undo reverts it.`);
    else report("The cut changed while the preview was open, so nothing was applied.", true);
    finish(current.id);
  };
  // A change that reaches the cut all the same (the host installs another cut or other settings) outranks a preview staged on the earlier one.
  createEffect(() => {
    const current = pending();
    if (!current || current.base === timeline.document()) return;
    setPending(undefined);
    finish(current.id);
    // After the change's own status message, so the person reads why the bar went away.
    queueMicrotask(() => report("The cut changed, so the Agent’s preview was withdrawn. Ask again to stage it on the new cut."));
  });
  return { pending, complete, document: () => pending()?.staged ?? timeline.document() };
}
