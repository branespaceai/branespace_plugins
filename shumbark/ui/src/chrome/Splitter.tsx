import { createSignal, type JSX } from "solid-js";

export interface SplitterProps {
  /** "vertical" for a bar between areas side by side (it moves sideways), "horizontal" for one between stacked areas. */
  orientation: "vertical" | "horizontal";
  label: string;
  /** Where the bar stands, in pixels: the size of the area it resizes. */
  value: number;
  min: number;
  max: number;
  /** 1 when dragging right or down makes the value larger, -1 when it makes it smaller (an area right of the bar). */
  direction?: 1 | -1;
  onChange(value: number): void;
  /** A double-click: back to where the bar stood at first. */
  onReset?(): void;
  class?: string;
  style?: JSX.CSSProperties;
}

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/**
 * A bar to drag between two areas, as window splitters are: a separator that the arrow keys move too (Shift for
 * bigger steps, Home and End to the limits) and a double-click puts back.
 */
export function Splitter(props: SplitterProps) {
  const [dragging, setDragging] = createSignal(false);
  let drag: { pointerId: number; from: number; value: number } | undefined;
  const along = (event: PointerEvent) => (props.orientation === "vertical" ? event.clientX : event.clientY);
  const set = (value: number) => props.onChange(clamp(value, props.min, Math.max(props.min, props.max)));
  const onPointerDown = (event: PointerEvent) => {
    if (event.button !== 0) return;
    event.preventDefault();
    event.stopPropagation();
    drag = { pointerId: event.pointerId, from: along(event), value: props.value };
    setDragging(true);
    try { (event.currentTarget as Element).setPointerCapture(event.pointerId); } catch { /* not capturable */ }
  };
  const onPointerMove = (event: PointerEvent) => {
    if (drag?.pointerId === event.pointerId) set(drag.value + (along(event) - drag.from) * (props.direction ?? 1));
  };
  const end = (event: PointerEvent) => {
    if (drag?.pointerId !== event.pointerId) return;
    drag = undefined;
    setDragging(false);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const step = event.shiftKey ? 50 : 10;
    const [back, forward] = props.orientation === "vertical" ? ["ArrowLeft", "ArrowRight"] : ["ArrowUp", "ArrowDown"];
    const sign = props.direction ?? 1;
    if (event.key === back) set(props.value - step * sign);
    else if (event.key === forward) set(props.value + step * sign);
    else if (event.key === "Home") set(props.min);
    else if (event.key === "End") set(props.max);
    else return;
    event.preventDefault();
    event.stopPropagation();
  };
  return <div class={`sb-splitter ${props.class ?? ""}`} role="separator" tabIndex={0} aria-label={props.label}
    aria-orientation={props.orientation} aria-valuenow={Math.round(props.value)} aria-valuemin={Math.round(props.min)} aria-valuemax={Math.round(props.max)}
    data-orientation={props.orientation} data-dragging={dragging() ? "" : undefined} style={props.style}
    onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={end} onPointerCancel={end}
    onDblClick={() => props.onReset?.()} onKeyDown={onKeyDown} />;
}
