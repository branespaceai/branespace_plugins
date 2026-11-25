import { createEffect, createSignal, onCleanup, untrack } from "solid-js";
import type { TimelineDocument } from "../timeline/model";
import { addTitle } from "../timeline/operations";
import { DEFAULT_TITLE } from "../timeline/effects";
import type { createTimelineState } from "./timelineState";
import type { BraneView } from "../types/braneView";

type TitleChange = { text:string; track:number; start_us:number; duration_us:number };
export function createAgentPreview(timeline: ReturnType<typeof createTimelineState>, label: () => string, view?: BraneView) {
  const [ready, setReady] = createSignal(false);
  const [pending, setPending] = createSignal<{id:string; base:TimelineDocument; staged:TimelineDocument; text:string}>();
  let closed = false;
  let finish = (_id:string) => {};
  if (view?.agent) void view.ready.then(() => { if (!closed) setReady(true); }, () => {});
  onCleanup(() => { closed = true; });
  createEffect(() => {
    timeline.documentEpoch(); const name = label();
    if (!ready() || !view?.agent) return;
    const agent = view.agent;
    const live = untrack(() => {
      let last = timeline.document(), selection = "", sequence = 0;
      const revision = () => {
        const doc = timeline.document(), key = JSON.stringify([timeline.playhead(), timeline.selectedClipId()]);
        if (doc !== last || key !== selection) { last = doc; selection = key; sequence++; }
        return String(sequence);
      };
      return agent.openDocument<{offset:number},{page:string},TitleChange>({
        label:name || "Untitled cut", revision,
        describe: ({offset}) => {
          const doc = pending()?.staged ?? timeline.document();
          const clips = doc.clips.slice(offset, offset+12).map(c => {
            const media = doc.media.find(m => m.id===c.media_id);
            return {id:c.id, track:c.track, start_us:c.start_us, in_us:c.in_us, out_us:c.out_us, name:media?.name?.slice(0,90)};
          });
          return {page:JSON.stringify({settings:doc.settings, tracks:doc.tracks.map(t=>({kind:t.kind,name:t.name.slice(0,90)})), selected:timeline.selectedClipId(), playhead_us:timeline.playhead(), clips,
            next:offset+clips.length<doc.clips.length ? offset+clips.length : null, preview:pending()?.text})};
        },
        propose(args, call) {
          if (pending()?.id !== call.replacesPreviewId) {
            return { status: "invalid", reason: "Read the current preview before refining the title." };
          }
          const base = timeline.document();
          const result = addTitle(base, {...DEFAULT_TITLE,text:args.text}, args.track, args.start_us, args.duration_us);
          if (!result.ok) return {status:"invalid",reason:result.reason.slice(0,150)};
          setPending({id:call.previewId,base,staged:result.document,text:args.text});
          return {status:"previewed"};
        },
        discardPreview(id) { if (pending()?.id === id) setPending(undefined); },
      });
    });
    finish = id => live.finishPreview(id);
    onCleanup(() => { live.close(); setPending(undefined); });
  });
  const complete = (apply:boolean) => {
    const current = pending();
    if (!current) return;
    setPending(undefined);
    if (apply) timeline.acceptPreview(current.base,current.staged);
    finish(current.id);
  };
  createEffect(() => { const p = pending(); if (p && p.base !== timeline.document()) complete(false); });
  return {pending,complete,document:() => pending()?.staged ?? timeline.document()};
}
