import { applyTheme, Button, themeDefaults } from "@brane-uikit";
import { For, Show, type JSX } from "solid-js";
import { render } from "solid-js/web";
import type { SubjectStore } from "./subject";

export type FactRow = [label: string, value: string, tone?: "changed" | "muted"];

/** Shared chrome of a Cutroom mini-app: eyebrow, record title, status line and the host-facing footer. */
export function Frame(props: { eyebrow: string; title: string; label: string; badge?: JSX.Element; store: SubjectStore<unknown>; actions?: JSX.Element; children: JSX.Element }) {
  const context = () => props.store.context();
  return <main class="ctx" aria-label={props.label}>
    <header class="ctx-head">
      <p class="ctx-eyebrow">{props.eyebrow}</p>
      <div class="ctx-title-row"><h1 class="ctx-title">{props.title}</h1>{props.badge}</div>
      <p class="ctx-meta ctx-mono">{context() ? `Revision ${context()!.record.revision} · changed ${when(context()!.record.changed_at)}` : "Waiting for the record"}</p>
    </header>
    {props.children}
    <footer class="ctx-foot">
      <div class="ctx-actions">{props.actions}<Button variant="quiet" size="small" disabled={props.store.busy() || !props.store.connected()} onClick={() => void props.store.load(true)}>Reload latest</Button></div>
      <p class="ctx-status" classList={{ "br-error": props.store.status().error }} role="status" aria-live="polite">{props.store.status().text}</p>
    </footer>
  </main>;
}
export function Facts(props: { rows: FactRow[]; label: string }) {
  return <dl class="ctx-facts" aria-label={props.label}>
    <For each={props.rows}>{([label, value, tone]) => <div class="ctx-fact" classList={{ "ctx-fact-changed": tone === "changed", "ctx-fact-muted": tone === "muted" }}><dt>{label}</dt><dd>{value}</dd></div>}</For>
  </dl>;
}
export function Tags(props: { tags: string[] }) {
  return <Show when={props.tags.length} fallback={<span class="ctx-muted">No tags</span>}>
    <ul class="ctx-tags" aria-label="Tags"><For each={props.tags}>{(tag) => <li class="ctx-tag">{tag}</li>}</For></ul>
  </Show>;
}
export function Section(props: { title: string; aside?: JSX.Element; children: JSX.Element }) {
  return <section class="ctx-section"><header class="ctx-section-head"><h2>{props.title}</h2>{props.aside}</header>{props.children}</section>;
}
export function when(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}
export function bytes(value: number | null): string {
  if (value === null) return "Not set";
  if (value < 1024) return `${value} B`;
  if (value < 1048576) return `${(value / 1024).toFixed(1)} KB`;
  if (value < 1073741824) return `${(value / 1048576).toFixed(1)} MB`;
  return `${(value / 1073741824).toFixed(2)} GB`;
}
export function clock(ms: number | null): string {
  if (ms === null) return "Not set";
  const total = Math.round(ms / 1000);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  return `${hours ? `${hours}:${String(minutes).padStart(2, "0")}` : minutes}:${String(seconds).padStart(2, "0")}`;
}
export function caption(value: string): string { return value.replaceAll("_", " ").replace(/^./, (char) => char.toUpperCase()); }

/** Mounts a mini-app into the fixed frame host's root once the document is ready; disposes on page hide. */
export function mountView(bridge: { dispose(): void }, view: () => JSX.Element): void {
  applyTheme(document.documentElement, themeDefaults);
  let dispose: (() => void) | undefined;
  function mount() {
    const root = document.getElementById("branespace-plugin-root") ?? document.body;
    root.replaceChildren();
    dispose = render(view, root);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, { once: true });
  else mount();
  window.addEventListener("pagehide", () => { dispose?.(); bridge.dispose(); }, { once: true });
}
