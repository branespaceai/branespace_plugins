import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, on, onCleanup, onMount, Show } from "solid-js";
import { Vector2 } from "three";
import type { GridSettings, Scene } from "../document/scene";
import type { Region } from "../interaction/picking";
import type { PointerTool, ViewportPointer } from "../interaction/tools";
import { viewCamera } from "./camera";
import type { GizmoState } from "./gizmo";
import type { Overlay } from "./overlay";
import { layoutSlots, toNdc, type SlotRect } from "./layout";
import { orbitView, panView, wheelFactor, zoomView } from "./navigation";
import { ViewportRenderer, type RendererInfo } from "./renderer";
import {
  homeDisplay, SHADING_LABELS, SHADINGS, shadingOf, VIEW_LABELS, viewType, withShading,
  type ViewDisplay, type ViewState, type ViewType,
} from "./views";

export type DragTool = "select" | "pan" | "orbit";

export interface ViewportAreaProps {
  views: readonly ViewState[];
  displays: readonly ViewDisplay[];
  scene: Scene;
  selection: readonly string[];
  /** Objects drawn with a checker instead of their materials, to judge their mapping (Edit UVWs' Checker in Viewports). */
  checker?: ReadonlySet<string>;
  grid: GridSettings;
  gridVisible: boolean;
  active: number;
  maximized: number | undefined;
  tool: DragTool;
  /** The selection or creation tool that a primary-button press reaches when no navigation tool is on. */
  editTool?: PointerTool;
  /** "create" shows a crosshair. */
  editMode?: "select" | "link" | "attach" | "refine" | "attach_shape" | "pick" | "move" | "rotate" | "scale" | "create";
  /** The selection rectangle, or with `line` the line Select and Link draws from corner to corner. */
  region?: { slot: number; region: Region; line?: boolean } | undefined;
  /** Sub-object editing's overlay of the editable mesh being edited. */
  overlay?: Overlay | undefined;
  /** The transform gizmo, while one shows. */
  gizmo?: GizmoState | undefined;
  /** The pointer over a viewport with no button held, at most once a frame, or undefined once it leaves or presses. */
  onHover?(pointer: ViewportPointer | undefined): void;
  /** The scene's cameras, which the label menus offer as views. */
  cameras?: readonly { readonly id: string; readonly name: string }[];
  /** Per viewport, the camera it looks through. */
  cameraSlots?: readonly (string | undefined)[];
  /** A right-click with nothing in progress, which ends a creation tool. */
  onEditIdleCancel?(): void;
  onActivate(slot: number): void;
  /** A navigated view; `wheel` marks wheel zooming, which has no end of its own. */
  onView(slot: number, state: ViewState, wheel?: boolean): void;
  /** A pan or orbit drag ended. */
  onViewDone?(slot: number): void;
  onCamera?(slot: number, id: string): void;
  onViewType(slot: number, type: ViewType): void;
  onDisplay(slot: number, display: ViewDisplay): void;
  /** The viewport rectangles after every layout change, for commands that depend on a viewport's shape. */
  onLayout?(rects: readonly SlotRect[]): void;
  onToggleMaximize(): void;
  onTool(tool: DragTool): void;
  onRenderer(info: RendererInfo | undefined): void;
  onStatus(text: string): void;
  /** With Auto Key on, the active viewport is framed in red, as the classic Animate button framed it. */
  autoKey?: boolean;
}

const VIEW_CHOICES: readonly ViewType[] = ["top", "bottom", "front", "back", "left", "right", "perspective"];

/** The four viewports: one canvas, DOM labels and borders on top, Max-style mouse navigation. */
export function ViewportArea(props: ViewportAreaProps) {
  let container!: HTMLDivElement;
  let canvas!: HTMLCanvasElement;
  let renderer: ViewportRenderer | undefined;
  let drag: { slot: number; mode: "pan" | "orbit"; pointerId: number; x: number; y: number } | undefined;
  /** The viewport an edit tool is working in; later creation steps follow the pointer without a capture. */
  let edit: { slot: number } | undefined;
  const [size, setSize] = createSignal({ width: 0, height: 0 });
  const [problem, setProblem] = createSignal<string>();
  const rects = createMemo(() => layoutSlots(size().width, size().height, props.maximized));

  const local = (event: { clientX: number; clientY: number }) => {
    const box = container.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const slotAt = (point: { x: number; y: number }): SlotRect | undefined =>
    rects().find((rect) => point.x >= rect.x && point.x < rect.x + rect.width && point.y >= rect.y && point.y < rect.y + rect.height);
  /** The pointer in a viewport's own terms, measured in that viewport even when it is over another one. */
  const pointerFor = (slot: number, event: MouseEvent): ViewportPointer | undefined => {
    const rect = rects().find((item) => item.slot === slot);
    const state = props.views[slot];
    if (!rect || !state || rect.width < 1 || rect.height < 1) return undefined;
    const at = local(event);
    return {
      slot, state, display: props.displays[slot] ?? homeDisplay(viewType(state)),
      camera: viewCamera(state, rect.width / rect.height, renderer?.reach ?? 0).camera,
      size: new Vector2(rect.width, rect.height), point: new Vector2(at.x - rect.x, at.y - rect.y),
      add: event.ctrlKey || event.metaKey, subtract: event.altKey, clone: event.shiftKey,
    };
  };
  // Capture is best effort: a pointer that is already gone cannot be captured, and the drag still follows moves.
  const capture = (event: PointerEvent) => { try { container.setPointerCapture?.(event.pointerId); } catch { /* not capturable */ } };
  const release = (event: PointerEvent) => { if (container.hasPointerCapture?.(event.pointerId)) container.releasePointerCapture(event.pointerId); };
  let hovering: { event: PointerEvent; frame: number } | undefined;
  const hoverAt = (event: PointerEvent) => {
    if (!props.onHover) return;
    if (hovering) { hovering.event = event; return; }
    hovering = {
      event, frame: requestAnimationFrame(() => {
        const last = hovering!.event;
        hovering = undefined;
        const rect = slotAt(local(last));
        props.onHover?.(rect ? pointerFor(rect.slot, last) : undefined);
      }),
    };
  };
  const endHover = () => {
    if (hovering) cancelAnimationFrame(hovering.frame);
    hovering = undefined;
    props.onHover?.(undefined);
  };
  onCleanup(() => { if (hovering) cancelAnimationFrame(hovering.frame); });
  // A new tool starts fresh; the App cancels whatever the previous one had in progress.
  createEffect(on(() => props.editTool, () => { edit = undefined; }, { defer: true }));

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
    props.onLayout?.(layout);
  });
  createEffect(() => renderer?.setStates(props.views));
  createEffect(() => renderer?.setDisplays(props.displays));
  createEffect(() => renderer?.setGrid(props.grid, props.gridVisible));
  createEffect(() => renderer?.setObjects(props.scene, props.selection, props.checker));
  createEffect(() => renderer?.setOverlay(props.overlay));
  createEffect(() => renderer?.setGizmo(props.gizmo));

  const onPointerDown = (event: PointerEvent) => {
    const target = event.target as Element;
    // Solid bubbles delegated events from portal content (an open label menu) through the component tree;
    // only presses on the viewports themselves may activate a viewport or start a drag.
    if (!container.contains(target)) return;
    endHover();
    const label = target.closest<HTMLElement>(".sb-viewport-label");
    if (label) {
      const slot = Number(label.closest<HTMLElement>(".sb-viewport")?.dataset.slot);
      if (Number.isInteger(slot)) props.onActivate(slot);
      return;
    }
    const tool = props.editTool;
    // A tool following the pointer (a later creation step) takes every press, wherever it lands.
    if (edit && tool?.engaged()) {
      if (event.button === 2) tool.cancel();
      else if (event.button === 0) {
        const pointer = pointerFor(edit.slot, event);
        if (pointer && tool.down(pointer)) capture(event);
      }
      if (!tool.engaged()) edit = undefined;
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
    if (!mode) {
      if (event.button === 0 && props.tool === "select" && tool) {
        const pointer = pointerFor(rect.slot, event);
        if (pointer && tool.down(pointer)) capture(event);
        if (tool.engaged()) edit = { slot: rect.slot };
      } else if (event.button === 2 && props.tool === "select" && !tool?.cancel()) {
        props.onEditIdleCancel?.();
      }
      return;
    }
    drag = { slot: rect.slot, mode, pointerId: event.pointerId, x: event.clientX, y: event.clientY };
    capture(event);
  };

  const onPointerMove = (event: PointerEvent) => {
    if (!drag && !edit && event.buttons === 0) hoverAt(event);
    if (!drag && edit && props.editTool) {
      const pointer = pointerFor(edit.slot, event);
      if (pointer) props.editTool.move(pointer);
      return;
    }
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
    if (!drag && edit && props.editTool) {
      const tool = props.editTool;
      const pointer = pointerFor(edit.slot, event);
      if (event.type === "pointercancel") tool.cancel();
      else if (pointer) tool.up(pointer);
      release(event);
      if (!tool.engaged()) edit = undefined;
      return;
    }
    if (!drag || event.pointerId !== drag.pointerId) return;
    release(event);
    const { slot } = drag;
    drag = undefined;
    props.onViewDone?.(slot);
  };

  function onWheel(event: WheelEvent) {
    const point = local(event);
    const rect = slotAt(point);
    const state = rect ? props.views[rect.slot] : undefined;
    if (!rect || !state) return;
    event.preventDefault();
    props.onActivate(rect.slot);
    props.onView(rect.slot, zoomView(state, wheelFactor(event.deltaY, event.deltaMode), toNdc(rect, point.x, point.y), rect.width / Math.max(1, rect.height)), true);
  }

  return <div class="sb-viewports" ref={container} data-tool={props.tool} data-edit={props.editMode} data-auto-key={props.autoKey ? "" : undefined}
    onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={endDrag} onPointerCancel={endDrag} onPointerLeave={endHover}
    onMouseDown={(event) => { if (event.button === 1) event.preventDefault(); }}
    onAuxClick={(event) => event.preventDefault()} onContextMenu={(event) => event.preventDefault()}>
    <canvas class="sb-viewport-canvas" ref={canvas} aria-hidden="true" />
    <Show when={problem()}><p class="sb-viewport-problem" role="alert">{problem()}</p></Show>
    <For each={rects()}>{(rect) => {
      const state = () => props.views[rect.slot];
      const type = () => { const value = state(); return value ? viewType(value) : "perspective"; };
      const display = () => props.displays[rect.slot] ?? homeDisplay(type());
      const camera = () => props.cameraSlots?.[rect.slot];
      const label = () => props.cameras?.find((item) => item.id === camera())?.name ?? VIEW_LABELS[type()];
      return <section class="sb-viewport" classList={{ "sb-viewport--active": props.active === rect.slot }}
        style={{ left: `${rect.x}px`, top: `${rect.y}px`, width: `${rect.width}px`, height: `${rect.height}px` }}
        data-slot={rect.slot} data-view={camera() ? "camera" : type()} aria-label={`${label()} viewport`}>
        <Show when={props.region?.slot === rect.slot && !props.region.line ? props.region.region : undefined}>{(region) =>
          <div class="sb-region" aria-hidden="true" style={{
            left: `${Math.min(region().x0, region().x1)}px`, top: `${Math.min(region().y0, region().y1)}px`,
            width: `${Math.abs(region().x1 - region().x0)}px`, height: `${Math.abs(region().y1 - region().y0)}px`,
          }} />}
        </Show>
        <Show when={props.region?.slot === rect.slot && props.region.line ? props.region.region : undefined}>{(line) =>
          <svg class="sb-link-line" aria-hidden="true"><line x1={line().x0} y1={line().y0} x2={line().x1} y2={line().y1} /></svg>}
        </Show>
        <DropdownMenu placement="bottom-start" gutter={2}>
          <DropdownMenu.Trigger as={Button} variant="quiet" size="small" class="sb-viewport-label" aria-label={`${label()} viewport options`}>
            {label()}
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content class="br-popup br-menu sb-menu" aria-label={`${label()} viewport`}>
              <For each={SHADINGS}>{(shading) =>
                <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={shadingOf(display()) === shading} textValue={SHADING_LABELS[shading]}
                  onChange={() => props.onDisplay(rect.slot, withShading(display(), shading))}>
                  <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                  <span class="sb-menu-label">{SHADING_LABELS[shading]}</span>
                </DropdownMenu.CheckboxItem>}
              </For>
              <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={display().edgedFaces} textValue="Edged Faces"
                onChange={() => props.onDisplay(rect.slot, { ...display(), edgedFaces: !display().edgedFaces })}>
                <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                <span class="sb-menu-label">Edged Faces</span>
              </DropdownMenu.CheckboxItem>
              <DropdownMenu.Separator class="br-menu-separator" />
              <For each={VIEW_CHOICES}>{(choice) =>
                <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={!camera() && type() === choice} textValue={VIEW_LABELS[choice]}
                  onChange={() => props.onViewType(rect.slot, choice)}>
                  <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                  <span class="sb-menu-label">{VIEW_LABELS[choice]}</span>
                </DropdownMenu.CheckboxItem>}
              </For>
              <Show when={props.cameras?.length}>
                <DropdownMenu.Separator class="br-menu-separator" />
                <For each={props.cameras}>{(item) =>
                  <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={camera() === item.id} textValue={item.name}
                    onChange={() => props.onCamera?.(rect.slot, item.id)}>
                    <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                    <span class="sb-menu-label">{item.name}</span>
                  </DropdownMenu.CheckboxItem>}
                </For>
              </Show>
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
