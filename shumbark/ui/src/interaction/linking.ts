/**
 * Select and Link, as the classic toolbar had it: press on an object (the whole selection, when the press is
 * on it), drag to the object it should hang from and let go there. A line follows the pointer meanwhile, and
 * the status line names the parent under it. A press away from objects selects with a region, as Select does.
 * Group > Attach waits for a click on the group the selection should join.
 */
import { attachNodes, isGroupHead, selectionUnits } from "../hierarchy/groups";
import { linkNodes } from "../hierarchy/linking";
import { nodeById } from "../hierarchy/links";
import { DRAG_PIXELS, pickAt, selectTool, type PointerTool, type ToolContext, type ViewportPointer } from "./tools";

export const LINK_PROMPT = "Drag from an object to the object it should hang from.";
export const ATTACH_PROMPT = "Click the group the selection should join; Esc stops.";

const nameOf = (context: ToolContext, id: string) => nodeById(context.session.scene(), id)?.name ?? "the object";
const what = (context: ToolContext, ids: readonly string[]) => (ids.length === 1 ? nameOf(context, ids[0]!) : `${ids.length} Objects`);

export function linkTool(context: ToolContext): PointerTool {
  const select = selectTool(context);
  let selecting = false;
  let press: { readonly pointer: ViewportPointer; readonly sources: readonly string[]; dragging: boolean } | undefined;
  const finish = () => {
    press = undefined;
    context.region(undefined);
  };
  return {
    down(pointer) {
      const { session } = context;
      const hit = pickAt(session, pointer);
      if (!hit) {
        selecting = true;
        return select.down(pointer);
      }
      const units = selectionUnits(session.scene(), session.selection());
      const sources = units.includes(hit) ? units : pointer.add ? [...units, hit] : [hit];
      if (!units.includes(hit)) session.select(sources);
      press = { pointer, sources, dragging: false };
      return true;
    },
    move(pointer) {
      if (selecting) return select.move(pointer);
      if (!press) return;
      if (!press.dragging && press.pointer.point.distanceTo(pointer.point) < DRAG_PIXELS) return;
      press.dragging = true;
      const from = press.pointer.point;
      context.region({ slot: press.pointer.slot, region: { x0: from.x, y0: from.y, x1: pointer.point.x, y1: pointer.point.y }, line: true });
      const target = pickAt(context.session, pointer);
      context.prompt(target && !press.sources.includes(target) ? `Link ${what(context, press.sources)} to ${nameOf(context, target)}.` : LINK_PROMPT);
    },
    up(pointer) {
      if (selecting) {
        selecting = false;
        return select.up(pointer);
      }
      const start = press;
      finish();
      if (!start?.dragging) return;
      const target = pickAt(context.session, pointer);
      if (!target || start.sources.includes(target)) return context.prompt("Nothing was linked; let go over another object to link to it.");
      const label = `${what(context, start.sources)} to ${nameOf(context, target)}`;
      let refused: readonly string[] = [];
      const changed = context.session.apply(`Link ${label}`, (scene) => {
        const result = linkNodes(scene, start.sources, target);
        refused = result.refused;
        return result.scene;
      });
      context.prompt(refused[0] ?? (changed ? `Linked ${label}.` : `Already linked: ${label}.`));
    },
    cancel() {
      if (selecting) {
        selecting = false;
        return select.cancel();
      }
      if (!press) return false;
      finish();
      context.prompt(LINK_PROMPT);
      return true;
    },
    engaged: () => selecting || press !== undefined,
  };
}

/** Group > Attach: a click on a group (on a member of a closed one, or on an open one's box) makes the selection join it; `done` follows. */
export function attachTool(context: ToolContext, done: () => void): PointerTool {
  return {
    down(pointer) {
      const { session } = context;
      const hit = pickAt(session, pointer);
      if (!hit || !isGroupHead(nodeById(session.scene(), hit))) {
        context.prompt(ATTACH_PROMPT);
        return false;
      }
      const sources = selectionUnits(session.scene(), session.selection()).filter((id) => id !== hit);
      const label = `${what(context, sources)} to ${nameOf(context, hit)}`;
      let refused: readonly string[] = [];
      session.apply(`Attach ${label}`, (scene) => {
        const result = attachNodes(scene, sources, hit);
        refused = result.refused;
        return result.scene;
      }, [hit]);
      context.prompt(refused[0] ?? `Attached ${label}.`);
      done();
      return false;
    },
    move: () => undefined,
    up: () => undefined,
    cancel: () => false,
    engaged: () => false,
  };
}
