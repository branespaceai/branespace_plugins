import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { newScene } from "../../src/document/scene";
import { selectionKeys } from "../../src/interaction/tools";
import { EVEN_SPLIT, layoutSlots, MIN_VIEWPORT, splitAt } from "../../src/viewports/layout";
import { dragZoomFactor, gestureFor, ORBIT_RATE, panView, straightens } from "../../src/viewports/navigation";
import { DEFAULT_SLOTS, homeDisplay, homeView, type PerspectiveState, type ViewState } from "../../src/viewports/views";
import { ViewportArea, type DragTool } from "../../src/viewports/ViewportArea";

const keys = (changes: Partial<{ button: number; altKey: boolean; ctrlKey: boolean; metaKey: boolean; shiftKey: boolean }> = {}) =>
  ({ button: 0, altKey: false, ctrlKey: false, metaKey: false, shiftKey: false, ...changes });

describe("navigation gestures", () => {
  it("orbit, pan and zoom on Maya's Alt drags, pan on the middle button alone, and leave plain presses to the tools", () => {
    expect([
      gestureFor(keys({ altKey: true })), gestureFor(keys({ altKey: true, button: 1 })), gestureFor(keys({ altKey: true, button: 2 })),
      gestureFor(keys({ button: 1 })), gestureFor(keys({ button: 1, altKey: true, ctrlKey: true })),
      gestureFor(keys({ altKey: true, metaKey: true })), gestureFor(keys({ altKey: true, ctrlKey: true })),
      gestureFor(keys()), gestureFor(keys({ button: 2 })), gestureFor(keys({ ctrlKey: true })), gestureFor(keys({ altKey: true, button: 3 })),
    ]).toEqual(["orbit", "pan", "zoom", "pan", "zoom", "pan", "zoom", undefined, undefined, undefined, undefined]);
  });

  it("pan on Shift+Alt with the left button, leave Shift alone to the tools' copy, and straighten every other Shift drag", () => {
    expect([gestureFor(keys({ altKey: true, shiftKey: true })), gestureFor(keys({ shiftKey: true })), gestureFor(keys({ button: 1, shiftKey: true }))])
      .toEqual(["pan", undefined, "pan"]);
    expect([
      straightens(keys({ altKey: true, shiftKey: true })), straightens(keys({ button: 1, shiftKey: true })),
      straightens(keys({ button: 1, altKey: true, shiftKey: true })), straightens(keys({ shiftKey: true })), straightens(keys({ altKey: true })),
    ]).toEqual([false, true, true, true, false]);
  });

  it("zoom in as a zoom drag goes right or up and out as it goes left or down", () => {
    expect([dragZoomFactor(50, 0) < 1, dragZoomFactor(0, -50) < 1, dragZoomFactor(-50, 0) > 1, dragZoomFactor(0, 50) > 1, dragZoomFactor(30, 30)]).toEqual([true, true, true, true, 1]);
  });

  it("give Alt to navigation: Ctrl (Command) adds, with Shift takes away, and Shift alone clones", () => {
    expect([
      selectionKeys({ ctrlKey: true, metaKey: false, shiftKey: false }), selectionKeys({ ctrlKey: false, metaKey: true, shiftKey: true }),
      selectionKeys({ ctrlKey: false, metaKey: false, shiftKey: true }), selectionKeys({ ctrlKey: false, metaKey: false, shiftKey: false }),
    ]).toEqual([
      { add: true, subtract: false, clone: false }, { add: false, subtract: true, clone: false },
      { add: false, subtract: false, clone: true }, { add: false, subtract: false, clone: false },
    ]);
  });
});

describe("the viewport splitters as numbers", () => {
  it("lay the four viewports out at the splitters' shares, an even split as before, each side keeping its least", () => {
    expect(layoutSlots(800, 600, undefined, 2, EVEN_SPLIT)).toEqual(layoutSlots(800, 600));
    expect(layoutSlots(801, 601).map((rect) => [rect.x, rect.y, rect.width, rect.height])).toEqual([[0, 0, 399, 299], [401, 0, 400, 299], [0, 301, 399, 300], [401, 301, 400, 300]]);
    const split = layoutSlots(800, 600, undefined, 2, { x: 0.25, y: 0.75 });
    expect(split.map((rect) => [rect.x, rect.y, rect.width, rect.height])).toEqual([[0, 0, 199, 448], [201, 0, 599, 448], [0, 450, 199, 150], [201, 450, 599, 150]]);
    expect([splitAt(800, 0), splitAt(800, 1), splitAt(60, 0), splitAt(1, 0.5)]).toEqual([MIN_VIEWPORT, 798 - MIN_VIEWPORT, 29, 0]);
  });
});

describe("the viewports on screen", () => {
  const box = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) });
  const measured = HTMLElement.prototype.getBoundingClientRect;
  let dispose: (() => void) | undefined;
  beforeEach(() => {
    // jsdom lays nothing out: the area measures 800 by 600 at the page's corner.
    HTMLElement.prototype.getBoundingClientRect = function (this: HTMLElement) {
      return this.classList.contains("sb-viewports") ? box(0, 0, 800, 600) as DOMRect : measured.call(this);
    };
  });
  afterEach(() => { dispose?.(); dispose = undefined; HTMLElement.prototype.getBoundingClientRect = measured; document.body.textContent = ""; });

  const mountArea = (tool: DragTool = "select") => {
    const scene = newScene();
    const [views, setViews] = createSignal<ViewState[]>(DEFAULT_SLOTS.map((type) => homeView(type, scene.grid)));
    const statuses: string[] = [], activated: number[] = [];
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => <ViewportArea views={views()} displays={DEFAULT_SLOTS.map(homeDisplay)} scene={scene} selection={[]} grid={scene.grid} gridVisible
      active={3} maximized={undefined} tool={tool} onActivate={(slot) => activated.push(slot)}
      onView={(slot, state) => setViews((list) => list.map((item, index) => (index === slot ? state : item)))}
      onViewType={() => undefined} onDisplay={() => undefined} onToggleMaximize={() => undefined} onTool={() => undefined}
      onRenderer={() => undefined} onStatus={(text) => statuses.push(text)} />, root);
    return { area: root.querySelector<HTMLElement>(".sb-viewports")!, views, statuses, activated };
  };
  /** A press, moves and a release with one button held, the pointer events a mouse sends. */
  const drag = (target: Element, button: number, held: PointerEventInit, points: readonly (readonly [number, number])[]) => {
    const send = (type: string, [x, y]: readonly [number, number]) => target.dispatchEvent(new PointerEvent(type, {
      bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 3, pointerType: "mouse",
      button: type === "pointermove" ? -1 : button, buttons: type === "pointerup" ? 0 : [1, 4, 2][button], ...held,
    }));
    send("pointerdown", points[0]!);
    for (const point of points.slice(1)) send("pointermove", point);
    send("pointerup", points[points.length - 1]!);
  };
  const perspective = (views: () => ViewState[]) => views()[3] as PerspectiveState;
  /** The Perspective viewport's height in the 800 by 600 area, as the area lays it out. */
  const height = () => layoutSlots(800, 600).find((rect) => rect.slot === 3)!.height;

  it("orbit, zoom and pan Perspective on Alt drags while selecting, Shift+Alt with the left button panning as dragged", () => {
    const { area, views } = mountArea();
    const home = perspective(views);
    // The Perspective viewport is the bottom right one, from (401, 301).
    drag(area, 0, { altKey: true }, [[600, 450], [620, 450], [640, 450]]);
    expect([perspective(views).yaw, perspective(views).pitch]).toEqual([home.yaw - 40 * ORBIT_RATE, home.pitch]);
    const turned = perspective(views);
    drag(area, 0, { altKey: true, shiftKey: true }, [[600, 450], [630, 470]]);
    expect([perspective(views).yaw, perspective(views).pitch]).toEqual([turned.yaw, turned.pitch]);
    const across = (panView(turned, 30, 20, height()) as PerspectiveState).target;
    perspective(views).target.forEach((value, axis) => expect(value).toBeCloseTo(across[axis]!, 9));
    const before = perspective(views).distance;
    drag(area, 2, { altKey: true }, [[600, 450], [650, 450]]);
    expect(perspective(views).distance).toBeCloseTo(before * Math.exp(-50 * 0.006), 9);
    const target = perspective(views).target;
    drag(area, 1, { altKey: true }, [[600, 450], [600, 480]]);
    const panned = perspective(views).target;
    expect(panned).not.toEqual(target);
    drag(area, 1, {}, [[600, 450], [630, 450]]);
    expect(perspective(views).target).not.toEqual(panned);
  });

  it("keep the Arc Rotate tool's drag and a middle-button drag to the way they go first while Shift is held", () => {
    const { area, views } = mountArea("orbit");
    const home = perspective(views);
    drag(area, 0, { shiftKey: true }, [[600, 450], [603, 451], [630, 460], [660, 470]]);
    expect(perspective(views).yaw).toBeCloseTo(home.yaw - 60 * ORBIT_RATE, 12);
    expect(perspective(views).pitch).toBe(home.pitch);
    const turned = perspective(views);
    drag(area, 1, { shiftKey: true }, [[600, 450], [601, 453], [610, 480], [620, 500]]);
    const down = (panView(turned, 0, 50, height()) as PerspectiveState).target;
    perspective(views).target.forEach((value, axis) => expect(value).toBeCloseTo(down[axis]!, 9));
  });

  it("leave the orthographic views unturned with a note, and plain presses to the selection tools", () => {
    const { area, views, statuses } = mountArea();
    const before = views();
    drag(area, 0, { altKey: true }, [[200, 150], [240, 150]]);
    drag(area, 0, {}, [[600, 450], [640, 450]]);
    expect([views(), statuses]).toEqual([before, ["Arc Rotate works in the Perspective viewport in this preview."]]);
  });

  it("zoom on a left drag with the Zoom tool on, up zooming in", () => {
    const { area, views } = mountArea("zoom");
    const before = perspective(views).distance;
    drag(area, 0, {}, [[600, 450], [600, 410]]);
    expect(perspective(views).distance).toBeCloseTo(before * Math.exp(-40 * 0.006), 9);
  });

  it("resize the viewports from the splitters between them, which take the press from the viewports, and put them back on a double-click", () => {
    const { area, activated } = mountArea();
    const widths = () => [...area.querySelectorAll<HTMLElement>(".sb-viewport")].map((section) => [section.style.width, section.style.height]);
    const columns = area.querySelector(".sb-viewport-splitter[aria-orientation='vertical']")!;
    const rows = area.querySelector(".sb-viewport-splitter[aria-orientation='horizontal']")!;
    drag(columns, 0, {}, [[400, 100], [500, 100]]);
    drag(rows, 0, {}, [[100, 300], [100, 200]]);
    expect([widths(), columns.getAttribute("aria-valuenow"), activated]).toEqual([
      [["499px", "199px"], ["299px", "199px"], ["499px", "399px"], ["299px", "399px"]], "499", [],
    ]);
    drag(area.querySelector(".sb-viewport-knob")!, 0, {}, [[500, 200], [400, 300]]);
    expect(widths()[0]).toEqual(["399px", "299px"]);
    columns.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(columns.getAttribute("aria-valuenow")).toBe("399");
  });
});
