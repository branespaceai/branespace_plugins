import { Button, Icon } from "@brane-uikit";
import { createSignal, createUniqueId, onMount, Show, type JSX } from "solid-js";

export interface FloatingWindowProps {
  title: string;
  onClose(): void;
  /** Where the window first appears, in pixels from the Studio's top-left corner. */
  initial: { x: number; y: number };
  class?: string;
  footer?: JSX.Element;
  children: JSX.Element;
}

/**
 * A window that floats over the Studio without blocking it, as the classic editor windows did: the viewports
 * and panels stay in use while it is open. Drag the title bar to move it; Escape inside it closes it.
 */
export function FloatingWindow(props: FloatingWindowProps) {
  const titleId = `sb-floating-${createUniqueId()}`;
  const [position, setPosition] = createSignal(props.initial);
  let drag: { pointerId: number; dx: number; dy: number } | undefined;
  // The title bar always stays reachable, however small the Studio becomes.
  const keep = (x: number, y: number) => ({ x: Math.min(Math.max(0, x), Math.max(0, window.innerWidth - 120)), y: Math.min(Math.max(0, y), Math.max(0, window.innerHeight - 40)) });
  onMount(() => setPosition(keep(props.initial.x, props.initial.y)));
  const onPointerDown = (event: PointerEvent) => {
    if (event.button !== 0 || (event.target as Element).closest("button")) return;
    drag = { pointerId: event.pointerId, dx: event.clientX - position().x, dy: event.clientY - position().y };
    try { (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId); } catch { /* not capturable */ }
    event.preventDefault();
  };
  const onPointerMove = (event: PointerEvent) => {
    if (drag?.pointerId === event.pointerId) setPosition(keep(event.clientX - drag.dx, event.clientY - drag.dy));
  };
  const onPointerUp = (event: PointerEvent) => { if (drag?.pointerId === event.pointerId) drag = undefined; };
  return <div class={`sb-floating ${props.class ?? ""}`} role="dialog" aria-modal="false" aria-labelledby={titleId}
    // A tall window ends above the Studio's bottom edge and scrolls its body instead.
    style={{ left: `${position().x}px`, top: `${position().y}px`, "max-height": `calc(100vh - ${position().y + 8}px)` }}
    onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); props.onClose(); } }}>
    <header class="sb-floating-header" onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={onPointerUp}>
      <h2 id={titleId} class="sb-floating-title">{props.title}</h2>
      <Button variant="quiet" size="small" class="br-icon-button sb-floating-close" aria-label={`Close ${props.title}`} onClick={() => props.onClose()}>
        <Icon name="close" />
      </Button>
    </header>
    <div class="sb-floating-body">{props.children}</div>
    {/* The footer prop is read once: each read of a JSX prop makes its elements again. */}
    <Show when={props.footer}>{(footer) => <footer class="sb-floating-footer">{footer()}</footer>}</Show>
  </div>;
}
