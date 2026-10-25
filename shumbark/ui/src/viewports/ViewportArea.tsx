import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, onCleanup, onMount, Show } from "solid-js";
import type { GridSettings } from "../document/scene";
import { layoutSlots, toNdc, type SlotRect } from "./layout";
import { orbitView, panView, wheelFactor, zoomView } from "./navigation";
import { ViewportRenderer, type RendererInfo } from "./renderer";
import { VIEW_LABELS, viewType, type ViewState, type ViewType } from "./views";

export type DragTool = "select" | "pan" | "orbit";

export interface ViewportAreaProps {
  views: readonly ViewState[];
  grid: GridSettings;
  gridVisible: boolean;
  active: number;
  maximized: number | undefined;
  tool: DragTool;
  onActivate(slot: number): void;
  onView(slot: number, state: ViewState): void;
  onViewType(slot: number, type: ViewType): void;
  onToggleMaximize(): void;
  onTool(tool: DragTool): void;
  onRenderer(info: RendererInfo | undefined): void;
  onStatus(text: string): void;
}

const VIEW_CHOICES: readonly ViewType[] = ["top", "bottom", "front", "back", "left", "right", "perspective"];

/** The four viewports: one canvas, DOM labels and borders on top, Max-style mouse navigation. */
export function ViewportArea(props: ViewportAreaProps) {
  let container!: HTMLDivElement;
  let canvas!: HTMLCanvasElement;
  let renderer: ViewportRenderer | undefined;
  let drag: { slot: number; mode: "pan" | "orbit"; pointerId: number; x: number; y: number } | undefined;
  const [size, setSize] = createSignal({ width: 0, height: 0 });
  const [problem, setProblem] = createSignal<string>();
  const rects = createMemo(() => layoutSlots(size().width, size().height, props.maximized));

  const local = (event: { clientX: number; clientY: number }) => {
    const box = container.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const slotAt = (point: { x: number; y: number }): SlotRect | undefined =>
    rects().find((rect) => point.x >= rect.x && point.x < rect.x + rect.width && point.y >= rect.y && point.y < rect.y + rect.height);

  onMount(() => {
    try {
      renderer = new ViewportRenderer(canvas, (lost) => props.onStatus(lost
        ? "The graphics context was lost. The viewports return when the browser restores it."
        : "Graphics restored."));
      props.onRenderer(renderer.info());
    } catch {
      setProblem("This browser could not create a WebGL2 context, so the viewports cannot be drawn.");
      props.onRenderer(undefined);
    }
    const measure = () => { const box = container.getBoundingClientRect(); setSize({ width: box.width, height: box.height }); };
    measure();
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : undefined;
    observer?.observe(container);
    if (!observer) window.addEventListener("resize", measure);
    // A non-passive listener, so the wheel zooms the viewport instead of scrolling the Shell.
    container.addEventListener("wheel", onWheel, { passive: false });
    onCleanup(() => {
      observer?.disconnect();
      window.removeEventListener("resize", measure);
      container.removeEventListener("wheel", onWheel);
      renderer?.dispose();
      renderer = undefined;
    });
  });

  createEffect(() => {
    const { width, height } = size();
    const layout = rects();
    renderer?.resize(width, height, window.devicePixelRatio || 1);
    renderer?.setLayout(layout);
  });
  createEffect(() => renderer?.setStates(props.views));
  createEffect(() => renderer?.setGrid(props.grid, props.gridVisible));

  const onPointerDown = (event: PointerEvent) => {
    const target = event.target as Element;
    // Solid bubbles delegated events from portal content (an open label menu) through the component tree;
    // only presses on the viewports themselves may activate a viewport or start a drag.
    if (!container.contains(target)) return;
    const label = target.closest<HTMLElement>(".sb-viewport-label");
    if (label) {
      const slot = Number(label.closest<HTMLElement>(".sb-viewport")?.dataset.slot);
      if (Number.isInteger(slot)) props.onActivate(slot);
      return;
    }
    const rect = slotAt(local(event));
    if (!rect) return;
    props.onActivate(rect.slot);
    const state = props.views[rect.slot];
    if (!state) return;
    let mode: "pan" | "orbit" | undefined;
    if (event.button === 1) {
      event.preventDefault();
      mode = event.altKey ? "orbit" : "pan";
    } else if (event.button === 0 && props.tool !== "select") {
      mode = props.tool;
    } else if (event.button === 2 && props.tool !== "select") {
      props.onTool("select");
      return;
    }
    if (mode === "orbit" && state.kind !== "perspective") {
      props.onStatus("Arc Rotate works in the Perspective viewport in this preview.");
      return;
    }
    if (!mode) return;
    drag = { slot: rect.slot, mode, pointerId: event.pointerId, x: event.clientX, y: event.clientY };
    container.setPointerCapture?.(event.pointerId);
  };

  const onPointerMove = (event: PointerEvent) => {
    if (!drag || event.pointerId !== drag.pointerId) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    drag.x = event.clientX;
    drag.y = event.clientY;
    const state = props.views[drag.slot];
    const rect = rects().find((item) => item.slot === drag?.slot);
    if (!state || !rect || (dx === 0 && dy === 0)) return;
    props.onView(drag.slot, drag.mode === "pan" ? panView(state, dx, dy, rect.height) : orbitView(state, dx, dy));
  };

  const endDrag = (event: PointerEvent) => {
    if (!drag || event.pointerId !== drag.pointerId) return;
    if (container.hasPointerCapture?.(event.pointerId)) container.releasePointerCapture(event.pointerId);
    drag = undefined;
  };

  function onWheel(event: WheelEvent) {
    const point = local(event);
    const rect = slotAt(point);
    const state = rect ? props.views[rect.slot] : undefined;
    if (!rect || !state) return;
    event.preventDefault();
    props.onActivate(rect.slot);
    props.onView(rect.slot, zoomView(state, wheelFactor(event.deltaY, event.deltaMode), toNdc(rect, point.x, point.y), rect.width / Math.max(1, rect.height)));
  }

  return <div class="sb-viewports" ref={container} data-tool={props.tool}
    onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={endDrag} onPointerCancel={endDrag}
    onMouseDown={(event) => { if (event.button === 1) event.preventDefault(); }}
    onAuxClick={(event) => event.preventDefault()} onContextMenu={(event) => event.preventDefault()}>
    <canvas class="sb-viewport-canvas" ref={canvas} aria-hidden="true" />
    <Show when={problem()}><p class="sb-viewport-problem" role="alert">{problem()}</p></Show>
    <For each={rects()}>{(rect) => {
      const state = () => props.views[rect.slot];
      const type = () => { const value = state(); return value ? viewType(value) : "perspective"; };
      return <section class="sb-viewport" classList={{ "sb-viewport--active": props.active === rect.slot }}
        style={{ left: `${rect.x}px`, top: `${rect.y}px`, width: `${rect.width}px`, height: `${rect.height}px` }}
        data-slot={rect.slot} data-view={type()} aria-label={`${VIEW_LABELS[type()]} viewport`}>
        <DropdownMenu placement="bottom-start" gutter={2}>
          <DropdownMenu.Trigger as={Button} variant="quiet" size="small" class="sb-viewport-label" aria-label={`${VIEW_LABELS[type()]} viewport options`}>
            {VIEW_LABELS[type()]}
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content class="br-popup br-menu sb-menu" aria-label={`${VIEW_LABELS[type()]} viewport`}>
              <For each={VIEW_CHOICES}>{(choice) =>
                <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={type() === choice} textValue={VIEW_LABELS[choice]}
                  onChange={() => props.onViewType(rect.slot, choice)}>
                  <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                  <span class="sb-menu-label">{VIEW_LABELS[choice]}</span>
                </DropdownMenu.CheckboxItem>}
              </For>
              <DropdownMenu.Separator class="br-menu-separator" />
              <DropdownMenu.Item class="br-menu-item sb-menu-item" textValue="Maximize Viewport Toggle"
                onSelect={() => { props.onActivate(rect.slot); props.onToggleMaximize(); }}>
                <span class="sb-menu-check" aria-hidden="true" />
                <span class="sb-menu-label">{props.maximized === undefined ? "Maximize Viewport" : "Show All Viewports"}</span>
              </DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Portal>
        </DropdownMenu>
      </section>;
    }}</For>
  </div>;
}
