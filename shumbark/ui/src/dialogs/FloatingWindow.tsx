import { Button, Icon } from "@brane-uikit";
import { createSignal, createUniqueId, onMount, Show, type JSX } from "solid-js";
import { follow, moveRect, resizeRect, ResizeHandles, type Edge, type Size } from "./frames";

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
 * and panels stay in use while it is open. Drag the title bar to move it and any edge or corner to resize it;
 * Escape inside it closes it.
 */
export function FloatingWindow(props: FloatingWindowProps) {
  const titleId = `sb-floating-${createUniqueId()}`;
  const [position, setPosition] = createSignal(props.initial);
  // Sized by its content until the user resizes it.
  const [size, setSize] = createSignal<Size>();
  let root!: HTMLDivElement;
  const box = () => { const rect = root.getBoundingClientRect(); return { x: rect.left, y: rect.top, width: rect.width, height: rect.height }; };
  // The title bar always stays reachable, however small the Studio becomes.
  onMount(() => setPosition(moveRect({ ...props.initial, width: 0, height: 0 }, 0, 0)));
  const onPointerDown = (event: PointerEvent) => {
    if (event.button !== 0 || (event.target as Element).closest("button")) return;
    event.preventDefault();
    const start = box();
    follow(event, event.currentTarget as Element, (dx, dy) => { const { x, y } = moveRect(start, dx, dy); setPosition({ x, y }); });
  };
  const resize = (edge: Edge, event: PointerEvent) => {
    const start = box();
    follow(event, event.currentTarget as Element, (dx, dy) => {
      const next = resizeRect(start, edge, dx, dy);
      setPosition({ x: next.x, y: next.y });
      setSize({ width: next.width, height: next.height });
    });
  };
  const sizing = (): JSX.CSSProperties => {
    const sized = size();
    // Until then a tall window ends above the Studio's bottom edge and scrolls its body instead.
    return sized ? { width: `${sized.width}px`, height: `${sized.height}px`, "max-height": "none" } : { "max-height": `calc(100vh - ${position().y + 8}px)` };
  };
  return <div ref={root} class={`sb-floating ${props.class ?? ""}`} role="dialog" aria-modal="false" aria-labelledby={titleId}
    data-sized={size() ? "" : undefined} style={{ left: `${position().x}px`, top: `${position().y}px`, ...sizing() }}
    onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); props.onClose(); } }}>
    <ResizeHandles onStart={resize} />
    <header class="sb-floating-header" onPointerDown={onPointerDown}>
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
