import { createEffect, createSignal, onCleanup, Show, untrack } from "solid-js";
import type { DocumentSession } from "../app/session";
import type { BraneView } from "../platform/host/view";
import { scenePage } from "./description";
import { readChangeSet } from "./format";
import { applyChanges } from "./operations";

/** The longest reason, in UTF-8 bytes, that Branespace passes on for a proposal it cannot preview. */
const REASON_BYTES = 512;
const encoder = new TextEncoder();
const bytes = (text: string) => encoder.encode(text).byteLength;

/** `text` cut to at most `room` bytes at a character boundary, ending with an ellipsis when cut. */
function cut(text: string, room: number): string {
  if (bytes(text) <= room) return text;
  let kept = "", used = bytes("…");
  for (const character of text) {
    used += bytes(character);
    if (used > room) break;
    kept += character;
  }
  return `${kept}…`;
}

const REPLACEMENT = String.fromCodePoint(0xfffd);

/** `text` with any lone surrogate, which a name cut to length can leave and Branespace refuses, as U+FFFD. */
function wellFormed(text: string): string {
  let out = "";
  for (const character of text) {
    const point = character.codePointAt(0)!;
    out += point >= 0xd800 && point <= 0xdfff ? REPLACEMENT : character;
  }
  return out;
}

/** As many whole problems as fit in a reason, in the order found, saying how many more there are. */
export function reasonOf(found: readonly string[]): string {
  const problems = [...new Set(found.map((problem) => wellFormed(problem).trim()).filter((problem) => problem !== ""))];
  if (problems.length === 0) return "Invalid scene change.";
  const more = (left: number) => (left > 0 ? ` ${left} more problem${left === 1 ? "" : "s"} not listed.` : "");
  let kept = 1;
  while (kept < problems.length && bytes(`${problems.slice(0, kept + 1).join(" ")}${more(problems.length - kept - 1)}`) <= REASON_BYTES) kept += 1;
  const tail = more(problems.length - kept);
  return `${cut(problems.slice(0, kept).join(" "), REASON_BYTES - bytes(tail))}${tail}`;
}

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
  // A preview lives only while its review does: should anything else end the review, the preview goes too, rather
  // than leaving an Apply that would record what is no longer shown.
  createEffect(() => {
    const p = pending();
    if (p && !doc.reviewing()) { setPending(undefined); finish(p.id); }
  });
  createEffect(() => {
    const agent = props.host?.agent;
    doc.documentEpoch();
    if (!agent) return;
    const live = untrack(() => {
      // Only the document counts: the selection, the view and the frame may change while the agent works and while
      // the person inspects a preview.
      let lastScene = doc.agentScene(), sequence = 0;
      revision = () => {
        const scene = doc.agentScene();
        if (scene !== lastScene) { lastScene = scene; sequence++; }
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
            const result = applyChanges(scene, set, new Set(set.groups.map((_, i) => i)), { problems: true });
            const refused = result.groups.filter((group) => group.reason !== undefined);
            if (refused.length || !result.applied) {
              const problems = refused.flatMap((group) => group.problems ?? []);
              const reasons = problems.length ? problems : refused.length ? refused.map((group) => group.reason!) : ["No scene change could be applied."];
              return { status: "invalid", reason: reasonOf(reasons) };
            }
            if (!pending() && !doc.beginReview("Apply or Discard the Agent preview to edit the scene.")) return {status:"invalid",reason:"Finish the current edit before previewing."};
            setPending({id:call.previewId,revision:call.revision,title:set.title,result});
            doc.showReviewScene(result.scene);
            return {status:"previewed"};
          } catch (e) { return {status:"invalid",reason:reasonOf([e instanceof Error ? e.message : ""])}; }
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
    setPending(undefined);
    // The preview is recorded exactly as shown, whatever the frame, unless the document itself has changed.
    if (apply && revision() === p.revision) doc.applyReview(p.title, p.result.selection);
    else doc.endReview();
    finish(p.id);
  }
  return <Show when={pending()}>{p => <div class="sb-agent-preview" role="group" aria-label="Agent preview">
    <span title={p().title}>{p().title}</span> <button type="button" onClick={() => complete(true)}>Apply</button>
    <button type="button" onClick={() => complete(false)}>Discard</button>
  </div>}</Show>;
}
