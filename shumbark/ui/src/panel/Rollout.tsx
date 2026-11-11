import { createSignal, Show, type JSX } from "solid-js";

/** A Command Panel rollout: a titled bar that opens and closes the section under it, open unless `closed` says otherwise. */
export function Rollout(props: { title: string; closed?: boolean; children: JSX.Element }) {
  const [open, setOpen] = createSignal(!props.closed);
  return <section class="sb-rollout">
    <button type="button" class="sb-rollout-header" aria-expanded={open()} onClick={() => setOpen(!open())}>
      <span class="sb-rollout-sign" aria-hidden="true">{open() ? "−" : "+"}</span>{props.title}
    </button>
    <Show when={open()}><div class="sb-rollout-body">{props.children}</div></Show>
  </section>;
}
