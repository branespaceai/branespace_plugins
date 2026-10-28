/**
 * Pick modes: a click on an object in a viewport hands it to a command waiting for one (Get Path and Get Shape,
 * and the picks of the Motion and Hierarchy panels and the Tools menu). The command says whether it takes the
 * object and whether it waits for more; right-click or Esc stops waiting.
 */
import { pickAt, type PointerTool, type ToolContext } from "./tools";

export interface PickRequest {
  /** What the status line asks for meanwhile. */
  readonly prompt: string;
  /** Takes the picked object; `done` ends the pick mode, `problem` says why the object was not taken. */
  readonly take: (id: string) => { readonly done: boolean; readonly problem?: string };
}

export function pickTool(context: ToolContext, request: PickRequest, finish: () => void): PointerTool {
  return {
    down(pointer) {
      const id = pickAt(context.session, pointer);
      if (id === undefined) { context.prompt(request.prompt); return false; }
      const result = request.take(id);
      if (result.problem) context.prompt(result.problem);
      if (result.done) finish();
      return false;
    },
    move() {},
    up() {},
    cancel: () => false,
    engaged: () => false,
  };
}
