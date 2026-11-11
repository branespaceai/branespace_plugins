import { createEffect, createSignal, on, onCleanup } from "solid-js";
import { Tip } from "../chrome/Tip";

export type SpinnerDrag = { readonly phase: "start" } | { readonly phase: "move"; readonly value: number } | { readonly phase: "end"; readonly keep: boolean };

export interface SpinnerProps {
  label: string;
  value: number;
  min: number;
  max: number;
  integer?: boolean;
  /** Change per pixel dragged, and per arrow click for lengths; Ctrl makes it ten times faster, Alt ten times slower. */
  rate: number;
  /** What a right-click on the arrows sets: zero unless given. */
  reset?: number;
  disabled?: boolean;
  /** Whether the value has a key at the current frame, which the classic spinners marked in red. */
  keyed?: boolean;
  /** A typed value, an arrow click or a reset: one change. */
  onCommit(value: number): void;
  /** A drag on the arrows: live values, then kept or dropped together. Without it, every value is committed. */
  onDrag?(drag: SpinnerDrag): void;
}

/** Pixels the pointer moves on the arrows before a press becomes a drag. */
const DRAG_PIXELS = 2;

export const formatSpinner = (value: number, integer?: boolean) => (integer ? String(Math.round(value)) : String(Number(value.toPrecision(6))));
const speed = (event: { ctrlKey: boolean; altKey: boolean }) => (event.ctrlKey ? 10 : event.altKey ? 0.1 : 1);

/**
 * A numeric field with spinner arrows in the classic style: click an arrow to step, drag up or down on the
 * arrows to change the value continuously, right-click them to reset (to zero, or the nearest allowed value).
 */
export function Spinner(props: SpinnerProps) {
  const [text, setText] = createSignal(formatSpinner(props.value, props.integer));
  let editing = false;
  // A field the panel takes away while it has the focus still gets its blur, with its text out of date: it commits nothing.
  let gone = false;
  let press: { pointerId: number; y: number; start: number; direction: 1 | -1; dragging: boolean } | undefined;
  createEffect(on(() => props.value, (value) => { if (!editing) setText(formatSpinner(value, props.integer)); }));

  const fit = (value: number) => Math.min(props.max, Math.max(props.min, props.integer ? Math.round(value) : value));
  const commit = (value: number) => { const fitted = fit(value); if (fitted !== props.value) props.onCommit(fitted); };
  const commitText = () => {
    editing = false;
    const raw = text().trim();
    const value = Number(raw);
    setText(formatSpinner(props.value, props.integer));
    if (raw !== "" && Number.isFinite(value)) commit(value);
  };
  const endDrag = (keep: boolean) => {
    const current = press;
    press = undefined;
    window.removeEventListener("keydown", onEscape, true);
    if (current?.dragging) props.onDrag?.({ phase: "end", keep });
  };
  const onEscape = (event: KeyboardEvent) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    endDrag(false);
  };
  onCleanup(() => { gone = true; endDrag(false); });

  const onPointerDown = (event: PointerEvent & { currentTarget: HTMLElement }) => {
    if (props.disabled) return;
    if (event.button === 2) {
      event.preventDefault();
      return commit(fit(props.reset ?? 0));
    }
    if (event.button !== 0) return;
    event.preventDefault();
    const box = event.currentTarget.getBoundingClientRect();
    press = { pointerId: event.pointerId, y: event.clientY, start: props.value, direction: event.clientY < box.top + box.height / 2 ? 1 : -1, dragging: false };
    event.currentTarget.setPointerCapture?.(event.pointerId);
    window.addEventListener("keydown", onEscape, true);
  };
  const onPointerMove = (event: PointerEvent) => {
    if (!press || event.pointerId !== press.pointerId) return;
    // A right-click during a drag arrives as a move with the second button added; it drops the drag.
    if (press.dragging && event.buttons & 2) return endDrag(false);
    const dy = press.y - event.clientY;
    if (!press.dragging) {
      if (Math.abs(dy) < DRAG_PIXELS) return;
      press.dragging = true;
      props.onDrag?.({ phase: "start" });
    }
    const rate = props.integer ? 0.25 : props.rate;
    const value = fit(press.start + dy * rate * speed(event));
    if (props.onDrag) props.onDrag({ phase: "move", value });
    else commit(value);
  };
  const onPointerUp = (event: PointerEvent) => {
    if (!press || event.pointerId !== press.pointerId) return;
    const { dragging, direction } = press;
    if (dragging) return endDrag(true);
    endDrag(false);
    commit(props.value + direction * (props.integer ? 1 : props.rate * speed(event)));
  };

  return <div class="sb-spinner" data-disabled={props.disabled ? "" : undefined} data-keyed={props.keyed ? "" : undefined}>
    <label class="sb-spinner-label">
      <span>{props.label}</span>
      <input class="br-input sb-spinner-input" type="text" inputmode="decimal" role="spinbutton" disabled={props.disabled}
        aria-valuenow={props.value} aria-valuemin={props.min} aria-valuemax={props.max} value={text()}
        onFocus={() => { editing = true; }} onInput={(event) => setText(event.currentTarget.value)} onBlur={() => { if (!gone) commitText(); }}
        onKeyDown={(event) => {
          if (event.key === "Enter") { event.preventDefault(); commitText(); editing = true; }
          else if (event.key === "Escape") { setText(formatSpinner(props.value, props.integer)); event.currentTarget.blur(); }
          else if (event.key === "ArrowUp" || event.key === "ArrowDown") {
            event.preventDefault();
            commit(props.value + (event.key === "ArrowUp" ? 1 : -1) * (props.integer ? 1 : props.rate * speed(event)));
          }
        }} />
    </label>
    <Tip as="span" class="sb-spinner-arrows" aria-hidden="true" tip="Click to step, drag to change, right-click to reset"
      onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}
      onPointerCancel={() => endDrag(false)} onContextMenu={(event) => event.preventDefault()}>
      <span class="sb-spinner-up" /><span class="sb-spinner-down" />
    </Tip>
  </div>;
}
