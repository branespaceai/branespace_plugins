import { createRoot } from "solid-js";
import { expect, it, vi } from "vitest";
import { createAgentPreview } from "../../src/app/agentPreview";
import { createTimelineState } from "../../src/app/timelineState";
import type { AppAgentDocument, BraneView } from "../../src/types/braneView";

it("can read and refine a pending title before recording one timeline edit", async () => {
  type Title = {text:string; track:number; start_us:number; duration_us:number};
  type Handler = AppAgentDocument<{offset:number}, {page:string}, Title>;
  let handlers!: Handler;
  const finishPreview = vi.fn();
  const view = { ready: Promise.resolve(), agent: { openDocument(document: Handler) {
    handlers = document;
    return { finishPreview, close: vi.fn() };
  } } } as unknown as BraneView;
  const { timeline, preview, dispose } = createRoot(dispose => {
    const timeline = createTimelineState({sources: () => [], report: vi.fn()});
    return {timeline, preview: createAgentPreview(timeline, () => "New cut", view), dispose};
  });
  try {
    await Promise.resolve();
    const original = timeline.document();
    const title = {text:"Draft title", track:0, start_us:0, duration_us:2_000_000};
    const call = {revision:handlers.revision(), signal:new AbortController().signal};
    expect(await handlers.propose(title, {...call, previewId:"first"})).toEqual({status:"previewed"});
    expect((await handlers.describe({offset:0}, call)).page).toContain("Draft title");
    const next = {...call, previewId:"next", replacesPreviewId:"first"};
    expect((await handlers.propose({...title, track:99}, next)).status).toBe("invalid");
    expect(timeline.document()).toBe(original);
    expect(await handlers.propose({...title, text:"Final title"}, next)).toEqual({status:"previewed"});
    handlers.discardPreview("first");
    expect(timeline.document()).toBe(original);
    preview.complete(true);
    expect(finishPreview).toHaveBeenCalledWith("next");
    expect(timeline.document().clips).toHaveLength(1);
    expect(timeline.document().media[0]!.title?.text).toBe("Final title");
    timeline.undo();
    expect(timeline.document()).toEqual(original);
  } finally { dispose(); }
});
