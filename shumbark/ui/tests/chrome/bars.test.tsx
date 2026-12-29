import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { shelfTabs, statusLineGroups, toolBoxGroups, type ToolActions, type ToolGroup, type ToolState } from "../../src/chrome/bars";
import { TOOL_ICONS } from "../../src/chrome/icons";
import { StatusLine, ToolBox, TopBars } from "../../src/chrome/Toolbars";

const calls: string[] = [];
const actions = new Proxy({}, { get: (_, key) => (...args: unknown[]) => { calls.push([String(key), ...args.map(String)].join(" ")); } }) as ToolActions;
const state = (changes: Partial<ToolState> = {}): ToolState => ({
  busy: false, canOpen: true, canSave: true, canExport: true, gridVisible: true, maximized: false, activeView: "perspective",
  activeDisplay: { wireframe: false, shaded: "smooth", edgedFaces: false }, hasObjects: true, hasSelection: true, hasHidden: false, hasFrozen: false, canFetch: false,
  hasCameras: false, materialEditorOpen: false, canOpenConversation: false, trackViewOpen: false, hasRendering: false, autoKey: false, playing: false, selectionKeyed: false, keyedNow: false, mac: false,
  linking: false, canUnlink: false, groupSelected: false, closedGroupSelected: false, inOpenGroup: false, openMemberSelected: false, hasGroups: false,
  bars: { status_line: true, shelf: true, tool_box: true, command_panel: true },
  tool: "move", constraint: "x", snapping: true, angleSnapping: false, ik: false, canBind: false, bindingWarp: false, navigation: "select", offered: new Set(["bend"]), ...changes,
});
const buttons = (groups: readonly ToolGroup[]) => groups.flatMap((group) => group.buttons);
const byId = (groups: readonly ToolGroup[], id: string) => buttons(groups).find((item) => item.id === id)!;

describe("the bars as data", () => {
  it("lay out the status line, shelf and tool box with a picture or text for every button, each id once", () => {
    const status = statusLineGroups(state(), actions), shelf = shelfTabs(state(), actions), box = toolBoxGroups(state(), actions);
    expect(status.map((group) => group.id)).toEqual(["file", "history", "hierarchy", "constraints", "snaps", "rendering"]);
    // Every group fills both of its rows; its buttons fill the top row, then the bottom one, so pairs stand one above the other.
    expect(status.filter((group) => group.buttons.length % 2 !== 0).map((group) => group.id)).toEqual([]);
    const columns = (id: string) => {
      const ids = status.find((group) => group.id === id)!.buttons.map((item) => item.id), half = ids.length / 2;
      return ids.slice(0, half).map((top, column) => [top, ids[half + column]]);
    };
    expect(["file", "hierarchy", "rendering"].map(columns)).toEqual([
      [["file.new", "file.open"], ["file.save", "file.save_as"]],
      [["edit.link", "edit.unlink"], ["edit.bind_warp", "edit.ik"]],
      [["animation.track_view", "materials.editor"], ["rendering.setup", "rendering.render"]],
    ]);
    // The Command Panel is shown and hidden from the View menu only.
    expect(buttons(status).some((item) => item.id === "view.command_panel")).toBe(false);
    expect(shelf.map((tab) => tab.label)).toEqual(["Objects", "Shapes", "Modifiers", "Lights & Cameras", "Animation", "Effects", "Tools", "Rendering"]);
    expect(box.map((group) => group.id)).toEqual(["transform", "navigation", "layouts"]);
    for (const bar of [status, box, ...shelf.map((tab) => [tab])]) {
      const ids = buttons(bar).map((item) => item.id);
      expect(new Set(ids).size).toBe(ids.length);
    }
    for (const item of [...buttons(status), ...buttons(shelf), ...buttons(box)]) {
      expect(item.icon ? item.icon in TOOL_ICONS : item.text !== undefined).toBe(true);
    }
  });

  it("show what is on and what can be pressed now", () => {
    const status = statusLineGroups(state(), actions);
    expect([byId(status, "constrain.x").pressed, byId(status, "constrain.y").pressed, byId(status, "snap.grid").pressed, byId(status, "snap.angle").pressed]).toEqual([true, false, true, false]);
    expect([byId(status, "edit.undo").enabled, byId(statusLineGroups(state({ undoLabel: "Move" }), actions), "edit.undo").label]).toEqual([false, "Undo Move"]);
    expect(byId(status, "constrain.xy")).toMatchObject({ text: "XY", shortcut: "F8" });
    // Bind to Space Warp wants one object with geometry and a warp in the scene, and can be turned off while it waits.
    const bind = (changes: Partial<ToolState>) => byId(statusLineGroups(state(changes), actions), "edit.bind_warp");
    expect([bind({}).enabled, bind({ canBind: true }).enabled, bind({ bindingWarp: true }).enabled, bind({ bindingWarp: true }).pressed]).toEqual([false, true, true, true]);
    expect(byId(status, "file.save_as")).toMatchObject({ enabled: true, shortcut: "Ctrl+Shift+S" });
    const shelf = shelfTabs(state({ creating: "box" }), actions);
    expect([byId(shelf, "create.box").pressed, byId(shelf, "create.sphere").pressed]).toEqual([true, false]);
    // Modifiers fit only where the panel would offer them: here Bend, and not Extrude, which wants a shape.
    expect([byId(shelf, "modifier.bend").enabled, byId(shelf, "modifier.twist").enabled, byId(shelf, "modifier.extrude").enabled]).toEqual([true, false, false]);
    const box = toolBoxGroups(state(), actions);
    expect([byId(box, "tool.move").pressed, byId(box, "tool.select").pressed, byId(box, "view.four").pressed, byId(box, "view.single").pressed]).toEqual([true, false, true, false]);
  });

  it("name the pointer gestures beside each navigation tool, in the platform's keys", () => {
    const box = toolBoxGroups(state({ navigation: "zoom" }), actions);
    expect(box.find((group) => group.id === "navigation")!.buttons.map((item) => [item.id, item.pressed ?? false])).toEqual([
      ["view.extents", false], ["view.zoom", true], ["view.pan", false], ["view.orbit", false],
    ]);
    expect([byId(box, "view.zoom").details, byId(box, "view.pan").details, byId(box, "view.orbit").details]).toEqual([
      ["Mouse wheel", "Alt + right-drag: right or up zooms in"],
      ["Middle-drag", "Alt + middle-drag", "Shift+Alt + drag, with no middle button", "With the tool on, Shift + drag: one direction only"],
      ["Alt + drag", "With the tool on, Shift + drag: one direction only", "Perspective views"],
    ]);
    const mac = toolBoxGroups(state({ mac: true }), actions);
    expect([byId(mac, "view.zoom").details, byId(mac, "view.pan").details?.[2]]).toEqual([
      ["Mouse wheel", "⌥ + right-drag: right or up zooms in", "⌃⌥ + drag, with no right button"], "⇧⌥ or ⌥⌘ + drag, with no middle button",
    ]);
  });

  it("run the same actions as the menus and keys", () => {
    calls.length = 0;
    const run = (groups: readonly ToolGroup[], id: string) => byId(groups, id).run();
    run(shelfTabs(state(), actions), "create.box");
    run(shelfTabs(state(), actions), "modifier.bend");
    run(statusLineGroups(state(), actions), "constrain.zx");
    run(statusLineGroups(state(), actions), "file.save_as");
    run(statusLineGroups(state({ canBind: true }), actions), "edit.bind_warp");
    run(toolBoxGroups(state(), actions), "tool.rotate");
    run(toolBoxGroups(state(), actions), "view.pan");
    // Four Views is already shown; Single View maximizes.
    run(toolBoxGroups(state(), actions), "view.four");
    run(toolBoxGroups(state(), actions), "view.single");
    expect(calls).toEqual(["create box", "addModifier bend", "constrain zx", "saveAs", "pickWarp", "chooseTool rotate", "navigate pan", "toggleMaximize"]);
  });
});

describe("the bars on screen", () => {
  globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
  let dispose: (() => void) | undefined;
  afterEach(() => { dispose?.(); dispose = undefined; document.body.textContent = ""; });
  const mount = (view: (help: (text: string | undefined) => void) => ReturnType<typeof StatusLine>) => {
    const helps: (string | undefined)[] = [];
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => view((text) => helps.push(text)), root);
    return { root, helps };
  };
  const key = (target: Element, name: string) => target.dispatchEvent(new KeyboardEvent("keydown", { key: name, bubbles: true, cancelable: true }));

  it("fold a status line group away behind its handle, and say what a button does while the pointer rests on it", () => {
    const { root, helps } = mount((help) => <StatusLine groups={statusLineGroups(state(), actions)} onHelp={help} />);
    const count = () => root.querySelectorAll(".sb-bar-button").length;
    const handle = root.querySelector<HTMLButtonElement>('[data-group="file"] .sb-bar-handle')!;
    const before = count();
    handle.click();
    expect([before - count(), handle.getAttribute("aria-expanded"), handle.getAttribute("aria-label")]).toEqual([4, "false", "Show File"]);
    handle.click();
    expect(count()).toBe(before);
    const link = root.querySelector('[data-id="edit.link"]')!;
    link.dispatchEvent(new PointerEvent("pointerenter"));
    root.querySelector(".sb-status-line")!.dispatchEvent(new PointerEvent("pointerleave"));
    expect(helps).toEqual(["Select and Link: drag from an object to its new parent.", undefined]);
  });

  it("name each button and its key in a tooltip the moment the pointer reaches it, a disabled one too, instead of a late title", async () => {
    const { root } = mount((help) => <StatusLine groups={statusLineGroups(state(), actions)} onHelp={help} />);
    const tip = () => document.querySelector('[role="tooltip"]');
    const open = root.querySelector('[data-id="file.open"]')!;
    open.dispatchEvent(new PointerEvent("pointerenter"));
    expect([tip()?.textContent, tip()?.querySelector(".sb-tip-key")?.textContent, open.getAttribute("aria-describedby") === tip()?.id, open.hasAttribute("title")])
      .toEqual(["OpenCtrl+O", "Ctrl+O", true, false]);
    // Pressing the button puts its tooltip away at once.
    open.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
    expect(tip()).toBeNull();
    const undo = root.querySelector<HTMLButtonElement>('[data-id="edit.undo"]')!;
    undo.dispatchEvent(new PointerEvent("pointerenter"));
    expect([undo.disabled, tip()?.textContent]).toEqual([true, "UndoCtrl+Z"]);
    undo.dispatchEvent(new PointerEvent("pointerleave"));
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(tip()).toBeNull();
  });

  it("identifies Orbit by both names and activates viewport navigation", () => {
    const { root, helps } = mount((help) => <ToolBox groups={toolBoxGroups(state(), actions)} onHelp={help} />);
    const orbit = root.querySelector<HTMLButtonElement>('[data-id="view.orbit"]')!;
    orbit.dispatchEvent(new PointerEvent("pointerenter"));
    expect(orbit.getAttribute("aria-label")).toBe("Orbit (Arc Rotate)");
    expect(document.querySelector('[role="tooltip"]')?.textContent).toContain("Orbit (Arc Rotate)");
    expect(helps.at(-1)).toContain("Orbit (Arc Rotate)");
    calls.length = 0;
    orbit.click();
    expect(calls).toEqual(["navigate orbit"]);
  });

  it("stand the status line and the shelf side by side, the shelf's buttons under its tabs", () => {
    const { root } = mount((help) => <TopBars status={statusLineGroups(state(), actions)} shelf={shelfTabs(state(), actions)} onHelp={help} />);
    const band = root.querySelector(".sb-top-bars")!;
    expect([...band.children].map((child) => child.className)).toEqual(["sb-status-line", "sb-shelf"]);
    // The status line's groups stand their buttons in two rows: as many columns as half their buttons.
    const columns = (id: string) => band.querySelector<HTMLElement>(`[data-group="${id}"]`)!.style.getPropertyValue("--sb-columns");
    expect(["file", "history", "hierarchy", "constraints", "snaps", "rendering"].map(columns)).toEqual(["2", "1", "2", "3", "1", "2"]);
    const shelf = band.querySelector(".sb-shelf")!;
    expect([...shelf.children].map((child) => child.getAttribute("role") ?? child.getAttribute("aria-label"))).toEqual(["tablist", "tabpanel"]);
    expect([band.querySelector('[data-id="view.command_panel"]'), band.querySelector('[data-group="rendering"] [data-id="animation.track_view"]') !== null]).toEqual([null, true]);
    expect(shelf.querySelector('[role="tabpanel"] [data-id="create.box"]')).not.toBeNull();
    [...root.querySelectorAll<HTMLButtonElement>('[role="tab"]')].find((tab) => tab.textContent === "Modifiers")!.click();
    expect([shelf.querySelector('.sb-shelf-row [data-id="modifier.bend"]') !== null, root.querySelector('.sb-shelf-row [data-id="create.box"]')]).toEqual([true, null]);
  });

  it("leave the keyboard focus where it was when a button, handle or tab is pressed, and give the help line up once a button is used", () => {
    const { root, helps } = mount((help) => <TopBars status={statusLineGroups(state(), actions)} shelf={shelfTabs(state(), actions)} onHelp={help} />);
    const press = (target: Element) => { const event = new MouseEvent("mousedown", { bubbles: true, cancelable: true, button: 0 }); target.dispatchEvent(event); return event.defaultPrevented; };
    const snap = root.querySelector<HTMLButtonElement>('[data-id="snap.grid"]')!;
    expect([press(snap), press(root.querySelector(".sb-bar-handle")!), press(root.querySelector('[role="tab"]')!)]).toEqual([true, true, true]);
    snap.dispatchEvent(new PointerEvent("pointerenter"));
    snap.click();
    expect([helps.at(-2), helps.at(-1)]).toEqual(["Snap to Grid Points", undefined]);
  });

  it("keep a stop for Tab on the first handle when every group is folded away", () => {
    const { root } = mount((help) => <StatusLine groups={statusLineGroups(state(), actions)} onHelp={help} />);
    for (const handle of root.querySelectorAll<HTMLButtonElement>(".sb-bar-handle")) handle.click();
    expect([...root.querySelectorAll<HTMLButtonElement>("button")].filter((item) => item.tabIndex === 0).map((item) => item.getAttribute("aria-label"))).toEqual(["Show File"]);
  });

  it("make each bar one stop for Tab, the arrow keys moving within it", () => {
    const { root } = mount((help) => <ToolBox groups={toolBoxGroups(state(), actions)} onHelp={help} />);
    const tabbable = () => [...root.querySelectorAll<HTMLButtonElement>("button")].filter((item) => item.tabIndex === 0).map((item) => item.dataset.id);
    expect(tabbable()).toEqual(["tool.select"]);
    const bar = root.querySelector(".sb-tool-box")!;
    root.querySelector<HTMLButtonElement>('[data-id="tool.select"]')!.focus();
    key(bar, "ArrowDown");
    expect((document.activeElement as HTMLElement).dataset.id).toBe("tool.move");
    key(bar, "End");
    expect([(document.activeElement as HTMLElement).dataset.id, tabbable()]).toEqual(["view.four", ["view.four"]]);
    key(bar, "ArrowDown");
    expect((document.activeElement as HTMLElement).dataset.id).toBe("tool.select");
  });

  it("leave a field being typed in when a button is pressed, so what was typed commits before the button acts", () => {
    const { root } = mount((help) => <TopBars status={statusLineGroups(state(), actions)} shelf={shelfTabs(state(), actions)} onHelp={help} />);
    const field = document.body.appendChild(document.createElement("input"));
    let blurred = false;
    field.addEventListener("blur", () => { blurred = true; });
    field.focus();
    const event = new MouseEvent("mousedown", { bubbles: true, cancelable: true, button: 0 });
    root.querySelector('[data-id="snap.grid"]')!.dispatchEvent(event);
    expect([blurred, document.activeElement === field, event.defaultPrevented]).toEqual([true, false, true]);
    field.remove();
  });
});
