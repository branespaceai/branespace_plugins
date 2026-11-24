import { Button } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, onCleanup, Show } from "solid-js";
import { copyText } from "../app/clipboard";
import type { DocumentSession } from "../app/session";
import { FloatingWindow } from "../dialogs/FloatingWindow";
import type { Scene } from "../document/scene";
import { sceneRevision } from "../files/scene/sceneFile";
import { ChangeSetError, MAX_CHANGES_BYTES, readChangeSet, type ChangeSet } from "./format";
import { applyChanges } from "./operations";

interface Review { readonly set: ChangeSet; readonly source: string; readonly match: string | undefined; readonly base: Scene }

/** What can be said about the scene the change set was written against. */
function matchNote(set: ChangeSet, stored: Scene): string | undefined {
  const { revision, scene } = set.basis;
  if (revision !== undefined) return revision === sceneRevision(stored) ? "This is the scene the agent read." : "The scene has changed since the agent read it: check what is flagged.";
  return scene !== undefined && scene !== stored.name ? `This was written for a scene called ${scene}; this one is ${stored.name}.` : undefined;
}

/**
 * Where an agent's proposal meets the scene. Copy the scene's description for the agent, then paste the change set
 * it writes or choose its file. While one is under review the scene cannot be edited, and Show Result shows it with
 * and without the ticked groups; Apply records what is ticked as one undo step, and closing keeps the scene as it was.
 */
export function ApplyChangesWindow(props: { session: DocumentSession; canOpen: boolean; interrupt(): void; onNotice(text: string): void; onClose(): void }) {
  const session = props.session;
  const [pasted, setPasted] = createSignal("");
  const [error, setError] = createSignal<string>();
  const [copied, setCopied] = createSignal<string>();
  const [review, setReview] = createSignal<Review>();
  const [ticked, setTicked] = createSignal<ReadonlySet<number>>(new Set());
  const [showing, setShowing] = createSignal(true);
  const outcome = createMemo(() => { const current = review(); return current && applyChanges(current.base, current.set, ticked()); });
  createEffect(() => {
    const current = review(), chosen = ticked();
    if (current) session.showReview(showing() ? (shown) => applyChanges(shown, current.set, chosen).scene : undefined);
  });
  // Only the review this window began: closing it must not end the Agent's preview.
  onCleanup(() => { if (review()) session.endReview(); });
  const begin = (text: string, source: string) => {
    let set: ChangeSet;
    try {
      set = readChangeSet(text);
    } catch (problem) {
      setError(problem instanceof ChangeSetError ? problem.message : "The change set could not be read.");
      return;
    }
    // What a tool had under way goes first, rather than being recorded half done.
    props.interrupt();
    if (!session.beginReview()) { setError("Branespace is busy with a file; try again when it is done."); return; }
    setError(undefined);
    setTicked(new Set(set.groups.map((_, index) => index)));
    setShowing(true);
    setReview({ set, source, match: matchNote(set, session.stored()), base: session.scene() });
  };
  const choose = async () => {
    const file = await session.chooseFile({ prompt: "Choose a change set in the Branespace dialog…", cancelled: "Choosing a change set cancelled." });
    if (!file) return;
    if (file.blob.size > MAX_CHANGES_BYTES) { setError("The change set is larger than 768 KiB."); props.onNotice(`${file.name} is too large.`); return; }
    begin(await file.blob.text(), file.name);
    props.onNotice(error() ?? `Review ${file.name}, then Apply.`);
  };
  const copy = () => {
    try {
      const text = session.describe();
      setCopied(copyText(text) ? `Copied ${text.length.toLocaleString("en-US")} characters.` : "This browser did not copy the text; export it from the File menu instead.");
    } catch {
      setCopied("The scene could not be described.");
    }
  };
  const back = () => { session.endReview(); setReview(undefined); };
  const toggle = (index: number) => setTicked((current) => {
    const next = new Set(current);
    if (next.has(index)) next.delete(index); else next.add(index);
    return next;
  });
  const apply = () => {
    const current = review(), result = outcome();
    if (!current || !result || result.applied === 0) return;
    const chosen = ticked();
    back();
    const { title } = current.set;
    session.apply(`Apply Changes: ${title.length > 60 ? `${title.slice(0, 59)}…` : title}`, (shown) => applyChanges(shown, current.set, chosen).scene, result.selection, { autoKey: false });
    props.onNotice(`Applied ${result.applied} of ${current.set.groups.length} groups of ${current.set.title}.`);
    props.onClose();
  };
  return <FloatingWindow title="Apply Changes" class="sb-changes" initial={{ x: 96, y: 72 }} onClose={props.onClose}
    footer={<Show when={review()} fallback={<>
      <Button variant="secondary" disabled={!props.canOpen} onClick={() => void choose()}>Choose File…</Button>
      <Button variant="primary" disabled={pasted().trim() === ""} onClick={() => begin(pasted(), "pasted text")}>Review</Button>
    </>}>
      <label class="sb-check sb-changes-show"><input type="checkbox" checked={showing()} onChange={(event) => setShowing(event.currentTarget.checked)} /><span>Show Result</span></label>
      <Button variant="secondary" onClick={back}>Back</Button>
      <Button variant="primary" disabled={!outcome()?.applied} onClick={apply}>Apply</Button>
    </Show>}>
    <Show when={review()} fallback={<>
      <p class="sb-dialog-note">Copy the scene's description for the agent, then paste the change set it writes here, or choose its file. Nothing changes until you press Apply.</p>
      <div class="sb-changes-copy">
        <Button variant="secondary" size="small" onClick={copy}>Copy Scene Description</Button>
        <Show when={copied()}><span class="sb-dialog-note" role="status">{copied()}</span></Show>
      </div>
      <textarea class="br-input sb-changes-paste" aria-label="Change set" rows="10" spellcheck={false} value={pasted()} onInput={(event) => { setPasted(event.currentTarget.value); setError(undefined); }} />
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
    </>}>{(current) => <>
      <h3 class="sb-changes-heading">{current().set.title}</h3>
      <p class="sb-dialog-note">{current().set.by ? `By ${current().set.by}, from ${current().source}.` : `From ${current().source}.`}<Show when={current().match}> {current().match}</Show></p>
      <For each={current().set.groups}>{(group, index) => {
        const state = () => outcome()!.groups[index()]!;
        return <section class="sb-changes-group" data-off={state().applied ? undefined : ""}>
          <label class="sb-check">
            <input type="checkbox" checked={ticked().has(index()) && state().reason === undefined} disabled={state().reason !== undefined} onChange={() => toggle(index())} />
            <span class="sb-changes-title">{group.title}</span>
          </label>
          <Show when={group.why}><p class="sb-dialog-note">{group.why}</p></Show>
          <Show when={state().reason}><p class="sb-form-error">{state().reason}</p></Show>
          <For each={state().flags}>{(flag) => <p class="sb-changes-flag">{flag}</p>}</For>
          <ul class="sb-changes-lines"><For each={state().lines}>{(line) => <li>{line}</li>}</For></ul>
        </section>;
      }}</For>
    </>}</Show>
  </FloatingWindow>;
}
