/** Keyboard shortcuts, modelled on long-standing 3ds Max keys where the browser allows them. */
import type { ViewType } from "../viewports/views";

export type Command =
  | "open" | "save" | "save_as" | "undo" | "redo"
  | "toggle_maximize" | "toggle_grid" | "zoom_extents_all" | "cancel_tool"
  | "toggle_wireframe" | "toggle_edged_faces"
  | "tool_select" | "tool_move" | "toggle_snap"
  | "delete" | "select_all" | "select_none" | "select_invert" | "select_by_name"
  | `view_${ViewType}`;

export interface KeyLike {
  readonly key: string;
  readonly code: string;
  readonly ctrlKey: boolean;
  readonly metaKey: boolean;
  readonly altKey: boolean;
  readonly shiftKey: boolean;
}

const VIEW_KEYS: Record<string, ViewType> = { KeyT: "top", KeyF: "front", KeyL: "left", KeyP: "perspective", KeyB: "bottom" };

export function isMacPlatform(platform: string): boolean {
  return /Mac|iPhone|iPad/i.test(platform);
}

/** The command for a key press, or undefined. Uses `code` so layouts and Option-key characters do not matter. */
export function commandFor(event: KeyLike, mac: boolean): Command | undefined {
  const mod = mac ? event.metaKey && !event.ctrlKey : event.ctrlKey && !event.metaKey;
  if (mod && !event.altKey) {
    if (event.code === "KeyO" && !event.shiftKey) return "open";
    if (event.code === "KeyS") return event.shiftKey ? "save_as" : "save";
    if (event.code === "KeyZ") return event.shiftKey ? "redo" : "undo";
    if (event.code === "KeyY" && !event.shiftKey && !mac) return "redo";
    if (event.shiftKey) return undefined;
    if (event.code === "KeyA") return "select_all";
    if (event.code === "KeyD") return "select_none";
    if (event.code === "KeyI") return "select_invert";
    return undefined;
  }
  if (event.ctrlKey || event.metaKey) return undefined;
  if (event.altKey) return event.code === "KeyW" && !event.shiftKey ? "toggle_maximize" : undefined;
  if (event.shiftKey) return undefined;
  if (event.code === "Escape") return "cancel_tool";
  if (event.code === "F3") return "toggle_wireframe";
  if (event.code === "F4") return "toggle_edged_faces";
  if (event.code === "Delete" || event.code === "Backspace") return "delete";
  if (event.code === "KeyQ") return "tool_select";
  if (event.code === "KeyW") return "tool_move";
  if (event.code === "KeyS") return "toggle_snap";
  if (event.code === "KeyH") return "select_by_name";
  if (event.code === "KeyG") return "toggle_grid";
  if (event.code === "KeyZ") return "zoom_extents_all";
  const view = VIEW_KEYS[event.code];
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
    case "toggle_snap": return "S";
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
    default: return undefined;
  }
}
