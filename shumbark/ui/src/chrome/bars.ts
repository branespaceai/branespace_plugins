/**
 * The status line, the shelf and the tool box as plain data, like the menus: what each button shows and says,
 * whether it can be pressed now and whether it is on, so their contents and states are testable without a DOM.
 * The status line holds the commands used all the time in groups that fold away; the shelf holds what the Studio
 * makes and does, a tab for each kind of work; the tool box holds the transform tools, viewport navigation and
 * the viewport layouts. Buttons run the same actions as the menus and the keys.
 */
import { CONSTRAINT_LABELS, createLabel, type CreateKind, type MainTool } from "../app/editing";
import { shortcutLabel, type Command } from "../app/keys";
import type { MenuActions, MenuState } from "./menus";
import { AIMED, AIMED_KINDS, BONE_KIND, CAMERA_KIND, DUMMY_KIND } from "../document/lights";
import { BOOLEAN_KIND, LOFT_KIND } from "../document/nodes";
import { MODIFIER_KINDS, MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import { PRIMITIVE_KINDS } from "../geometry/objects/primitives";
import { PARTICLE_KINDS } from "../geometry/particles/systems";
import { WARP_KINDS } from "../geometry/particles/warps";
import { LINE_KIND, SHAPE_KINDS } from "../geometry/shapes/parametric";
import type { Constraint } from "../interaction/constraints";
import type { DragTool } from "../viewports/ViewportArea";
import type { ToolIconName } from "./icons";

export interface ToolButton {
  readonly id: string;
  /** The button's name, read out by assistive technology and shown as its tooltip with the shortcut. */
  readonly label: string;
  /** A short picture, or `text` for the axis buttons. */
  readonly icon?: ToolIconName;
  readonly text?: string;
  readonly shortcut?: string;
  /** More ways to reach it (the viewport navigation's pointer gestures), a line each in its tooltip. */
  readonly details?: readonly string[];
  /** What the help line says while the pointer rests on the button; the label when absent. */
  readonly hint?: string;
  readonly enabled: boolean;
  /** For tools and toggles: whether it is on. */
  readonly pressed?: boolean;
  readonly run: () => void;
}
export interface ToolGroup {
  readonly id: string;
  readonly label: string;
  readonly buttons: readonly ToolButton[];
}

/** What the bars show besides what the menus know. */
export interface ToolState extends MenuState {
  readonly tool: MainTool["kind"];
  readonly constraint: Constraint;
  readonly snapping: boolean;
  readonly angleSnapping: boolean;
  readonly ik: boolean;
  /** Whether Bind to Space Warp can start (one object with geometry selected, and a space warp to bind it to), and whether it waits for the click on the warp. */
  readonly canBind: boolean;
  readonly bindingWarp: boolean;
  readonly navigation: DragTool;
  /** The modifiers that fit above the current stack entry of the one selected object; none without one. */
  readonly offered: ReadonlySet<ModifierKind>;
}
export interface ToolActions extends MenuActions {
  chooseTool(kind: "select" | "move" | "rotate" | "scale"): void;
  constrain(axis: Constraint): void;
  toggleSnap(): void;
  toggleAngleSnap(): void;
  toggleIk(): void;
  /** Bind to Space Warp: wait for a click on the warp the selected object should follow, or stop waiting. */
  pickWarp(): void;
  /** Pan View or Orbit on, or back to selecting when it already is. */
  navigate(tool: Exclude<DragTool, "select">): void;
  addModifier(kind: ModifierKind): void;
}

/** The icon of what the creation tool makes: each kind's own picture. */
export const createIcon = (kind: CreateKind): ToolIconName => (kind === BONE_KIND ? "bones" : kind);
export const modifierIcon = (kind: ModifierKind): ToolIconName => (kind === "material" ? "material_id" : kind);

function builders(state: ToolState) {
  const key = (command: Command) => shortcutLabel(command, state.mac);
  const button = (id: string, label: string, icon: ToolIconName, run: () => void,
    options: { enabled?: boolean; pressed?: boolean; shortcut?: string; hint?: string; details?: readonly string[] } = {}): ToolButton =>
    ({ id, label, icon, run, enabled: options.enabled ?? true,
      ...(options.pressed === undefined ? {} : { pressed: options.pressed }),
      ...(options.shortcut ? { shortcut: options.shortcut } : {}), ...(options.hint ? { hint: options.hint } : {}),
      ...(options.details ? { details: options.details } : {}) });
  return { key, button };
}

/**
 * The pointer gestures that navigate a viewport whatever tool is on (see `gestureFor`), as the navigation
 * buttons' tooltips and the shortcuts list give them, in the platform's names for the keys.
 */
export function navigationGestures(mac: boolean): Readonly<Record<"zoom" | "pan" | "orbit", readonly string[]>> {
  const alt = mac ? "⌥" : "Alt";
  return {
    zoom: ["Mouse wheel", `${alt} + right-drag: right or up zooms in`, ...(mac ? ["⌃⌥ + drag, with no right button"] : [])],
    pan: ["Middle-drag", `${alt} + middle-drag`, `${mac ? "⇧⌥ or ⌥⌘" : "Shift+Alt"} + drag, with no middle button`],
    orbit: [`${alt} + drag`],
  };
}
/** What Shift does to the tools' own drags, in their tooltips (with Alt and the left button it pans instead). */
const ONE_WAY = "With the tool on, Shift + drag: one direction only";

/**
 * The status line's groups, left to right, each with an even number of buttons, so that it fills both of its rows
 * and no button stands alone. A group's buttons fill its top row and then its bottom row, so a group of four is
 * listed row by row to stand its pairs one above the other: New over Open and Save over Save As; Select and Link
 * over Unlink Selection, and Bind to Space Warp (the classic modeller's third linking button) over Interactive IK;
 * Track View over the Material Editor, and Render Setup over Render.
 */
export function statusLineGroups(state: ToolState, actions: ToolActions): ToolGroup[] {
  const { key, button } = builders(state);
  const files = !state.busy;
  const constraints = (["x", "y", "z", "xy", "yz", "zx"] as const).map((axis, index): ToolButton => ({
    id: `constrain.${axis}`, text: CONSTRAINT_LABELS[axis], enabled: true, pressed: state.constraint === axis, run: () => actions.constrain(axis),
    label: axis.length === 2 ? `Restrict to the ${CONSTRAINT_LABELS[axis]} Plane` : `Restrict to ${CONSTRAINT_LABELS[axis]}`,
    shortcut: axis.length === 2 ? "F8" : `F${5 + index}`,
    hint: axis.length === 2 ? `Moves stay in the ${CONSTRAINT_LABELS[axis]} plane; F8 goes round the planes.` : `Moves and rotations follow the ${CONSTRAINT_LABELS[axis]} axis.`,
  }));
  return [
    { id: "file", label: "File", buttons: [
      button("file.new", "New Scene", "new", actions.newScene, { enabled: files }),
      button("file.save", "Save", "save", actions.save, { enabled: files && state.canSave, shortcut: key("save") }),
      button("file.open", "Open", "open", actions.open, { enabled: files && state.canOpen, shortcut: key("open") }),
      button("file.save_as", "Save As", "save_as", actions.saveAs, { enabled: files && state.canSave, shortcut: key("save_as") }),
    ] },
    { id: "history", label: "Undo and Redo", buttons: [
      button("edit.undo", state.undoLabel ? `Undo ${state.undoLabel}` : "Undo", "undo", actions.undo, { enabled: state.undoLabel !== undefined, shortcut: key("undo") }),
      button("edit.redo", state.redoLabel ? `Redo ${state.redoLabel}` : "Redo", "redo", actions.redo, { enabled: state.redoLabel !== undefined, shortcut: key("redo") }),
    ] },
    { id: "hierarchy", label: "Linking", buttons: [
      button("edit.link", "Select and Link", "link", actions.selectAndLink, { pressed: state.linking, hint: "Select and Link: drag from an object to its new parent." }),
      button("edit.bind_warp", "Bind to Space Warp", "bind_warp", actions.pickWarp, { enabled: state.canBind || state.bindingWarp, pressed: state.bindingWarp,
        hint: "Bind to Space Warp: then click the space warp the selected object should follow." }),
      button("edit.unlink", "Unlink Selection", "unlink", actions.unlinkSelection, { enabled: state.canUnlink }),
      button("edit.ik", "Interactive IK", "ik", actions.toggleIk, { pressed: state.ik, hint: "Interactive IK: moving the end of a chain turns the joints above it." }),
    ] },
    { id: "constraints", label: "Axis Constraints", buttons: constraints },
    { id: "snaps", label: "Snaps", buttons: [
      button("snap.grid", "Snap to Grid Points", "snap", actions.toggleSnap, { pressed: state.snapping, shortcut: key("toggle_snap") }),
      button("snap.angle", "Angle Snap", "angle_snap", actions.toggleAngleSnap, { pressed: state.angleSnapping, shortcut: key("toggle_angle_snap"), hint: "Angle Snap: rotations go in 5° steps." }),
    ] },
    { id: "rendering", label: "Editors and Rendering", buttons: [
      button("animation.track_view", "Track View", "track_view", actions.trackView, { pressed: state.trackViewOpen }),
      button("rendering.setup", "Render Setup", "render_setup", actions.renderSetup, { shortcut: key("render_setup") }),
      button("materials.editor", "Material Editor", "material_editor", actions.materialEditor, { pressed: state.materialEditorOpen, shortcut: key("material_editor") }),
      button("rendering.render", "Render", "render", actions.render, { enabled: !state.busy, shortcut: key("render"), hint: "Render the active viewport." }),
    ] },
  ];
}

/** The shelf's tabs. Buttons that make something turn the creation tool on, or off again when it already is. */
export function shelfTabs(state: ToolState, actions: ToolActions): ToolGroup[] {
  const { key, button } = builders(state);
  const make = (kind: CreateKind) => button(`create.${kind}`, createLabel(kind), createIcon(kind), () => actions.create(kind), { pressed: state.creating === kind });
  const modifier = (kind: ModifierKind) => button(`modifier.${kind}`, `Add ${MODIFIERS[kind].label}`, modifierIcon(kind), () => actions.addModifier(kind), {
    enabled: state.offered.has(kind),
    hint: MODIFIERS[kind].shapesOnly ? `${MODIFIERS[kind].label}: add it to the selected shape.` : `${MODIFIERS[kind].label}: add it to the selected object's stack.`,
  });
  const selected = state.hasSelection;
  return [
    { id: "objects", label: "Objects", buttons: [...PRIMITIVE_KINDS.map(make), make(BOOLEAN_KIND), make(LOFT_KIND)] },
    { id: "shapes", label: "Shapes", buttons: [make(LINE_KIND), ...SHAPE_KINDS.map(make),
      button("model.convert_spline", "Convert to Editable Spline", "editable_spline", actions.convertToSpline, { enabled: selected })] },
    { id: "modifiers", label: "Modifiers", buttons: [...MODIFIER_KINDS.map(modifier),
      button("model.convert", "Convert to Editable Mesh", "editable_mesh", actions.convertToMesh, { enabled: selected })] },
    { id: "lights", label: "Lights & Cameras", buttons: [
      ...AIMED_KINDS.filter((kind) => kind !== "target_camera").flatMap((kind) => [make(kind), make(AIMED[kind].base)]),
      make("omni"), make("sun"), make("target_camera"), make(CAMERA_KIND),
      button("model.camera_from_view", "Create Camera From View", "camera_from_view", actions.cameraFromView, { enabled: state.activeView === "perspective", shortcut: key("camera_from_view") }),
      make(DUMMY_KIND),
    ] },
    { id: "animation", label: "Animation", buttons: [
      button("animation.auto_key", "Auto Key", "auto_key", actions.toggleAutoKey, { pressed: state.autoKey, hint: "Auto Key: changes at frames other than 0 become keys." }),
      button("animation.previous_key", "Previous Key", "previous_key", actions.previousKey, { enabled: state.selectionKeyed }),
      button("animation.next_key", "Next Key", "next_key", actions.nextKey, { enabled: state.selectionKeyed }),
      button("animation.delete_keys", "Delete Selection's Keys at This Frame", "delete_keys", actions.deleteKeysNow, { enabled: state.keyedNow }),
      button("animation.track_view", "Track View", "track_view", actions.trackView, { pressed: state.trackViewOpen }),
      button("animation.time", "Time Configuration", "time_config", actions.timeConfig),
      make(BONE_KIND),
      button("tools.snapshot", "Snapshot", "snapshot", actions.snapshot, { enabled: selected }),
    ] },
    { id: "effects", label: "Effects", buttons: [...PARTICLE_KINDS.map(make), ...WARP_KINDS.map(make)] },
    { id: "tools", label: "Tools", buttons: [
      button("edit.select_by_name", "Select by Name", "select_by_name", actions.selectByName, { enabled: state.hasObjects, shortcut: key("select_by_name") }),
      button("tools.named_sets", "Named Selection Sets", "named_sets", actions.namedSelections),
      button("tools.mirror", "Mirror", "mirror", actions.mirror, { enabled: selected }),
      button("tools.array", "Array", "array", actions.array, { enabled: selected }),
      button("tools.align", "Align", "align", actions.align, { enabled: selected }),
      button("tools.spacing", "Spacing Tool", "spacing", actions.spacing, { enabled: selected }),
      button("edit.clone", "Clone", "clone", actions.cloneSelection, { enabled: selected, shortcut: key("clone") }),
      button("group.group", "Group", "group", actions.group, { enabled: selected }),
      button("group.ungroup", "Ungroup", "ungroup", actions.ungroup, { enabled: state.groupSelected }),
      button("view.hide", "Hide Selection", "hide", actions.hideSelection, { enabled: selected }),
      button("view.unhide", "Unhide All", "unhide", actions.unhideAll, { enabled: state.hasHidden }),
      button("view.freeze", "Freeze Selection", "freeze", actions.freezeSelection, { enabled: selected }),
      button("view.unfreeze", "Unfreeze All", "unfreeze", actions.unfreezeAll, { enabled: state.hasFrozen }),
      button("edit.delete", "Delete", "delete", actions.deleteSelection, { enabled: selected, shortcut: key("delete") }),
    ] },
    { id: "rendering", label: "Rendering", buttons: [
      button("rendering.render", "Render", "render", actions.render, { enabled: !state.busy, shortcut: key("render") }),
      button("rendering.setup", "Render Setup", "render_setup", actions.renderSetup, { shortcut: key("render_setup") }),
      button("rendering.last", "Show Last Rendering", "last_rendering", actions.showLastRendering, { enabled: state.hasRendering }),
      button("rendering.environment", "Environment", "environment", actions.environment, { shortcut: key("environment") }),
      button("materials.editor", "Material Editor", "material_editor", actions.materialEditor, { pressed: state.materialEditorOpen, shortcut: key("material_editor") }),
      button("materials.remove", "Remove Material from Selection", "remove_material", actions.removeMaterial, { enabled: selected }),
    ] },
  ];
}

/** The tool box down the viewports' left side: the transform tools, navigation, then the two layouts. */
export function toolBoxGroups(state: ToolState, actions: ToolActions): ToolGroup[] {
  const { key, button } = builders(state);
  const tool = (kind: "select" | "move" | "rotate" | "scale", label: string, command: Command) =>
    button(`tool.${kind}`, label, kind, () => actions.chooseTool(kind), { pressed: state.tool === kind, shortcut: key(command) });
  const gestures = navigationGestures(state.mac);
  return [
    { id: "transform", label: "Tools", buttons: [
      tool("select", "Select Object", "tool_select"), tool("move", "Select and Move", "tool_move"),
      tool("rotate", "Select and Rotate", "tool_rotate"), tool("scale", "Select and Uniform Scale", "tool_scale"),
    ] },
    { id: "navigation", label: "Viewport Navigation", buttons: [
      button("view.extents", "Zoom Extents All", "extents", actions.zoomExtentsAll, { shortcut: key("zoom_extents_all") }),
      button("view.zoom", "Zoom", "zoom", () => actions.navigate("zoom"),
        { pressed: state.navigation === "zoom", hint: "Zoom: drag up or right in a viewport to zoom in, down or left to zoom out.", details: gestures.zoom }),
      button("view.pan", "Pan View", "pan", () => actions.navigate("pan"),
        { pressed: state.navigation === "pan", hint: "Pan View: drag in a viewport (or drag with the middle button).", details: [...gestures.pan, ONE_WAY] }),
      button("view.orbit", "Orbit (Arc Rotate)", "orbit", () => actions.navigate("orbit"),
        { pressed: state.navigation === "orbit", hint: `Orbit (Arc Rotate) by dragging in a Perspective viewport (or ${state.mac ? "⌥" : "Alt"} + drag).`, details: [...gestures.orbit, ONE_WAY, "Perspective views"] }),
    ] },
    { id: "layouts", label: "Viewport Layouts", buttons: [
      button("view.single", "Single View", "single_view", () => { if (!state.maximized) actions.toggleMaximize(); },
        { pressed: state.maximized, shortcut: key("toggle_maximize"), hint: "Single View: the active viewport fills the area." }),
      button("view.four", "Four Views", "four_views", () => { if (state.maximized) actions.toggleMaximize(); },
        { pressed: !state.maximized, shortcut: key("toggle_maximize"), hint: "Four Views: Top, Front, Left and Perspective." }),
    ] },
  ];
}
