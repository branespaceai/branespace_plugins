import { KEY_STEP_LARGE_PX, KEY_STEP_PX } from "../app/layout";

export interface SplitterProps {
  /** A vertical separator sits between columns and moves left or right. */
  orientation: "vertical" | "horizontal";
  label: string;
  value: number;
  min: number;
  max: number;
  /** When the panel grows against the drag direction (a right-hand or bottom panel), deltas are inverted. */
  invert?: boolean;
  collapsed?: boolean;
  onDragStart: () => void;
  /** Total movement since the drag started, already signed towards "grow". */
  onDrag: (delta: number) => void;
  onDragEnd: () => void;
  /** Keyboard nudges, signed towards "grow". */
  onStep: (delta: number) => void;
  onReset: () => void;
  onToggle: () => void;
}

/** A draggable, keyboard-operable divider between two frames. */
export function Splitter(props: SplitterProps) {
  const sign = () => (props.invert ? -1 : 1);
  function startDrag(event: PointerEvent) {
    if (event.button !== 0) return;
    event.preventDefault();
    const origin = props.orientation === "vertical" ? event.clientX : event.clientY;
    const target = event.currentTarget as HTMLElement;
    target.setPointerCapture?.(event.pointerId);
    target.classList.add("studio-splitter-active");
    props.onDragStart();
    const move = (moveEvent: PointerEvent) => {
      const position = props.orientation === "vertical" ? moveEvent.clientX : moveEvent.clientY;
      props.onDrag((position - origin) * sign());
    };
    const up = () => {
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up);
      target.classList.remove("studio-splitter-active");
      props.onDragEnd();
    };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
  }
  function onKey(event: KeyboardEvent) {
    const grow = props.orientation === "vertical" ? (props.invert ? "ArrowLeft" : "ArrowRight") : (props.invert ? "ArrowUp" : "ArrowDown");
    const shrink = props.orientation === "vertical" ? (props.invert ? "ArrowRight" : "ArrowLeft") : (props.invert ? "ArrowDown" : "ArrowUp");
    const step = event.shiftKey ? KEY_STEP_LARGE_PX : KEY_STEP_PX;
    if (event.key === grow) props.onStep(step);
    else if (event.key === shrink) props.onStep(-step);
    else if (event.key === "Home") props.onStep(-Number.MAX_SAFE_INTEGER);
    else if (event.key === "End") props.onStep(Number.MAX_SAFE_INTEGER);
    else if (event.key === "Enter") props.onToggle();
    else return;
    event.preventDefault();
  }
  return <div class="studio-splitter" classList={{ "studio-splitter-vertical": props.orientation === "vertical", "studio-splitter-horizontal": props.orientation === "horizontal", "studio-splitter-collapsed": props.collapsed === true }}
    role="separator" tabindex="0" aria-label={props.label} aria-orientation={props.orientation} aria-valuemin={props.min} aria-valuemax={props.max} aria-valuenow={props.value}
    title={`${props.label}: drag to resize, double-click to reset, Enter to ${props.collapsed ? "expand" : "collapse"}`}
    onPointerDown={startDrag} onDblClick={props.onReset} onKeyDown={onKey}>
    <span class="studio-splitter-grip" aria-hidden="true" />
  </div>;
}
