/** Keyboard shortcuts, modelled on long-standing 3ds Max keys where the browser allows them. */
import type { ViewType } from "../viewports/views";

export type Command =
  | "open" | "save" | "save_as"
  | "toggle_maximize" | "toggle_grid" | "zoom_extents_all" | "cancel_tool"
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
    return undefined;
  }
  if (event.ctrlKey || event.metaKey) return undefined;
  if (event.altKey) return event.code === "KeyW" && !event.shiftKey ? "toggle_maximize" : undefined;
  if (event.shiftKey) return undefined;
  if (event.code === "Escape") return "cancel_tool";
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
