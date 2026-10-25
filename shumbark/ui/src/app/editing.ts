/** Editing state around the viewports: the main tool, grid snap, the selection rectangle and the Create panel's values. */
import { createSignal } from "solid-js";
import { removeNodes } from "../document/edits";
import type { DocumentSession } from "../document/session";
import { defaults, type ParamValues } from "../geometry/objects/params";
import { PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import type { Region } from "../interaction/picking";
import { createTool, MOVE_PROMPT, moveTool, SELECT_PROMPT, selectTool, type PointerTool, type ToolContext } from "../interaction/tools";

export type MainTool = { readonly kind: "select" | "move" } | { readonly kind: "create"; readonly primitive: PrimitiveKind };

export function toolPrompt(tool: MainTool): string {
  if (tool.kind === "create") return `Drag in a viewport to create a ${PRIMITIVES[tool.primitive].label}.`;
  return tool.kind === "move" ? MOVE_PROMPT : SELECT_PROMPT;
}

export function createEditing(session: DocumentSession, prompt: (text: string) => void) {
  const [mainTool, setMainTool] = createSignal<MainTool>({ kind: "select" });
  const [snapping, setSnapping] = createSignal(false);
  const [region, setRegion] = createSignal<{ slot: number; region: Region }>();
  const [params, setAllParams] = createSignal<Partial<Record<PrimitiveKind, ParamValues>>>({});
  const [lastCreated, setLastCreated] = createSignal<string>();
  const paramsFor = (kind: PrimitiveKind) => params()[kind] ?? defaults(PRIMITIVES[kind].params);
  const context: ToolContext = {
    session, snapping, grid: () => session.scene().grid, creationParams: paramsFor, prompt, region: setRegion, created: setLastCreated,
  };
  const [pointerTool, setPointerTool] = createSignal<PointerTool>(selectTool(context));

  /** Drops what the tool has in progress (a creation, a move, a region); true when there was something. */
  const interrupt = () => pointerTool().cancel();
  const choose = (next: MainTool) => {
    interrupt();
    setMainTool(next);
    setPointerTool(next.kind === "create" ? createTool(context, next.primitive) : next.kind === "move" ? moveTool(context) : selectTool(context));
    prompt(toolPrompt(next));
  };
  const creating = () => {
    const tool = mainTool();
    return tool.kind === "create" ? tool.primitive : undefined;
  };
  const names = (ids: readonly string[]) => session.scene().nodes.filter((node) => ids.includes(node.id)).map((node) => node.name);

  return {
    mainTool, choose, creating, pointerTool, interrupt, region, lastCreated, paramsFor,
    snapping,
    toggleSnap: () => {
      setSnapping(!snapping());
      prompt(snapping() ? "Snap to grid points is on." : "Snap to grid points is off.");
    },
    setParams: (kind: PrimitiveKind, values: ParamValues) => setAllParams({ ...params(), [kind]: values }),
    /** Delete deletes the selection; while something is in progress it only drops that. */
    deleteSelection: () => {
      if (interrupt()) return;
      const ids = session.selection();
      if (ids.length === 0) return;
      const label = ids.length === 1 ? `Delete ${names(ids)[0] ?? "Object"}` : `Delete ${ids.length} Objects`;
      session.apply(label, (scene) => removeNodes(scene, new Set(ids)), []);
    },
    selectAll: () => { interrupt(); session.select(session.scene().nodes.map((node) => node.id)); },
    selectNone: () => { interrupt(); session.select([]); },
    selectInvert: () => {
      interrupt();
      const current = new Set(session.selection());
      session.select(session.scene().nodes.filter((node) => !current.has(node.id)).map((node) => node.id));
    },
  };
}

export type Editing = ReturnType<typeof createEditing>;
