import { createEffect, createSignal, onCleanup, Show, untrack } from "solid-js";
import type { DocumentSession } from "../app/session";
import type { BraneView } from "../platform/host/view";
import { scenePage } from "./description";
import { readChangeSet } from "./format";
import { applyChanges } from "./operations";

export function AgentPreview(props: { session: DocumentSession; host?: BraneView; viewport: () => unknown }) {
  const doc = props.session;
  const [pending, setPending] = createSignal<{
    id: string; revision: string; title: string; result: ReturnType<typeof applyChanges>;
  }>();
  let finish = (_id: string) => {};
  let revision = () => "";
  function discard() {
    if (pending()) { setPending(undefined); doc.endReview(); }
  }
  createEffect(() => {
    const agent = props.host?.agent;
    doc.documentEpoch();
    if (!agent) return;
    const live = untrack(() => {
      let lastScene = doc.agentScene(), lastView = "", sequence = 0;
      revision = () => {
        const scene = doc.agentScene();
        const view = JSON.stringify([doc.frame(), doc.selection(), props.viewport()]);
        if (scene !== lastScene || view !== lastView) { lastScene = scene; lastView = view; sequence++; }
        return String(sequence);
      };
      return agent.openDocument<{offset:number}, {page:string}, {change:string}>({
        label: doc.fileName() || doc.agentScene().name || "Untitled scene", revision,
        describe: ({ offset }) => {
          const preview = pending();
          const scene = preview?.result.scene ?? doc.agentScene();
          return { page: scenePage(scene, doc.frame(), offset, doc.selection(), props.viewport(), preview?.title) };
        },
        propose: ({change}, call) => {
          try {
            const set = readChangeSet(change);
            const previous = pending();
            if (previous?.id !== call.replacesPreviewId) {
              return { status: "invalid", reason: "Read the current preview before refining it." };
            }
            const scene = previous?.result.scene ?? doc.agentScene();
            const result = applyChanges(scene, set, new Set(set.groups.map((_, i) => i)));
            const issue = result.groups.find(group => group.reason);
            if (issue || !result.applied) return {status:"invalid",reason:(issue?.reason || "No scene change could be applied.").slice(0,150)};
            if (!pending() && !doc.beginReview()) return {status:"invalid",reason:"Finish the current edit before previewing."};
            setPending({id:call.previewId,revision:call.revision,title:set.title,result});
            doc.showReview(() => result.scene);
            return {status:"previewed"};
          } catch (e) { return {status:"invalid",reason:(e instanceof Error ? e.message : "Invalid scene change").slice(0,150) || "Invalid scene change"}; }
        },
        discardPreview(id) { if (pending()?.id === id) discard(); },
      });
    });
    finish = id => live.finishPreview(id);
    onCleanup(() => { live.close(); discard(); });
  });
  function complete(apply: boolean) {
    const p = pending();
    if (!p) return;
    const current = revision() === p.revision;
    discard();
    if (apply && current) doc.apply(p.title, () => p.result.scene, p.result.selection, {autoKey:false});
    finish(p.id);
  }
  return <Show when={pending()}>{p => <div class="sb-agent-preview" role="group" aria-label="Agent preview">
    <span title={p().title}>{p().title}</span> <button type="button" onClick={() => complete(true)}>Apply</button>
    <button type="button" onClick={() => complete(false)}>Discard</button>
  </div>}</Show>;
}
