// @vitest-environment node
import { describe, expect, it } from "vitest";
import { commandFor, isMacPlatform, shortcutLabel, type KeyLike } from "../src/app/keys";
import { studioMenus, type MenuActions, type MenuItem, type MenuState } from "../src/app/menus";

const key = (code: string, modifiers: Partial<KeyLike> = {}): KeyLike =>
  ({ key: "", code, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...modifiers });
const actions = new Proxy({}, { get: () => () => undefined }) as MenuActions;
const state: MenuState = { busy: false, canOpen: true, canSave: true, canExport: true, gridVisible: true, maximized: false, activeView: "perspective", mac: false };
const items = (menus: ReturnType<typeof studioMenus>) =>
  new Map(menus.flatMap((menu) => menu.entries).filter((entry): entry is MenuItem => entry.kind === "item").map((item) => [item.id, item]));

describe("keyboard", () => {
  it("maps platform file shortcuts and Max view keys", () => {
    expect(commandFor(key("KeyS", { metaKey: true }), true)).toBe("save");
    expect(commandFor(key("KeyS", { metaKey: true, shiftKey: true }), true)).toBe("save_as");
    expect(commandFor(key("KeyS", { ctrlKey: true }), true)).toBeUndefined();
    expect(commandFor(key("KeyO", { ctrlKey: true }), false)).toBe("open");
    expect(commandFor(key("KeyW", { altKey: true }), false)).toBe("toggle_maximize");
    expect(commandFor(key("KeyT"), false)).toBe("view_top");
    expect(commandFor(key("KeyP"), true)).toBe("view_perspective");
    expect(commandFor(key("KeyG"), false)).toBe("toggle_grid");
    expect(commandFor(key("KeyT", { shiftKey: true }), false)).toBeUndefined();
    expect(commandFor(key("KeyN", { ctrlKey: true }), false)).toBeUndefined();
    expect(commandFor(key("F5"), false)).toBeUndefined();
  });

  it("labels shortcuts for each platform", () => {
    expect(isMacPlatform("MacIntel")).toBe(true);
    expect(isMacPlatform("Win32")).toBe(false);
    expect([shortcutLabel("save", true), shortcutLabel("save", false), shortcutLabel("save_as", false)]).toEqual(["⌘S", "Ctrl+S", "Ctrl+Shift+S"]);
  });
});

describe("main menu", () => {
  it("has the owner's top-level menus with planned areas shown as unavailable", () => {
    const menus = studioMenus(state, actions);
    expect(menus.map((menu) => menu.label)).toEqual(["File", "Edit", "View", "Model", "Animation", "Materials", "Rendering", "Help"]);
    const all = items(menus);
    for (const id of ["model.none", "animation.none", "materials.none", "rendering.none", "edit.undo"]) expect(all.get(id)?.enabled).toBe(false);
    expect(all.get("view.perspective")?.checked).toBe(true);
    expect(all.get("view.top")?.checked).toBe(false);
    expect(all.get("file.save")?.shortcut).toBe("Ctrl+S");
  });

  it("disables file actions while one runs or when the host does not offer them", () => {
    const busy = items(studioMenus({ ...state, busy: true }, actions));
    expect(["file.new", "file.open", "file.save", "file.save_as", "file.export"].map((id) => busy.get(id)?.enabled)).toEqual([false, false, false, false, false]);
    const readOnly = items(studioMenus({ ...state, canSave: false, canExport: false }, actions));
    expect([readOnly.get("file.open")?.enabled, readOnly.get("file.save")?.enabled, readOnly.get("file.export")?.enabled]).toEqual([true, false, false]);
    expect(readOnly.get("file.scene")?.enabled).toBe(true);
  });
});
