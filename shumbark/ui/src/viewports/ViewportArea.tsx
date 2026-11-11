import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, on, onCleanup, onMount, Show } from "solid-js";
import { Vector2 } from "three";
import type { GridSettings, Scene } from "../document/scene";
import type { Region } from "../interaction/picking";
import { selectionKeys, type PointerTool, type ViewportPointer } from "../interaction/tools";
import type { Compute } from "../platform/compute/client";
import { liveLabel, LiveTrace, type LiveState } from "../render/liveTrace";
import { viewCamera } from "./camera";
import type { GizmoState } from "./gizmo";
import type { Overlay } from "./overlay";
import { EVEN_SPLIT, layoutSlots, splitAt, splitRange, toNdc, VIEWPORT_GAP, type SlotRect, type Split } from "./layout";
import { Splitter } from "../chrome/Splitter";
import { dragZoomFactor, gestureFor, orbitView, panView, straightens, wheelFactor, zoomView, type NavigationMode } from "./navigation";
import { ViewportRenderer, type RendererInfo } from "./renderer";
import {
  homeDisplay, pathTraced, SHADING_LABELS, SHADINGS, shadingOf, VIEW_LABELS, viewType, withShading,
  type ViewDisplay, type ViewState, type ViewType,
} from "./views";

export type DragTool = "select" | NavigationMode;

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
  /** Builds the Path Tracer's hierarchy of triangles for a Path Traced viewport; without it none traces. */
  compute?: Compute;
  /** A gesture is under way, playback runs or a render does: a Path Traced viewport waits for them (see LiveRequest). */
  gesturing?: boolean;
  playing?: boolean;
  rendering?: boolean;
}

const VIEW_CHOICES: readonly ViewType[] = ["top", "bottom", "front", "back", "left", "right", "perspective"];
/** How far a Shift-constrained navigation drag goes before it settles on across or up and down. */
const LOCK_PIXELS = 4;

/**
 * The four viewports: one canvas, DOM labels and borders on top, and mouse navigation that answers both the
 * classic modeller's buttons and Maya's Alt drags (see `gestureFor`). Shift held as a navigation drag starts keeps
 * it to the direction it first goes, across or up and down, unless Shift chose the gesture (see `straightens`).
 */
export function ViewportArea(props: ViewportAreaProps) {
  let container!: HTMLDivElement;
  let canvas!: HTMLCanvasElement;
  let renderer: ViewportRenderer | undefined;
  let drag: {
    slot: number; mode: NavigationMode; pointerId: number; x: number; y: number;
    /** Where a zoom drag started, which it zooms about; whether Shift keeps it to one direction, and which once moved. */
    ndc: { x: number; y: number }; constrain: boolean; lock?: "x" | "y"; travel: { x: number; y: number };
  } | undefined;
  /** The viewport an edit tool is working in; later creation steps follow the pointer without a capture. */
  let edit: { slot: number } | undefined;
  const [size, setSize] = createSignal({ width: 0, height: 0 });
  const [problem, setProblem] = createSignal<string>();
  // Where the splitters between the four viewports stand, as shares of the area, so they keep them as it resizes.
  const [split, setSplit] = createSignal<Split>(EVEN_SPLIT);
  const rects = createMemo(() => layoutSlots(size().width, size().height, props.maximized, VIEWPORT_GAP, split()));
  /** A press, move or release meant for a splitter, which the viewports leave alone. */
  const splitting = (event: Event) => (event.target as Element | null)?.closest?.(".sb-splitter, .sb-viewport-knob") != null;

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
      ...selectionKeys(event),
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

  // The viewport that path traces, while it shows: one at a time, none while another fills the area.
  const liveSlot = createMemo(() => {
    const slot = props.displays.findIndex(pathTraced);
    return slot < 0 || (props.maximized !== undefined && props.maximized !== slot) ? undefined : slot;
  });
  const liveRect = () => rects().find((item) => item.slot === liveSlot());
  const [liveState, setLiveState] = createSignal<LiveState>();
  let live: LiveTrace | undefined;
  let liveHost!: HTMLDivElement;
  const endLive = () => { live?.dispose(); live = undefined; setLiveState(undefined); };
  createEffect(() => {
    const rect = liveRect(), view = rect ? props.views[rect.slot] : undefined;
    if (!rect || !view || !props.compute || rect.width < 2 || rect.height < 2) return endLive();
    if (!live) {
      live = new LiveTrace(props.compute, setLiveState);
      liveHost.replaceChildren(live.canvas);
    }
    live.update({
      scene: props.scene, view, width: Math.round(rect.width), height: Math.round(rect.height),
      gesturing: props.gesturing === true, playing: props.playing === true, rendering: props.rendering === true,
    });
  });
  onCleanup(endLive);
  createEffect(() => renderer?.setLive(liveState()?.showing ? liveSlot() : undefined));
  createEffect(on(() => liveState()?.failure, (failure) => { if (failure) props.onStatus(`The Path Traced viewport stopped. ${failure}`); }, { defer: true }));

  const onPointerDown = (event: PointerEvent) => {
    if (splitting(event)) return;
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
    // A navigation gesture works whatever is under way: a tool following the pointer goes on afterwards.
    const gesture = gestureFor(event);
    // A tool following the pointer (a later creation step) takes every other press, wherever it lands.
    if (edit && tool?.engaged() && !gesture) {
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
    let mode: NavigationMode | undefined = gesture;
    if (mode) {
      if (event.button === 1) event.preventDefault();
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
    const at = local(event);
    drag = { slot: rect.slot, mode, pointerId: event.pointerId, x: event.clientX, y: event.clientY, ndc: toNdc(rect, at.x, at.y), constrain: straightens(event), travel: { x: 0, y: 0 } };
    capture(event);
  };

  const onPointerMove = (event: PointerEvent) => {
    if (splitting(event)) return;
    if (!drag && !edit && event.buttons === 0) hoverAt(event);
    if (!drag && edit && props.editTool) {
      const pointer = pointerFor(edit.slot, event);
      if (pointer) props.editTool.move(pointer);
      return;
    }
    if (!drag || event.pointerId !== drag.pointerId) return;
    let dx = event.clientX - drag.x;
    let dy = event.clientY - drag.y;
    drag.x = event.clientX;
    drag.y = event.clientY;
    if (drag.constrain && !drag.lock) {
      // The direction is the one the first few pixels go.
      drag.travel = { x: drag.travel.x + dx, y: drag.travel.y + dy };
      if (Math.abs(drag.travel.x) + Math.abs(drag.travel.y) < LOCK_PIXELS) return;
      drag.lock = Math.abs(drag.travel.x) >= Math.abs(drag.travel.y) ? "x" : "y";
      ({ x: dx, y: dy } = drag.travel);
    }
    if (drag.lock === "x") dy = 0;
    if (drag.lock === "y") dx = 0;
    const state = props.views[drag.slot];
    const rect = rects().find((item) => item.slot === drag?.slot);
    if (!state || !rect || (dx === 0 && dy === 0)) return;
    props.onView(drag.slot, drag.mode === "pan" ? panView(state, dx, dy, rect.height)
      : drag.mode === "orbit" ? orbitView(state, dx, dy)
      : zoomView(state, dragZoomFactor(dx, dy), drag.ndc, rect.width / Math.max(1, rect.height)));
  };

  const endDrag = (event: PointerEvent) => {
    if (splitting(event)) return;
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
    {/* A Path Traced viewport's picture, under the canvas: drawn clear over it while it shows, else covering it. */}
    <div class="sb-live" ref={liveHost} aria-hidden="true"
      style={liveRect() ? { left: `${liveRect()!.x}px`, top: `${liveRect()!.y}px`, width: `${liveRect()!.width}px`, height: `${liveRect()!.height}px` } : {}} />
    <canvas class="sb-viewport-canvas" ref={canvas} aria-hidden="true" />
    <Show when={problem()}><p class="sb-viewport-problem" role="alert">{problem()}</p></Show>
    {/* Keyed by slot, so dragging a splitter moves the viewports' labels and borders instead of making them again. */}
    <For each={rects().map((item) => item.slot)}>{(slot) => {
      const rect = () => rects().find((item) => item.slot === slot) ?? { slot, x: 0, y: 0, width: 0, height: 0 };
      const state = () => props.views[slot];
      const type = () => { const value = state(); return value ? viewType(value) : "perspective"; };
      const display = () => props.displays[slot] ?? homeDisplay(type());
      const camera = () => props.cameraSlots?.[slot];
      const label = () => props.cameras?.find((item) => item.id === camera())?.name ?? VIEW_LABELS[type()];
      return <section class="sb-viewport" classList={{ "sb-viewport--active": props.active === slot }}
        style={{ left: `${rect().x}px`, top: `${rect().y}px`, width: `${rect().width}px`, height: `${rect().height}px` }}
        data-slot={slot} data-view={camera() ? "camera" : type()} aria-label={`${label()} viewport`}>
        <Show when={props.region?.slot === slot && !props.region.line ? props.region.region : undefined}>{(region) =>
          <div class="sb-region" aria-hidden="true" style={{
            left: `${Math.min(region().x0, region().x1)}px`, top: `${Math.min(region().y0, region().y1)}px`,
            width: `${Math.abs(region().x1 - region().x0)}px`, height: `${Math.abs(region().y1 - region().y0)}px`,
          }} />}
        </Show>
        <Show when={props.region?.slot === slot && props.region.line ? props.region.region : undefined}>{(line) =>
          <svg class="sb-link-line" aria-hidden="true"><line x1={line().x0} y1={line().y0} x2={line().x1} y2={line().y1} /></svg>}
        </Show>
        <Show when={liveSlot() === slot ? liveState() : undefined}>{(state) => <span class="sb-live-status" role="status">{liveLabel(state())}</span>}</Show>
        <DropdownMenu placement="bottom-start" gutter={2}>
          <DropdownMenu.Trigger as={Button} variant="quiet" size="small" class="sb-viewport-label" aria-label={`${label()} viewport options`}>
            {label()}
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content class="br-popup br-menu sb-menu" aria-label={`${label()} viewport`}>
              <For each={SHADINGS}>{(shading) =>
                <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={shadingOf(display()) === shading} textValue={SHADING_LABELS[shading]}
                  onChange={() => props.onDisplay(slot, withShading(display(), shading))}>
                  <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                  <span class="sb-menu-label">{SHADING_LABELS[shading]}</span>
                </DropdownMenu.CheckboxItem>}
              </For>
              <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={display().edgedFaces} textValue="Edged Faces"
                onChange={() => props.onDisplay(slot, { ...display(), edgedFaces: !display().edgedFaces })}>
                <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                <span class="sb-menu-label">Edged Faces</span>
              </DropdownMenu.CheckboxItem>
              <DropdownMenu.Separator class="br-menu-separator" />
              <For each={VIEW_CHOICES}>{(choice) =>
                <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={!camera() && type() === choice} textValue={VIEW_LABELS[choice]}
                  onChange={() => props.onViewType(slot, choice)}>
                  <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                  <span class="sb-menu-label">{VIEW_LABELS[choice]}</span>
                </DropdownMenu.CheckboxItem>}
              </For>
              <Show when={props.cameras?.length}>
                <DropdownMenu.Separator class="br-menu-separator" />
                <For each={props.cameras}>{(item) =>
                  <DropdownMenu.CheckboxItem class="br-menu-item sb-menu-item" checked={camera() === item.id} textValue={item.name}
                    onChange={() => props.onCamera?.(slot, item.id)}>
                    <span class="sb-menu-check" aria-hidden="true"><DropdownMenu.ItemIndicator><Icon name="check" /></DropdownMenu.ItemIndicator></span>
                    <span class="sb-menu-label">{item.name}</span>
                  </DropdownMenu.CheckboxItem>}
                </For>
              </Show>
              <DropdownMenu.Separator class="br-menu-separator" />
              <DropdownMenu.Item class="br-menu-item sb-menu-item" textValue="Maximize Viewport Toggle"
                onSelect={() => { props.onActivate(slot); props.onToggleMaximize(); }}>
                <span class="sb-menu-check" aria-hidden="true" />
                <span class="sb-menu-label">{props.maximized === undefined ? "Maximize Viewport" : "Show All Viewports"}</span>
              </DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Portal>
        </DropdownMenu>
      </section>;
    }}</For>
    <Show when={props.maximized === undefined && size().width > 0 && size().height > 0}>
      {(() => {
        const across = () => splitRange(size().width), down = () => splitRange(size().height);
        const left = () => splitAt(size().width, split().x), top = () => splitAt(size().height, split().y);
        // The knob where the splitters cross moves both.
        let knob: { pointerId: number; x: number; y: number; left: number; top: number } | undefined;
        const knobDown = (event: PointerEvent) => {
          if (event.button !== 0) return;
          event.preventDefault();
          event.stopPropagation();
          knob = { pointerId: event.pointerId, x: event.clientX, y: event.clientY, left: left(), top: top() };
          try { (event.currentTarget as Element).setPointerCapture(event.pointerId); } catch { /* not capturable */ }
        };
        const knobMove = (event: PointerEvent) => {
          if (knob?.pointerId !== event.pointerId) return;
          setSplit({ x: (knob.left + event.clientX - knob.x) / Math.max(1, across().room), y: (knob.top + event.clientY - knob.y) / Math.max(1, down().room) });
        };
        const knobUp = (event: PointerEvent) => { if (knob?.pointerId === event.pointerId) knob = undefined; };
        return <>
          <Splitter orientation="vertical" class="sb-viewport-splitter" label="Width of the left viewports" value={left()}
            min={across().least} max={across().most} onChange={(at) => setSplit({ ...split(), x: at / Math.max(1, across().room) })}
            onReset={() => setSplit({ ...split(), x: 0.5 })} style={{ left: `${left() + VIEWPORT_GAP / 2}px` }} />
          <Splitter orientation="horizontal" class="sb-viewport-splitter" label="Height of the top viewports" value={top()}
            min={down().least} max={down().most} onChange={(at) => setSplit({ ...split(), y: at / Math.max(1, down().room) })}
            onReset={() => setSplit({ ...split(), y: 0.5 })} style={{ top: `${top() + VIEWPORT_GAP / 2}px` }} />
          <div class="sb-viewport-knob" aria-hidden="true" style={{ left: `${left() + VIEWPORT_GAP / 2}px`, top: `${top() + VIEWPORT_GAP / 2}px` }}
            onPointerDown={knobDown} onPointerMove={knobMove} onPointerUp={knobUp} onPointerCancel={knobUp} onDblClick={() => setSplit(EVEN_SPLIT)} />
        </>;
      })()}
    </Show>
  </div>;
}
