import { Tooltip } from "@brane-uikit";
import type { PolymorphicProps } from "@kobalte/core/polymorphic";
import type { TooltipTriggerProps } from "@kobalte/core/tooltip";
import { createSignal, For, Show, splitProps, type JSX, type ValidComponent } from "solid-js";

export type TipPlacement = "top" | "bottom" | "left" | "right";

export interface TipOptions {
  /** What the element is or does, shown the moment the pointer rests on it or the keyboard reaches it; none without it. */
  tip: string | undefined;
  /** Its key, shown after the text. */
  shortcut?: string;
  /** More ways to use it (pointer gestures, say), a line each under the text. */
  details?: readonly string[];
  placement?: TipPlacement;
}

type Handler = JSX.EventHandlerUnion<HTMLElement, PointerEvent> | undefined;
const call = (handler: Handler, event: PointerEvent & { currentTarget: HTMLElement; target: Element }) => {
  if (typeof handler === "function") handler(event);
  else if (handler) handler[0](handler[1], event);
};

/**
 * The element `as` names, with a Kobalte tooltip in the UIKit's look in place of the browser's own title, which
 * waits a second or more: it opens at once and closes as the pointer leaves, presses or the element is used.
 */
export function Tip<T extends ValidComponent = "button">(props: PolymorphicProps<T, TooltipTriggerProps<T> & TipOptions>) {
  const [local, rest] = splitProps(props as TooltipTriggerProps & TipOptions & { onPointerDown?: Handler; children?: JSX.Element },
    ["tip", "shortcut", "details", "placement", "onPointerDown", "children"]);
  const [open, setOpen] = createSignal(false);
  return <Tooltip open={open()} onOpenChange={setOpen} disabled={!local.tip} openDelay={0} closeDelay={0} ignoreSafeArea
    placement={local.placement ?? "bottom"} gutter={6}>
    <Tooltip.Trigger {...rest} onPointerDown={(event: PointerEvent & { currentTarget: HTMLElement; target: Element }) => {
      setOpen(false);
      call(local.onPointerDown, event);
    }}>{local.children}</Tooltip.Trigger>
    <Tooltip.Portal>
      <Tooltip.Content class="br-tooltip sb-tip">
        <span class="sb-tip-text">{local.tip}<Show when={local.shortcut}>{(shortcut) => <kbd class="sb-tip-key">{shortcut()}</kbd>}</Show></span>
        <Show when={local.details?.length}>
          <ul class="sb-tip-details"><For each={local.details}>{(line) => <li>{line}</li>}</For></ul>
        </Show>
      </Tooltip.Content>
    </Tooltip.Portal>
  </Tooltip>;
}
