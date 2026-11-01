import { Button, Icon } from "@brane-uikit";
import { createSignal, createUniqueId, onCleanup, onMount, Show, type JSX } from "solid-js";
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
 * Escape inside it closes it, unless a field or a list in it takes the key. A press in it gives it the keyboard.
 */
export function FloatingWindow(props: FloatingWindowProps) {
  const titleId = `sb-floating-${createUniqueId()}`;
  const [position, setPosition] = createSignal(props.initial);
  // Sized by its content until the user resizes it.
  const [size, setSize] = createSignal<Size>();
  let root!: HTMLDivElement;
  const box = () => { const rect = root.getBoundingClientRect(); return { x: rect.left, y: rect.top, width: rect.width, height: rect.height }; };
  // The title bar always stays reachable, however small the Studio becomes, and the window within the frame.
  const keepInFrame = () => {
    const placed = moveRect({ ...position(), width: 0, height: 0 }, 0, 0);
    setPosition({ x: placed.x, y: placed.y });
    const sized = size();
    if (sized) { const fitted = resizeRect({ ...placed, ...sized }, "se", 0, 0); setSize({ width: fitted.width, height: fitted.height }); }
  };
  onMount(() => {
    setPosition(moveRect({ ...props.initial, width: 0, height: 0 }, 0, 0));
    window.addEventListener("resize", keepInFrame);
    // A press anywhere in the window gives it the keyboard unless what was pressed takes it: keys typed after a
    // click on a picture, a curve or a mark then reach the window, not the Studio, where Delete deletes objects.
    const take = () => { if (!root.contains(document.activeElement)) root.focus({ preventScroll: true }); };
    root.addEventListener("pointerdown", take, true);
    onCleanup(() => { window.removeEventListener("resize", keepInFrame); root.removeEventListener("pointerdown", take, true); });
  });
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
  return <div ref={root} class={`sb-floating ${props.class ?? ""}`} role="dialog" aria-modal="false" aria-labelledby={titleId} tabindex="-1"
    data-sized={size() ? "" : undefined} style={{ left: `${position().x}px`, top: `${position().y}px`, ...sizing() }}
    onKeyDown={(event) => {
      // A field puts its text back on Escape, and a list or a menu closes itself.
      if (event.key !== "Escape" || event.defaultPrevented) return;
      if ((event.target as Element).closest("input, textarea, select, [contenteditable], [role='listbox'], [role='menu']")) return;
      event.stopPropagation();
      props.onClose();
    }}>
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
