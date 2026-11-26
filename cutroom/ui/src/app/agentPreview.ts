import { batch, createEffect, createSignal, onCleanup, untrack } from "solid-js";
import { DEFAULT_TITLE } from "../timeline/effects";
import { clipDuration, frameDuration, timelineDuration, validateTimeline, type TimelineDocument } from "../timeline/model";
import { addTitle } from "../timeline/operations";
import type { BraneView } from "../types/braneView";
import type { createTimelineState } from "./timelineState";

/** What the Agent may ask for: one title, with its text, a zero-based track and integer microseconds. */
export interface TitleChange { text: string; track: number; start_us: number; duration_us: number }
/** A title the Agent proposed that the person has neither applied nor discarded. `base` is the cut it was staged on. */
export interface AgentPreview {
  id: string; base: TimelineDocument; staged: TimelineDocument;
  text: string; track: number; trackName: string; start_us: number; duration_us: number;
}
export interface AgentPreviewOptions {
  /** The open cut's own name: read once when a cut opens, so a selection or a save never renames the document under the Agent. */
  label: () => string;
  report: (text: string, error?: boolean) => void;
  view?: BraneView;
}
type Timeline = ReturnType<typeof createTimelineState>;
const PAGE_CLIPS = 12;
/** The describe contract's bound for one page (scripts/agent_contracts.json). */
const PAGE_LIMIT = 12_000;
const NAME_LIMIT = 90;
const LABEL_LIMIT = 120;
const REASON_LIMIT = 300;
/** The timeline model's own bound for a title's text (validateTimeline). */
const TITLE_LIMIT = 400;
/** Core's canonical JSON refuses a lone surrogate, which would end the attachment; a name cut inside a pair, or a malformed one, gets U+FFFD. */
function wellFormed(text: string): string {
  let out = "";
  for (let index = 0; index < text.length; index++) {
    const code = text.charCodeAt(index);
    const next = text.charCodeAt(index + 1);
    if (code >= 0xd800 && code <= 0xdbff && next >= 0xdc00 && next <= 0xdfff) { out += text.slice(index, index + 2); index++; }
    else out += code >= 0xd800 && code <= 0xdfff ? "\ufffd" : text[index];
  }
  return out;
}
/** Text for the model: control characters carry nothing and only inflate the page. */
const plain = (text: string, limit: number) => text.replace(/[\u0000-\u001f\u007f-\u009f]/g, " ").slice(0, limit);
const invalid = (reason: string) => ({ status: "invalid" as const, reason: wellFormed(reason.slice(0, REASON_LIMIT)) });
const seconds = (time_us: number) => `${(time_us / 1_000_000).toFixed(2)} s`;
/** The host refuses control and bidirectional formatting characters and names above 128 characters. */
export function documentLabel(name: string): string {
  return wellFormed(name.replace(/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g, " ").trim().slice(0, LABEL_LIMIT)) || "Untitled cut";
}
/** One sentence for the bar and the status line: what is staged, on which track, when and for how long. */
export function previewSummary(preview: Pick<AgentPreview, "text" | "trackName" | "start_us" | "duration_us">): string {
  return `Title \u201c${preview.text}\u201d on ${preview.trackName} at ${seconds(preview.start_us)} for ${seconds(preview.duration_us)}`;
}

/**
 * The open cut as the Shell's Agent sees it (bridge v6): a bounded description in pages and one staged title at a time.
 * A proposal is validated with the timeline's own operations and shown as a preview; only the person's Apply records
 * it, as one undo step. Any edit to the cut withdraws the preview, and Save never touches it.
 */
export function createAgentPreview(timeline: Timeline, options: AgentPreviewOptions) {
  const { view, report } = options;
  const [ready, setReady] = createSignal(false);
  const [pending, setPending] = createSignal<AgentPreview>();
  let closed = false;
  let finish = (_id: string) => {};
  if (view?.agent) void view.ready.then(() => { if (!closed) setReady(true); }, () => {});
  onCleanup(() => { closed = true; });

  function describe(offset: number) {
    const staged = pending();
    const doc = staged?.staged ?? timeline.document();
    const from = Number.isSafeInteger(offset) && offset > 0 ? Math.min(offset, doc.clips.length) : 0;
    const head = {
      settings: doc.settings, duration_us: timelineDuration(doc),
      tracks: doc.tracks.map((track, index) => ({ index, kind: track.kind, name: plain(track.name, NAME_LIMIT) })),
      selected: timeline.selectedClipId(), playhead_us: timeline.playhead(),
    };
    const preview = staged ? { text: plain(staged.text, TITLE_LIMIT), track: staged.track, start_us: staged.start_us, duration_us: staged.duration_us } : null;
    // Twelve clips fit the contract's page unless a cut file carries unusual ids or names; then the page holds fewer and `next` says where to go on.
    for (let count = Math.min(PAGE_CLIPS, doc.clips.length - from); ; count--) {
      const clips = doc.clips.slice(from, from + count).map((clip) => {
        const media = doc.media.find((item) => item.id === clip.media_id);
        return { id: clip.id, track: clip.track, start_us: clip.start_us, duration_us: clipDuration(clip), in_us: clip.in_us, out_us: clip.out_us,
          kind: media?.kind ?? "file", name: media ? plain(media.name, NAME_LIMIT) : undefined };
      });
      const page = JSON.stringify({ ...head, clips, next: from + count < doc.clips.length ? from + count : null, preview });
      if (page.length <= PAGE_LIMIT || count <= 1) return { page };
    }
  }
  function propose(change: TitleChange, call: { previewId: string; replacesPreviewId?: string }) {
    if (pending()?.id !== call.replacesPreviewId) return invalid("Read the current preview before refining the title.");
    if (!change.text.trim()) return invalid("Give the title some text.");
    if (change.text.length > TITLE_LIMIT) return invalid(`A title holds at most ${TITLE_LIMIT} characters.`);
    const base = timeline.document();
    const result = addTitle(base, { ...DEFAULT_TITLE, text: change.text }, change.track, change.start_us, change.duration_us);
    if (!result.ok) return invalid(result.reason);
    const clip = result.document.clips.find((item) => item.id === result.clipId);
    const trackName = base.tracks[change.track]?.name ?? `track ${change.track}`;
    if (!clip) return invalid("The title could not be placed.");
    // The timeline moves a new title to the nearest free start; the Agent must hear that, or it would describe a time the preview does not have.
    // Within one frame the request is honoured: the frame grid and a neighbour's end may differ by a few microseconds.
    if (Math.abs(clip.start_us - change.start_us) >= frameDuration(base.settings)) {
      return invalid(`${trackName} is occupied at start_us ${change.start_us}. The nearest free start for this length is ${clip.start_us}; use it, another start or another video track.`);
    }
    const problem = validateTimeline(result.document);
    if (problem) return invalid(problem);
    const staged: AgentPreview = { id: call.previewId, base, staged: result.document, text: change.text, track: clip.track, trackName, start_us: clip.start_us, duration_us: clipDuration(clip) };
    setPending(staged);
    report(`Agent preview: ${previewSummary(staged)}. Apply or Discard it at the top of the viewer.`);
    return { status: "previewed" as const };
  }

  createEffect(() => {
    timeline.documentEpoch();
    if (!ready() || !view?.agent) return;
    const agent = view.agent;
    const live = untrack(() => {
      let last = timeline.document(), sequence = 0;
      // The revision counts the cut alone. A proposal names its own track and times, so playing, scrubbing or
      // selecting between the Agent's read and its proposal must not make the host answer "stale".
      const revision = () => {
        const doc = timeline.document();
        if (doc !== last) { last = doc; sequence++; }
        return String(sequence);
      };
      try {
        return agent.openDocument<{ offset: number }, { page: string }, TitleChange>({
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
  // The viewer plays the staged cut, so the playhead may go as far as a staged title that ends after the cut.
  createEffect(() => { const current = pending(); untrack(() => timeline.setPreviewEnd(current ? timelineDuration(current.staged) : 0)); });
  /** The person's decision on the pending preview. */
  const complete = (apply: boolean) => {
    const current = pending();
    if (!current) return;
    // One batch: the cut and the preview change together, so nothing reads an applied cut as an edit against the preview.
    const applied = batch(() => { const accepted = apply && timeline.acceptPreview(current.base, current.staged); setPending(undefined); return accepted; });
    if (!apply) report("Discarded the Agent\u2019s preview; the cut is unchanged.");
    else if (applied) report(`Added the title \u201c${current.text}\u201d to ${current.trackName}. One Undo removes it.`);
    else report("The cut changed while the preview was open, so nothing was added.", true);
    finish(current.id);
  };
  // An edit by the person outranks a preview staged on the earlier cut.
  createEffect(() => {
    const current = pending();
    if (!current || current.base === timeline.document()) return;
    setPending(undefined);
    finish(current.id);
    // After the edit's own status message, so the person reads why the bar went away.
    queueMicrotask(() => report("The cut changed, so the Agent\u2019s preview was withdrawn. Ask again to stage it on the new cut."));
  });
  return { pending, complete, document: () => pending()?.staged ?? timeline.document() };
}
