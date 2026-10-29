import { Button } from "@brane-uikit";
import { DialogWindow } from "./frames";
import { createMemo, createSignal, For, Show } from "solid-js";

/** An object to list; `depth` is how deep it hangs, for Display Subtree, which lists the entries in the order given. */
export interface NameEntry { readonly id: string; readonly name: string; readonly kind: string; readonly depth?: number }

/** Rows drawn at once; a filter narrows a longer list. */
const MAX_ROWS = 2000;

/**
 * Select objects from an alphabetical list of names, with a filter and All, None and Invert for the listed ones.
 * Display Subtree lists them as they hang instead, each under its parent; it starts on once anything is linked.
 */
export function SelectByNameDialog(props: { entries: readonly NameEntry[]; selected: readonly string[]; onSelect(ids: string[]): void; onClose(): void }) {
  const [filter, setFilter] = createSignal("");
  const [chosen, setChosen] = createSignal<ReadonlySet<string>>(new Set(props.selected));
  const [subtree, setSubtree] = createSignal(props.entries.some((entry) => (entry.depth ?? 0) > 0));
  const sorted = [...props.entries].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" }));
  const matching = createMemo(() => {
    const text = filter().trim().toLocaleLowerCase();
    const listed = subtree() ? props.entries : sorted;
    return text ? listed.filter((entry) => entry.name.toLocaleLowerCase().includes(text)) : listed;
  });
  const indent = (entry: NameEntry) => (subtree() && entry.depth ? { "padding-inline-start": `${Math.min(entry.depth, 12) * 12}px` } : {});
  const update = (change: (next: Set<string>) => void) => setChosen((current) => { const next = new Set(current); change(next); return next; });
  const toggle = (next: Set<string>, id: string) => { if (next.has(id)) next.delete(id); else next.add(id); };
  return <DialogWindow title="Select Objects" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" onClick={() => props.onSelect(sorted.filter((entry) => chosen().has(entry.id)).map((entry) => entry.id))}>Select</Button>
    </>}>
    <div class="sb-form">
      <input class="br-input" type="search" aria-label="Filter by name" placeholder="Filter by name" value={filter()}
        onInput={(event) => setFilter(event.currentTarget.value)} />
      <ul class="sb-name-list" aria-label="Objects">
        <For each={matching().slice(0, MAX_ROWS)} fallback={<li class="sb-panel-note">No objects match.</li>}>{(entry) =>
          <li style={indent(entry)}><label class="sb-check">
            <input type="checkbox" checked={chosen().has(entry.id)} onChange={() => update((next) => toggle(next, entry.id))} />
            <span class="sb-name-entry">{entry.name}</span><span class="sb-name-kind">{entry.kind}</span>
          </label></li>}
        </For>
      </ul>
      <Show when={matching().length > MAX_ROWS}>
        <p class="sb-dialog-note">Showing {MAX_ROWS} of {matching().length} objects; type to narrow the list.</p>
      </Show>
      <label class="sb-check"><input type="checkbox" checked={subtree()} onChange={(event) => setSubtree(event.currentTarget.checked)} /><span>Display Subtree</span></label>
      <div class="sb-name-actions">
        <Button variant="quiet" size="small" onClick={() => update((next) => { for (const entry of matching()) next.add(entry.id); })}>All</Button>
        <Button variant="quiet" size="small" onClick={() => update((next) => { for (const entry of matching()) next.delete(entry.id); })}>None</Button>
        <Button variant="quiet" size="small" onClick={() => update((next) => { for (const entry of matching()) toggle(next, entry.id); })}>Invert</Button>
      </div>
    </div>
  </DialogWindow>;
}
