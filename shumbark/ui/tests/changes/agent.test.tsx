import { render } from "solid-js/web";
import { expect, it, vi } from "vitest";
import type { AppAgentDocument, BraneView } from "../../vendor/branespace_app_api/plugin-app-api";
import { DocumentSession } from "../../src/app/session";
import { AgentPreview } from "../../src/changes/AgentPreview";
import { ComputeClient } from "../../src/platform/compute/client";

it("refines a staged chair by its visible ID and applies both turns as one edit", async () => {
  type Handler = AppAgentDocument<{offset:number}, {page:string}, {change:string}>;
  let handlers!: Handler;
  const finishPreview = vi.fn();
  const host = { agent: { openDocument(document: Handler) {
    handlers = document;
    return { finishPreview, close: vi.fn() };
  } } } as unknown as BraneView;
  const session = new DocumentSession(new ComputeClient());
  const original = session.agentScene();
  const root = document.createElement("div");
  document.body.append(root);
  const dispose = render(() => <AgentPreview session={session} host={host} viewport={() => ({})} />, root);
  try {
    const call = { revision: handlers.revision(), signal: new AbortController().signal };
    const change = (ops: object[]) => ({ change: JSON.stringify({
      format: "shumbark.changes", version: 1, title: "Furniture", groups: [{title: "Chair", ops}],
    }) });
    const first = { ...call, previewId: "first" };
    expect(await handlers.propose(change([{op:"create", node:"box", name:"Chair"}]), first)).toEqual({status:"previewed"});
    const page = JSON.parse((await handlers.describe({offset:0}, call)).page);
    const chair = page.objects.find((node: {name:string}) => node.name === "Chair");
    expect(chair).toBeDefined();
    const next = { ...call, previewId: "second", replacesPreviewId: "first" };
    expect((await handlers.propose(change([{op:"unknown"}]), next)).status).toBe("invalid");
    expect(session.agentScene()).toBe(original);
    expect(await handlers.propose(change([
      {op:"material.new", as:"wood", preset:"Varnished Wood"},
      {op:"material.assign", material:"wood", targets:[chair.id]},
    ]), next)).toEqual({status:"previewed"});
    handlers.discardPreview("first");
    expect(session.agentScene()).toBe(original);
    root.querySelector<HTMLButtonElement>("button")!.click();
    expect(finishPreview).toHaveBeenCalledWith("second");
    expect(session.stored().nodes).toHaveLength(original.nodes.length + 1);
    expect(session.stored().materials.at(-1)?.maps?.diffuse?.type).toBe("wood");
    session.undo();
    expect(session.stored()).toEqual(original);
  } finally { dispose(); root.remove(); }
});
