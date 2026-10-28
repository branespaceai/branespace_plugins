/** Keyboard shortcuts, modelled on long-standing 3ds Max keys where the browser allows them. */
import type { SubLevel } from "../geometry/mesh/editing";
import type { Constraint } from "../interaction/tools";
import type { ViewType } from "../viewports/views";

export type Command =
  | "open" | "save" | "save_as" | "undo" | "redo"
  | "toggle_maximize" | "toggle_grid" | "zoom_extents_all" | "cancel_tool"
  | "toggle_wireframe" | "toggle_edged_faces"
  | "tool_select" | "tool_move" | "tool_rotate" | "tool_scale" | "toggle_snap" | "toggle_angle_snap" | `constrain_${Constraint}` | "cycle_plane"
  | "clone" | `sub_${SubLevel}` | "sub_spline"
  | "delete" | "select_all" | "select_none" | "select_invert" | "select_by_name"
  | `view_${ViewType}` | "view_camera" | "camera_from_view"
  | "material_editor" | "render" | "render_setup" | "environment"
  | "toggle_auto_key" | "play" | "previous_frame" | "next_frame" | "go_to_start" | "go_to_end";

export interface KeyLike {
  readonly key: string;
  readonly code: string;
  readonly ctrlKey: boolean;
  readonly metaKey: boolean;
  readonly altKey: boolean;
  readonly shiftKey: boolean;
}

const VIEW_KEYS: Record<string, ViewType> = { KeyT: "top", KeyF: "front", KeyL: "left", KeyP: "perspective", KeyB: "bottom" };
/** Sub-object levels on 1, 2, 4 and 5, as for the classic editable mesh (3 was its triangle level); splines take 1, 2 and 3. */
const LEVEL_KEYS: Record<string, SubLevel> = { Digit1: "vertex", Digit2: "edge", Digit4: "polygon", Digit5: "element" };
/** Axis constraints on F5 to F7, and F8 going round the planes, as in the classic modeller; F5 never reloads the Studio (see App). */
const CONSTRAINT_KEYS: Record<string, Constraint> = { F5: "x", F6: "y", F7: "z" };

export function isMacPlatform(platform: string): boolean {
  return /Mac|iPhone|iPad/i.test(platform);
}

/**
 * The physical key: `code`, so layouts and Option-key characters do not matter. Some synthetic and assistive
 * inputs leave `code` empty; letters and named keys (Escape, Delete, F5) then fall back to `key`.
 */
export function keyCode(event: Pick<KeyLike, "key" | "code">): string {
  if (event.code) return event.code;
  return /^[a-z]$/i.test(event.key) ? `Key${event.key.toUpperCase()}` : event.key;
}

/** The command for a key press, or undefined. */
export function commandFor(event: KeyLike, mac: boolean): Command | undefined {
  const code = keyCode(event);
  const mod = mac ? event.metaKey && !event.ctrlKey : event.ctrlKey && !event.metaKey;
  if (mod && !event.altKey) {
    if (code === "KeyO" && !event.shiftKey) return "open";
    if (code === "KeyS") return event.shiftKey ? "save_as" : "save";
    if (code === "KeyZ") return event.shiftKey ? "redo" : "undo";
    if (code === "KeyY" && !event.shiftKey && !mac) return "redo";
    if (event.shiftKey) return undefined;
    if (code === "KeyA") return "select_all";
    if (code === "KeyD") return "select_none";
    if (code === "KeyI") return "select_invert";
    if (code === "KeyV") return "clone";
    if (code === "KeyC") return "camera_from_view";
    return undefined;
  }
  if (event.ctrlKey || event.metaKey) return undefined;
  if (event.altKey) return code === "KeyW" && !event.shiftKey ? "toggle_maximize" : undefined;
  if (event.shiftKey) return code === "KeyQ" ? "render" : undefined;
  if (code === "Escape") return "cancel_tool";
  if (code === "F3") return "toggle_wireframe";
  if (code === "F4") return "toggle_edged_faces";
  if (code === "Delete" || code === "Backspace") return "delete";
  if (code === "F9") return "render";
  if (code === "F10") return "render_setup";
  if (code === "KeyM") return "material_editor";
  if (code === "Digit8") return "environment";
  if (code === "KeyC") return "view_camera";
  if (code === "KeyQ") return "tool_select";
  if (code === "KeyW") return "tool_move";
  if (code === "KeyE") return "tool_rotate";
  if (code === "KeyR") return "tool_scale";
  if (code === "KeyS") return "toggle_snap";
  if (code === "KeyA") return "toggle_angle_snap";
  const level = LEVEL_KEYS[code];
  if (level) return `sub_${level}`;
  if (code === "Digit3") return "sub_spline";
  const constraint = CONSTRAINT_KEYS[code];
  if (constraint) return `constrain_${constraint}`;
  if (code === "F8") return "cycle_plane";
  if (code === "KeyN") return "toggle_auto_key";
  if (code === "Slash") return "play";
  if (code === "Comma") return "previous_frame";
  if (code === "Period") return "next_frame";
  if (code === "Home") return "go_to_start";
  if (code === "End") return "go_to_end";
  if (code === "KeyH") return "select_by_name";
  if (code === "KeyG") return "toggle_grid";
  if (code === "KeyZ") return "zoom_extents_all";
  const view = VIEW_KEYS[code];
  return view ? `view_${view}` : undefined;
}

/** Shortcut text for menus and the shortcuts list. */
export function shortcutLabel(command: Command, mac: boolean): string | undefined {
  const mod = mac ? "⌘" : "Ctrl+";
  switch (command) {
    case "open": return `${mod}O`;
    case "save": return `${mod}S`;
    case "save_as": return mac ? "⇧⌘S" : "Ctrl+Shift+S";
    case "undo": return `${mod}Z`;
    case "redo": return mac ? "⇧⌘Z" : "Ctrl+Y";
    case "toggle_wireframe": return "F3";
    case "toggle_edged_faces": return "F4";
    case "tool_select": return "Q";
    case "tool_move": return "W";
    case "tool_rotate": return "E";
    case "tool_scale": return "R";
    case "toggle_snap": return "S";
    case "toggle_angle_snap": return "A";
    case "constrain_x": return "F5";
    case "constrain_y": return "F6";
    case "constrain_z": return "F7";
    case "cycle_plane": return "F8";
    case "clone": return `${mod}V`;
    case "sub_vertex": return "1";
    case "sub_edge": return "2";
    case "sub_polygon": return "4";
    case "sub_element": return "5";
    case "sub_spline": return "3";
    case "delete": return "Delete";
    case "select_all": return `${mod}A`;
    case "select_none": return `${mod}D`;
    case "select_invert": return `${mod}I`;
    case "select_by_name": return "H";
    case "toggle_maximize": return mac ? "⌥W" : "Alt+W";
    case "toggle_grid": return "G";
    case "zoom_extents_all": return "Z";
    case "cancel_tool": return "Esc";
    case "view_top": return "T";
    case "view_front": return "F";
    case "view_left": return "L";
    case "view_perspective": return "P";
    case "view_bottom": return "B";
    case "view_camera": return "C";
    case "camera_from_view": return `${mod}C`;
    case "material_editor": return "M";
    case "render": return mac ? "⇧Q" : "Shift+Q";
    case "render_setup": return "F10";
    case "environment": return "8";
    case "toggle_auto_key": return "N";
    case "play": return "/";
    case "previous_frame": return ",";
    case "next_frame": return ".";
    case "go_to_start": return "Home";
    case "go_to_end": return "End";
    default: return undefined;
  }
}
