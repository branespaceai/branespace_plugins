import { Button, Tabs } from "@brane-uikit";
import { createMemo, createSignal, For, Index, Show } from "solid-js";
import { TOOL_ICONS, type ToolIconName } from "./icons";
import type { ToolButton, ToolGroup } from "./bars";

/** One of the toolbars' icons, in the UIKit's icon box. */
export function ToolIcon(props: { name: ToolIconName }) {
  return <svg class="br-icon sb-tool-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width={1.5}
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <For each={TOOL_ICONS[props.name]}>{(d) => <path d={d} />}</For>
  </svg>;
}

type Help = (text: string | undefined) => void;

/**
 * A bar is one stop for Tab: the arrow keys (and Home and End) move between its buttons, and Tab comes back to
 * the button last used, or to the first one that can be pressed.
 */
function roving(orientation: "horizontal" | "vertical", buttons: () => readonly ToolButton[]) {
  const [current, setCurrent] = createSignal<string>();
  const stop = createMemo(() => {
    const usable = buttons().filter((item) => item.enabled);
    return (usable.find((item) => item.id === current()) ?? usable[0])?.id;
  });
  const [back, forward] = orientation === "horizontal" ? ["ArrowLeft", "ArrowRight"] : ["ArrowUp", "ArrowDown"];
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key !== back && event.key !== forward && event.key !== "Home" && event.key !== "End") return;
    const all = [...(event.currentTarget as HTMLElement).querySelectorAll<HTMLButtonElement>("button:not(:disabled)")];
    if (all.length === 0) return;
    const at = all.indexOf(document.activeElement as HTMLButtonElement);
    const next = event.key === "Home" ? 0 : event.key === "End" ? all.length - 1
      : (at + (event.key === back ? all.length - 1 : 1)) % all.length;
    all[next]!.focus();
    event.preventDefault();
  };
  const onFocusIn = (event: FocusEvent) => {
    const id = (event.target as HTMLElement).closest<HTMLElement>("[data-id]")?.dataset.id;
    if (id) setCurrent(id);
  };
  return { stop, onKeyDown, onFocusIn };
}

function BarButton(props: { item: ToolButton; stop: string | undefined; onHelp: Help }) {
  const hint = () => props.item.hint ?? props.item.label;
  return <Button variant="quiet" size="small" class="sb-bar-button" data-id={props.item.id}
    aria-label={props.item.label} title={props.item.shortcut ? `${props.item.label} (${props.item.shortcut})` : props.item.label}
    aria-pressed={props.item.pressed} data-active={props.item.pressed ? "" : undefined} disabled={!props.item.enabled}
    tabIndex={props.stop === props.item.id ? 0 : -1} onClick={() => props.item.run()}
    onPointerEnter={() => props.onHelp(hint())} onFocus={() => props.onHelp(hint())} onBlur={() => props.onHelp(undefined)}>
    <Show when={props.item.icon} fallback={<span class="sb-bar-text" aria-hidden="true">{props.item.text}</span>}>{(icon) => <ToolIcon name={icon()} />}</Show>
  </Button>;
}

/**
 * The status line under the menus: groups of the commands used all the time, each behind a handle that folds it
 * away and brings it back. The Windows group stands at the far end.
 */
export function StatusLine(props: { groups: readonly ToolGroup[]; onHelp: Help }) {
  const [folded, setFolded] = createSignal<ReadonlySet<string>>(new Set());
  const fold = (id: string) => setFolded((set) => { const next = new Set(set); if (!next.delete(id)) next.add(id); return next; });
  const bar = roving("horizontal", () => props.groups.flatMap((group) => (folded().has(group.id) ? [] : group.buttons)));
  return <div class="sb-status-line" role="toolbar" aria-label="Status line" onKeyDown={bar.onKeyDown} onFocusIn={bar.onFocusIn}
    onPointerLeave={() => props.onHelp(undefined)}>
    <Index each={props.groups}>{(group) => {
      const open = () => !folded().has(group().id);
      return <div class="sb-bar-group" role="group" aria-label={group().label} data-group={group().id}>
        <button type="button" class="sb-bar-handle" tabIndex={-1} aria-expanded={open()} data-folded={open() ? undefined : ""}
          aria-label={`${open() ? "Fold away" : "Show"} ${group().label}`} title={`${open() ? "Fold away" : "Show"} ${group().label}`}
          onClick={() => fold(group().id)} />
        <Show when={open()}>
          <Index each={group().buttons}>{(item) => <BarButton item={item()} stop={bar.stop()} onHelp={props.onHelp} />}</Index>
        </Show>
      </div>;
    }}</Index>
  </div>;
}

/** A row of buttons, or a column for the tool box, separated into its groups. */
function ButtonBar(props: { label: string; groups: readonly ToolGroup[]; orientation: "horizontal" | "vertical"; class: string; onHelp: Help }) {
  const bar = roving(props.orientation, () => props.groups.flatMap((group) => group.buttons));
  return <div class={props.class} role="toolbar" aria-label={props.label} aria-orientation={props.orientation}
    onKeyDown={bar.onKeyDown} onFocusIn={bar.onFocusIn} onPointerLeave={() => props.onHelp(undefined)}>
    <Index each={props.groups}>{(group) =>
      <div class="sb-bar-group" role="group" aria-label={group().label}>
        <Index each={group().buttons}>{(item) => <BarButton item={item()} stop={bar.stop()} onHelp={props.onHelp} />}</Index>
      </div>}
    </Index>
  </div>;
}

/** The shelf: a tab for each kind of work, each a row of buttons. */
export function Shelf(props: { tabs: readonly ToolGroup[]; onHelp: Help }) {
  const [tab, setTab] = createSignal(props.tabs[0]?.id ?? "");
  return <Tabs class="br-tabs sb-shelf" value={tab()} onChange={setTab}>
    <Tabs.List class="br-tab-list sb-shelf-tabs" aria-label="Shelves">
      <Index each={props.tabs}>{(shelf) => <Tabs.Trigger class="br-tab sb-shelf-tab" value={shelf().id}>{shelf().label}</Tabs.Trigger>}</Index>
      <Tabs.Indicator class="br-tab-indicator" />
    </Tabs.List>
    <Index each={props.tabs}>{(shelf) =>
      <Tabs.Content class="sb-shelf-content" value={shelf().id}>
        <ButtonBar label={`${shelf().label} shelf`} groups={[shelf()]} orientation="horizontal" class="sb-shelf-row" onHelp={props.onHelp} />
      </Tabs.Content>}
    </Index>
  </Tabs>;
}

/** The tool box down the viewports' left side. */
export function ToolBox(props: { groups: readonly ToolGroup[]; onHelp: Help }) {
  return <ButtonBar label="Tool box" groups={props.groups} orientation="vertical" class="sb-tool-box" onHelp={props.onHelp} />;
}
