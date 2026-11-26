// @vitest-environment node
import { describe, expect, it } from "vitest";
import { commandFor, isMacPlatform, shortcutLabel, type KeyLike } from "../../src/app/keys";
import { studioMenus, type MenuActions, type MenuItem, type MenuState } from "../../src/chrome/menus";

const key = (code: string, modifiers: Partial<KeyLike> = {}): KeyLike =>
  ({ key: "", code, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...modifiers });
const actions = new Proxy({}, { get: () => () => undefined }) as MenuActions;
const state: MenuState = {
  busy: false, canOpen: true, canSave: true, canExport: true, gridVisible: true, maximized: false, activeView: "perspective",
  activeDisplay: { wireframe: false, shaded: "smooth", edgedFaces: false }, hasObjects: false, hasSelection: false, hasHidden: false, hasFrozen: false, canFetch: false,
  hasCameras: false, materialEditorOpen: false, canOpenConversation: false, trackViewOpen: false, hasRendering: false, autoKey: false, playing: false, selectionKeyed: false, keyedNow: false, mac: false,
  linking: false, canUnlink: false, groupSelected: false, closedGroupSelected: false, inOpenGroup: false, openMemberSelected: false, hasGroups: false,
  bars: { status_line: true, shelf: true, tool_box: true, command_panel: true },
};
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
    expect(commandFor(key("F2"), false)).toBeUndefined();
    expect([commandFor(key("KeyQ"), false), commandFor(key("KeyW"), false), commandFor(key("KeyS"), false), commandFor(key("KeyH"), false)])
      .toEqual(["tool_select", "tool_move", "toggle_snap", "select_by_name"]);
    expect([commandFor(key("KeyA", { ctrlKey: true }), false), commandFor(key("KeyD", { metaKey: true }), true), commandFor(key("Backspace"), true)])
      .toEqual(["select_all", "select_none", "delete"]);
    expect(["KeyE", "KeyR", "KeyA", "F5", "F6", "F7", "F8"].map((code) => commandFor(key(code), false)))
      .toEqual(["tool_rotate", "tool_scale", "toggle_angle_snap", "constrain_x", "constrain_y", "constrain_z", "cycle_plane"]);
    expect([commandFor(key("KeyV", { metaKey: true }), true), commandFor(key("KeyV"), false), shortcutLabel("clone", false)]).toEqual(["clone", undefined, "Ctrl+V"]);
    // Some synthetic and assistive inputs send no `code`; letters and named keys still work.
    expect([commandFor(key("", { key: "v", metaKey: true }), true), commandFor(key("", { key: "F5" }), false), commandFor(key("", { key: "é" }), false)])
      .toEqual(["clone", "constrain_x", undefined]);
  });

  it("maps undo, redo and the viewport shading keys", () => {
    expect([commandFor(key("KeyZ", { metaKey: true }), true), commandFor(key("KeyZ", { metaKey: true, shiftKey: true }), true)]).toEqual(["undo", "redo"]);
    expect([commandFor(key("KeyZ", { ctrlKey: true }), false), commandFor(key("KeyY", { ctrlKey: true }), false)]).toEqual(["undo", "redo"]);
    expect(commandFor(key("KeyY", { metaKey: true }), true)).toBeUndefined();
    expect(commandFor(key("KeyZ"), false)).toBe("zoom_extents_all");
    expect([commandFor(key("F3"), false), commandFor(key("F4"), true)]).toEqual(["toggle_wireframe", "toggle_edged_faces"]);
    expect([shortcutLabel("undo", true), shortcutLabel("redo", true), shortcutLabel("redo", false)]).toEqual(["⌘Z", "⇧⌘Z", "Ctrl+Y"]);
  });

  it("labels shortcuts for each platform", () => {
    expect(isMacPlatform("MacIntel")).toBe(true);
    expect(isMacPlatform("Win32")).toBe(false);
    expect([shortcutLabel("save", true), shortcutLabel("save", false), shortcutLabel("save_as", false)]).toEqual(["⌘S", "Ctrl+S", "Ctrl+Shift+S"]);
  });
});

describe("main menu", () => {
  it("opens this window's conversation from the AI menu only when Branespace offers it", () => {
    let opened = 0;
    const withAi = { ...actions, openConversation: () => { opened++; } } as MenuActions;
    const ai = (open: boolean) => studioMenus({ ...state, canOpenConversation: open }, withAi).find((menu) => menu.id === "ai")!;
    expect(ai(false).entries).toEqual([expect.objectContaining({ id: "ai.conversation", label: "Open Conversation", enabled: false })]);
    const entry = ai(true).entries[0] as MenuItem;
    expect(entry.enabled).toBe(true);
    entry.run?.();
    expect(opened).toBe(1);
  });

  it("has the owner's top-level menus, with what needs a selection or keys unavailable without them", () => {
    const menus = studioMenus(state, actions);
    expect(menus.map((menu) => menu.label)).toEqual(["File", "Edit", "Tools", "Group", "View", "Model", "Animation", "Materials", "Rendering", "AI", "Help"]);
    const all = items(menus);
    for (const id of ["animation.next_key", "animation.delete_keys", "edit.undo", "edit.delete", "edit.select_all"]) expect(all.get(id)?.enabled).toBe(false);
    expect([all.get("animation.auto_key")?.checked, all.get("animation.play")?.label, all.get("animation.play")?.shortcut]).toEqual([false, "Play", "/"]);
    expect(studioMenus({ ...state, playing: true, autoKey: true }, actions).flatMap((menu) => menu.entries).filter((entry) => entry.kind === "item" && entry.id.startsWith("animation.") && (entry.checked || entry.label === "Stop")).length).toBe(2);
    expect([all.get("model.box")?.enabled, all.get("model.box")?.checked, all.get("model.plane")?.label]).toEqual([true, false, "Plane"]);
    expect(all.get("view.perspective")?.checked).toBe(true);
    expect(all.get("view.top")?.checked).toBe(false);
    expect(all.get("file.save")?.shortcut).toBe("Ctrl+S");
    expect([all.get("view.wireframe")?.checked, all.get("view.edged")?.checked, all.get("view.traced")?.checked]).toEqual([false, false, false]);
    expect(items(studioMenus({ ...state, activeDisplay: { wireframe: false, shaded: "traced", edgedFaces: false } }, actions)).get("view.traced")?.checked).toBe(true);
  });

  it("offers the Tools menu for a selection, and target lights and cameras", () => {
    const all = items(studioMenus(state, actions));
    expect(["tools.mirror", "tools.array", "tools.align", "tools.snapshot", "tools.spacing", "tools.named_sets"].map((id) => all.get(id)?.enabled))
      .toEqual([false, false, false, false, false, true]);
    expect(items(studioMenus({ ...state, hasSelection: true }, actions)).get("tools.array")?.enabled).toBe(true);
    expect(["model.target_spot", "model.target_direct", "model.target_area", "model.area", "model.target_camera"].map((id) => all.get(id)?.label))
      .toEqual(["Target Spot Light", "Target Direct Light", "Target Area Light", "Free Area Light", "Target Camera"]);
  });

  it("offers lights, cameras, materials and rendering", () => {
    const all = items(studioMenus(state, actions));
    expect(["model.omni", "model.spot", "model.directional", "model.camera"].map((id) => all.get(id)?.label))
      .toEqual(["Omni Light", "Free Spot Light", "Free Direct Light", "Free Camera"]);
    expect([all.get("view.camera")?.enabled, all.get("model.camera_from_view")?.enabled, all.get("model.camera_from_view")?.shortcut]).toEqual([false, true, "Ctrl+C"]);
    expect([all.get("materials.editor")?.shortcut, all.get("materials.remove")?.enabled, all.get("rendering.render")?.shortcut, all.get("rendering.last")?.enabled])
      .toEqual(["M", false, "Shift+Q", false]);
    const camera = items(studioMenus({ ...state, activeCamera: "Camera001", hasCameras: true, hasRendering: true, materialEditorOpen: true }, actions));
    expect([camera.get("view.perspective")?.checked, camera.get("view.camera")?.checked, camera.get("view.camera")?.label]).toEqual([false, true, "Camera: Camera001"]);
    expect([camera.get("rendering.last")?.enabled, camera.get("materials.editor")?.checked]).toEqual([true, true]);
    expect(items(studioMenus({ ...state, activeView: "top" }, actions)).get("model.camera_from_view")?.enabled).toBe(false);
    expect(["KeyC", "KeyM", "Digit8", "F9", "F10"].map((code) => commandFor(key(code), false)))
      .toEqual(["view_camera", "material_editor", "environment", "render", "render_setup"]);
    expect([commandFor(key("KeyQ", { shiftKey: true }), false), commandFor(key("KeyC", { metaKey: true }), true)]).toEqual(["render", "camera_from_view"]);
  });

  it("offers Clone, Hide and Freeze only when they have something to act on", () => {
    const none = items(studioMenus(state, actions));
    expect(["edit.clone", "view.hide", "view.unhide", "view.freeze", "view.unfreeze"].map((id) => none.get(id)?.enabled)).toEqual([false, false, false, false, false]);
    const some = items(studioMenus({ ...state, hasObjects: true, hasSelection: true, hasHidden: true, hasFrozen: true }, actions));
    expect(["edit.clone", "view.hide", "view.hide_unselected", "view.unhide", "view.unfreeze"].map((id) => some.get(id)?.enabled)).toEqual([true, true, true, true, true]);
  });

  it("names the step that Undo and Redo would change", () => {
    const all = items(studioMenus({ ...state, undoLabel: "Create Box001", redoLabel: "Delete Box002" }, actions));
    expect([all.get("edit.undo")?.label, all.get("edit.undo")?.enabled, all.get("edit.redo")?.label]).toEqual(["Undo Create Box001", true, "Redo Delete Box002"]);
  });

  it("disables file actions while one runs or when the host does not offer them", () => {
    const busy = items(studioMenus({ ...state, busy: true }, actions));
    expect(["file.new", "file.open", "file.save", "file.save_as", "file.export"].map((id) => busy.get(id)?.enabled)).toEqual([false, false, false, false, false]);
    const readOnly = items(studioMenus({ ...state, canSave: false, canExport: false }, actions));
    expect([readOnly.get("file.open")?.enabled, readOnly.get("file.save")?.enabled, readOnly.get("file.export")?.enabled]).toEqual([true, false, false]);
    expect(readOnly.get("file.scene")?.enabled).toBe(true);
    // A change set can be pasted where files cannot be opened, though not during a file action.
    expect([readOnly.get("file.apply_changes")?.enabled, busy.get("file.apply_changes")?.enabled]).toEqual([true, false]);
  });
});
