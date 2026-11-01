import { DialogWindow as UikitDialogWindow, type DialogWindowProps } from "@brane-uikit";
import { For, onCleanup, onMount } from "solid-js";

/** A window's edges and corners, by compass point. */
export type Edge = "n" | "s" | "e" | "w" | "ne" | "nw" | "se" | "sw";
export const EDGES: readonly Edge[] = ["n", "s", "e", "w", "ne", "nw", "se", "sw"];

export interface Rect { readonly x: number; readonly y: number; readonly width: number; readonly height: number }
export interface Size { readonly width: number; readonly height: number }

/** The smallest a window may be made: room for its title bar and a few lines. */
export const MIN_WINDOW: Size = { width: 240, height: 120 };

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));
const frame = (): Size => ({ width: window.innerWidth, height: window.innerHeight });

/**
 * The window after its `edge` was dragged by (dx, dy): the opposite edges stay put, it is never smaller than
 * `min`, and it stays inside `bounds` (the Studio's frame).
 */
export function resizeRect(start: Rect, edge: Edge, dx: number, dy: number, min: Size = MIN_WINDOW, bounds: Size = frame()): Rect {
  let { x, y, width, height } = start;
  const right = x + width, bottom = y + height;
  if (edge.includes("e")) width = clamp(width + dx, min.width, bounds.width - x);
  if (edge.includes("s")) height = clamp(height + dy, min.height, bounds.height - y);
  if (edge.includes("w")) { x = clamp(x + dx, 0, right - min.width); width = right - x; }
  if (edge.includes("n")) { y = clamp(y + dy, 0, bottom - min.height); height = bottom - y; }
  return { x, y, width, height };
}

/** The window moved by (dx, dy), its title bar kept in the frame. */
export function moveRect(start: Rect, dx: number, dy: number, bounds: Size = frame()): Rect {
  return { ...start, x: clamp(start.x + dx, 0, Math.max(0, bounds.width - 120)), y: clamp(start.y + dy, 0, Math.max(0, bounds.height - 40)) };
}

/** Follows a press of the primary button to its release or a lost capture, the pointer captured by `element`, reporting how far it went. */
export function follow(event: PointerEvent, element: Element, moved: (dx: number, dy: number) => void) {
  const { pointerId, clientX, clientY } = event;
  try { element.setPointerCapture(pointerId); } catch { /* not capturable; moves still arrive while over it */ }
  const move = (next: PointerEvent) => { if (next.pointerId === pointerId) moved(next.clientX - clientX, next.clientY - clientY); };
  const end = (next: PointerEvent) => {
    if (next.pointerId !== pointerId) return;
    element.removeEventListener("pointermove", move as EventListener);
    element.removeEventListener("pointerup", end as EventListener);
    element.removeEventListener("pointercancel", end as EventListener);
    element.removeEventListener("lostpointercapture", end as EventListener);
  };
  element.addEventListener("pointermove", move as EventListener);
  element.addEventListener("pointerup", end as EventListener);
  element.addEventListener("pointercancel", end as EventListener);
  // The pointer taken elsewhere ends the drag as a release would, so that the window does not follow it on.
  element.addEventListener("lostpointercapture", end as EventListener);
}

/** Thin handles along a window's edges and corners, under the pointer's resize cursors. */
export function ResizeHandles(props: { onStart(edge: Edge, event: PointerEvent): void }) {
  return <For each={EDGES}>{(edge) =>
    <div class="sb-resize" data-edge={edge} aria-hidden="true" onPointerDown={(event) => {
      if (event.button !== 0) return;
      event.preventDefault();
      event.stopPropagation();
      props.onStart(edge, event);
    }} />}
  </For>;
}

const rectOf = (element: Element): Rect => { const box = element.getBoundingClientRect(); return { x: box.left, y: box.top, width: box.width, height: box.height }; };

/**
 * The UIKit's modal window, which here moves by its title bar and resizes from any edge or corner as a desktop
 * dialog does. It opens centred; once moved or resized it keeps its place and size until it closes.
 */
export function DialogWindow(props: DialogWindowProps) {
  let content: HTMLDivElement | undefined;
  /** Where the window was put once moved or resized; until then the UIKit centres it. */
  let placed: Rect | undefined;
  const place = (rect: Rect) => {
    if (!content) return;
    placed = rect;
    Object.assign(content.style, { position: "fixed", left: `${rect.x}px`, top: `${rect.y}px`, width: `${rect.width}px`, height: `${rect.height}px`, maxHeight: "none", margin: "0" });
  };
  // A frame that grows smaller takes a moved or resized window along, its title bar in reach.
  const keep = () => { if (placed) place(resizeRect(moveRect(placed, 0, 0), "se", 0, 0)); };
  onMount(() => { window.addEventListener("resize", keep); onCleanup(() => window.removeEventListener("resize", keep)); });
  const resize = (edge: Edge, event: PointerEvent) => {
    if (!content) return;
    const start = rectOf(content);
    follow(event, event.currentTarget as Element, (dx, dy) => place(resizeRect(start, edge, dx, dy)));
  };
  // The title bar moves the window, except where it holds a button.
  const move = (event: PointerEvent) => {
    const target = event.target as Element;
    if (!content || event.button !== 0 || !target.closest(".br-dialog-window__header") || target.closest("button, input, select, textarea, a, .sb-resize")) return;
    event.preventDefault();
    const start = rectOf(content);
    follow(event, target.closest(".br-dialog-window__header")!, (dx, dy) => place(moveRect(start, dx, dy)));
  };
  return <UikitDialogWindow {...props} class={`sb-dialog ${props.class ?? ""}`}
    ref={(element) => { content = element; element.addEventListener("pointerdown", move); props.ref?.(element); }}
    // The handles sit in the header's actions, the only slot outside the scrolling body; they place themselves along the window's edges.
    headerActions={<><ResizeHandles onStart={resize} />{props.headerActions}</>} />;
}
