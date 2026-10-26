import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { For, Show, type JSX } from "solid-js";
import type { Menu, MenuItem } from "./menus";

/** The main menu: File, Edit, View, Model, Animation, Materials, Rendering, Help; `tools` sits at its far end. */
export function MenuBar(props: { menus: readonly Menu[]; tools?: JSX.Element }) {
  return <nav class="sb-menubar" aria-label="Main menu">
    <For each={props.menus}>{(menu) =>
      <DropdownMenu placement="bottom-start" gutter={2}>
        <DropdownMenu.Trigger as={Button} variant="quiet" size="small" class="sb-menubar-trigger" data-menu={menu.id}>{menu.label}</DropdownMenu.Trigger>
        <DropdownMenu.Portal>
          <DropdownMenu.Content class="br-popup br-menu sb-menu" aria-label={menu.label}>
            <For each={menu.entries}>{(entry) => entry.kind === "separator"
              ? <DropdownMenu.Separator class="br-menu-separator" />
              : <MenuItemView item={entry} />}</For>
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu>}
    </For>
    {props.tools}
  </nav>;
}

/** Toggles and the active view are checkbox items, so assistive technology announces their state. */
function MenuItemView(props: { item: MenuItem }) {
  const content = () => <>
    <span class="sb-menu-check" aria-hidden="true">
      <Show when={props.item.checked !== undefined}><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></Show>
    </span>
    <span class="sb-menu-label">{props.item.label}</span>
    <Show when={props.item.shortcut}><span class="sb-menu-shortcut">{props.item.shortcut}</span></Show>
  </>;
  return <Show when={props.item.checked !== undefined} fallback={
    <DropdownMenu.Item class="br-menu-item sb-menu-item" data-item={props.item.id} disabled={!props.item.enabled}
      textValue={props.item.label} onSelect={() => props.item.run?.()}>{content()}</DropdownMenu.Item>}>
    <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" data-item={props.item.id} disabled={!props.item.enabled}
      textValue={props.item.label} checked={props.item.checked} onChange={() => props.item.run?.()}>{content()}</DropdownMenu.CheckboxItem>
  </Show>;
}
