import { Button, Tabs } from "@brane-uikit";
import { createMemo, createSignal, For, Index, Show, untrack } from "solid-js";
import { TOOL_ICONS, type ToolIconName } from "./icons";
import type { ToolButton, ToolGroup } from "./bars";
import { Tip, type TipPlacement } from "./Tip";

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

/**
 * Pressing a bar's button, handle or tab with the pointer leaves the keyboard focus where it was (in a viewport,
 * say), so the Studio's keys go on working; the keyboard reaches the bars with Tab. A field being typed in is left
 * first, so it commits its text before the button acts.
 */
const keepFocus = (event: MouseEvent) => {
  const typing = document.activeElement;
  if (typing instanceof HTMLInputElement || typing instanceof HTMLTextAreaElement || (typing instanceof HTMLElement && typing.isContentEditable)) typing.blur();
  event.preventDefault();
};
/** Whether `element` has the focus from the keyboard (a browser without :focus-visible counts every focus). */
const keyboardFocus = (element: Element) => { try { return element.matches(":focus-visible"); } catch { return true; } };

function BarButton(props: { item: ToolButton; stop: string | undefined; onHelp: Help; placement?: TipPlacement }) {
  const hint = () => props.item.hint ?? props.item.label;
  return <Tip as={Button} variant="quiet" size="small" class="sb-bar-button" data-id={props.item.id}
    tip={props.item.label} shortcut={props.item.shortcut} details={props.item.details} placement={props.placement}
    aria-label={props.item.label} aria-pressed={props.item.pressed} data-active={props.item.pressed ? "" : undefined} disabled={!props.item.enabled}
    tabIndex={props.stop === props.item.id ? 0 : -1} onMouseDown={keepFocus}
    // The help line gives way to what the button did, which the prompt then says.
    onClick={() => { props.onHelp(undefined); props.item.run(); }}
    onPointerEnter={() => props.onHelp(hint())} onFocus={(event: FocusEvent & { currentTarget: HTMLElement }) => { if (keyboardFocus(event.currentTarget)) props.onHelp(hint()); }}
    onBlur={() => props.onHelp(undefined)}>
    <Show when={props.item.icon} fallback={<span class="sb-bar-text" aria-hidden="true">{props.item.text}</span>}>{(icon) => <ToolIcon name={icon()} />}</Show>
  </Tip>;
}

/**
 * Groups of the status line: the commands used all the time, each behind a handle that folds it away and brings
 * it back, its buttons in two rows of squares (an odd group's last one centred across both). `end` marks the part that
 * stands at the far end of the band.
 */
export function StatusLine(props: { groups: readonly ToolGroup[]; label?: string; end?: boolean; onHelp: Help }) {
  const [folded, setFolded] = createSignal<ReadonlySet<string>>(new Set());
  const fold = (id: string) => setFolded((set) => { const next = new Set(set); if (!next.delete(id)) next.add(id); return next; });
  const bar = roving("horizontal", () => props.groups.flatMap((group) => (folded().has(group.id) ? [] : group.buttons)));
  return <div class="sb-status-line" role="toolbar" aria-label={props.label ?? "Status line"} data-end={props.end ? "" : undefined}
    onKeyDown={bar.onKeyDown} onFocusIn={bar.onFocusIn} onPointerLeave={() => props.onHelp(undefined)}>
    <Index each={props.groups}>{(group, index) => {
      const open = () => !folded().has(group().id);
      const label = () => `${open() ? "Fold away" : "Show"} ${group().label}`;
      return <div class="sb-bar-group" role="group" aria-label={group().label} data-group={group().id}
        style={{ "--sb-columns": String(Math.max(1, Math.ceil(group().buttons.length / 2))) }}>
        {/* With every group folded (or nothing to press), the first handle is the bar's stop for Tab. */}
        <Tip as="button" type="button" class="sb-bar-handle" tabIndex={index === 0 && bar.stop() === undefined ? 0 : -1} onMouseDown={keepFocus}
          aria-expanded={open()} data-folded={open() ? undefined : ""} aria-label={label()} tip={label()}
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
  // The tool box's tips stand beside it, over the viewports; the shelf's hang below it.
  const placement = props.orientation === "vertical" ? "right" : "bottom";
  return <div class={props.class} role="toolbar" aria-label={props.label} aria-orientation={props.orientation}
    onKeyDown={bar.onKeyDown} onFocusIn={bar.onFocusIn} onPointerLeave={() => props.onHelp(undefined)}>
    <Index each={props.groups}>{(group) =>
      <div class="sb-bar-group" role="group" aria-label={group().label}>
        <Index each={group().buttons}>{(item) => <BarButton item={item()} stop={bar.stop()} onHelp={props.onHelp} placement={placement} />}</Index>
      </div>}
    </Index>
  </div>;
}

/**
 * The bars under the menus, side by side on one band: the status line's groups, the shelf (its tabs over the
 * chosen tab's buttons) and the status line's far-end groups.
 */
export function TopBars(props: { status: readonly ToolGroup[]; shelf: readonly ToolGroup[]; onHelp: Help }) {
  const [tab, setTab] = createSignal(untrack(() => props.shelf[0]?.id) ?? "");
  const main = createMemo(() => props.status.filter((group) => !group.end));
  const end = createMemo(() => props.status.filter((group) => group.end));
  return <Tabs class="br-tabs sb-top-bars" value={tab()} onChange={setTab}>
    <StatusLine groups={main()} onHelp={props.onHelp} />
    <div class="sb-shelf">
      <Tabs.List class="br-tab-list sb-shelf-tabs" aria-label="Shelves">
        <Index each={props.shelf}>{(shelf) => <Tabs.Trigger class="br-tab sb-shelf-tab" value={shelf().id} onMouseDown={keepFocus}>{shelf().label}</Tabs.Trigger>}</Index>
        <Tabs.Indicator class="br-tab-indicator" />
      </Tabs.List>
      <Index each={props.shelf}>{(shelf) =>
        <Tabs.Content class="sb-shelf-content" value={shelf().id}>
          <ButtonBar label={`${shelf().label} shelf`} groups={[shelf()]} orientation="horizontal" class="sb-shelf-row" onHelp={props.onHelp} />
        </Tabs.Content>}
      </Index>
    </div>
    <Show when={end().length > 0}><StatusLine groups={end()} label="Windows" end onHelp={props.onHelp} /></Show>
  </Tabs>;
}

/** The tool box down the viewports' left side. */
export function ToolBox(props: { groups: readonly ToolGroup[]; onHelp: Help }) {
  return <ButtonBar label="Tool box" groups={props.groups} orientation="vertical" class="sb-tool-box" onHelp={props.onHelp} />;
}
