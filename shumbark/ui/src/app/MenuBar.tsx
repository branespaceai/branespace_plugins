import { Button, Icon } from "@brane-uikit";
import { Menubar } from "@kobalte/core/menubar";
import { For, Show, type JSX } from "solid-js";
import type { Menu, MenuItem } from "./menus";

/**
 * The main menu: File, Edit, View, Model, Animation, Materials, Rendering, Help; `tools` sits at its far end.
 * Kobalte's menu bar behaves like a desktop one: once a menu is open, moving the pointer over another title
 * opens that one, and the arrow keys move between menus.
 */
export function MenuBar(props: { menus: readonly Menu[]; tools?: JSX.Element }) {
  return <nav class="sb-menubar" aria-label="Main menu">
    <Menubar class="sb-menubar-menus">
      <For each={props.menus}>{(menu) =>
        <Menubar.Menu value={menu.id} placement="bottom-start" gutter={2}>
          <Menubar.Trigger as={Button} variant="quiet" size="small" class="sb-menubar-trigger" data-menu={menu.id}>{menu.label}</Menubar.Trigger>
          <Menubar.Portal>
            <Menubar.Content class="br-popup br-menu sb-menu" aria-label={menu.label}>
              <For each={menu.entries}>{(entry) => entry.kind === "separator"
                ? <Menubar.Separator class="br-menu-separator" />
                : <MenuItemView item={entry} />}</For>
            </Menubar.Content>
          </Menubar.Portal>
        </Menubar.Menu>}
      </For>
    </Menubar>
    {props.tools}
  </nav>;
}

/** Toggles and the active view are checkbox items, so assistive technology announces their state. */
function MenuItemView(props: { item: MenuItem }) {
  const content = () => <>
    <span class="sb-menu-check" aria-hidden="true">
      <Show when={props.item.checked !== undefined}><Menubar.ItemIndicator><Icon name="check" /></Menubar.ItemIndicator></Show>
    </span>
    <span class="sb-menu-label">{props.item.label}</span>
    <Show when={props.item.shortcut}><span class="sb-menu-shortcut">{props.item.shortcut}</span></Show>
  </>;
  return <Show when={props.item.checked !== undefined} fallback={
    <Menubar.Item class="br-menu-item sb-menu-item" data-item={props.item.id} disabled={!props.item.enabled}
      textValue={props.item.label} onSelect={() => props.item.run?.()}>{content()}</Menubar.Item>}>
    <Menubar.CheckboxItem class="br-menu-item sb-menu-item" data-item={props.item.id} disabled={!props.item.enabled}
      textValue={props.item.label} checked={props.item.checked} onChange={() => props.item.run?.()}>{content()}</Menubar.CheckboxItem>
  </Show>;
}
