import { afterEach, describe, expect, it, vi } from "vitest";
import { clampLayout, gridTemplate, matchingPreset, presetLayout, resizePanel, setCollapsed, showAllPanels, sideLimit, timelineLimit, toggleMaximized, MIN_SIDE_PX, MIN_TIMELINE_PX, RAIL_PX } from "../../src/app/layout";
import { render } from "solid-js/web";
import { Splitter } from "../../src/panels/Splitter";
const viewport = { width: 1400, height: 900 };

describe("workspace layout", () => {
  it("clamps panel sizes to the viewport and keeps the viewer its minimum width", () => {
    const wide = { ...presetLayout("edit"), browser: 2000, inspector: 2000, timeline: 5000 };
    const clamped = clampLayout(wide, viewport);
    expect(clamped.browser).toBe(1400 - 12 - 12 - 280 - MIN_SIDE_PX);
    expect(clamped.inspector).toBe(MIN_SIDE_PX);
    expect(clamped.inspector).toBe(sideLimit(clamped, "inspector", viewport));
    expect(clamped.timeline).toBe(timelineLimit(viewport));
    expect(clampLayout({ ...presetLayout("edit"), browser: 10, timeline: 10 }, viewport)).toMatchObject({ browser: MIN_SIDE_PX, timeline: MIN_TIMELINE_PX });
    expect(clampLayout(wide, { width: 0, height: 0 })).toEqual(wide);
  });

  it("resizes from a base layout, expands a collapsed panel when dragged open and ignores tiny pulls", () => {
    const base = presetLayout("edit");
    expect(resizePanel(base, "browser", 40, viewport).browser).toBe(320);
    expect(resizePanel(base, "inspector", -500, viewport).inspector).toBe(MIN_SIDE_PX);
    expect(resizePanel(base, "timeline", 30, viewport).timeline).toBe(282);
    const collapsed = setCollapsed(base, "inspector", true);
    expect(resizePanel(collapsed, "inspector", 10, viewport).collapsed.inspector).toBe(true);
    const opened = resizePanel(collapsed, "inspector", 200, viewport);
    expect(opened.collapsed.inspector).toBe(false);
    expect(opened.inspector).toBe(RAIL_PX + 200);
    expect(base.collapsed.inspector).toBe(false);
  });

  it("maximises one frame at a time and restores every panel on show all", () => {
    let layout = toggleMaximized(presetLayout("review"), "viewer");
    expect(layout.maximized).toBe("viewer");
    expect(gridTemplate(layout, viewport)).toEqual({ columns: "minmax(0, 1fr)", rows: "auto minmax(0, 1fr) auto", stacked: false });
    layout = toggleMaximized(layout, "viewer");
    expect(layout.maximized).toBeNull();
    expect(gridTemplate(layout, viewport).columns).toBe(`${RAIL_PX}px 6px minmax(280px, 1fr) 6px ${RAIL_PX}px`);
    expect(showAllPanels(layout).collapsed).toEqual({ browser: false, inspector: false, timeline: false });
    expect(gridTemplate(presetLayout("edit"), { width: 600, height: 800 }).stacked).toBe(true);
  });

  it("names the preset a layout still matches", () => {
    expect(matchingPreset(presetLayout("assembly"))).toBe("assembly");
    expect(matchingPreset(resizePanel(presetLayout("assembly"), "browser", 16, viewport))).toBeNull();
    expect(matchingPreset(toggleMaximized(presetLayout("edit"), "timeline"))).toBeNull();
  });
});

const cleanups: (() => void)[] = [];
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); });

function mount(orientation: "vertical" | "horizontal", invert = false) {
  const handlers = { onDragStart: vi.fn(), onDrag: vi.fn(), onDragEnd: vi.fn(), onStep: vi.fn(), onReset: vi.fn(), onToggle: vi.fn() };
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <Splitter orientation={orientation} label="Browser width" value={280} min={200} max={600} invert={invert} {...handlers} />, root));
  return { handlers, element: root.querySelector<HTMLElement>(".studio-splitter")! };
}
function pointer(type: string, target: EventTarget, clientX: number, clientY: number) {
  target.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, clientX, clientY, button: 0 }));
}

describe("splitter", () => {
  it("reports signed drag deltas and the drag phases", () => {
    const { handlers, element } = mount("vertical", true);
    expect(element.getAttribute("role")).toBe("separator");
    expect(element.getAttribute("aria-valuenow")).toBe("280");
    pointer("pointerdown", element, 500, 10);
    expect(handlers.onDragStart).toHaveBeenCalledTimes(1);
    pointer("pointermove", window, 460, 10);
    expect(handlers.onDrag).toHaveBeenLastCalledWith(40);
    pointer("pointerup", window, 460, 10);
    expect(handlers.onDragEnd).toHaveBeenCalledTimes(1);
    expect(element.classList.contains("studio-splitter-active")).toBe(false);
  });

  it("steps with the arrow keys, jumps with Home and End, toggles with Enter and resets on double-click", () => {
    const { handlers, element } = mount("horizontal");
    element.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    expect(handlers.onStep).toHaveBeenLastCalledWith(16);
    element.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowUp", shiftKey: true, bubbles: true }));
    expect(handlers.onStep).toHaveBeenLastCalledWith(-64);
    element.dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true }));
    expect(handlers.onStep).toHaveBeenLastCalledWith(Number.MAX_SAFE_INTEGER);
    element.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(handlers.onToggle).toHaveBeenCalledTimes(1);
    element.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(handlers.onReset).toHaveBeenCalledTimes(1);
  });
});
