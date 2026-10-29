// @vitest-environment node
import { Vector2 } from "three";
import { describe, expect, it } from "vitest";
import { createSpecs } from "../../src/app/editing";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { groupNodes } from "../../src/hierarchy/groups";
import { defaults } from "../../src/geometry/objects/params";
import { attachTool, linkTool } from "../../src/interaction/linking";
import type { ToolContext, ViewportPointer } from "../../src/interaction/tools";
import { viewCamera } from "../../src/viewports/camera";
import { homeDisplay, homeView } from "../../src/viewports/views";

const grid = newScene().grid;
const top = homeView("top", grid);
/** In the home Top view a 200-pixel viewport shows one scene unit per pixel, with the origin at its centre; shaded, a click hits surfaces. */
const pointer = (x: number, y: number): ViewportPointer => ({
  slot: 0, state: top, display: homeDisplay("perspective"), camera: viewCamera(top, 1, 1000).camera,
  size: new Vector2(200, 200), point: new Vector2(100 + x, 100 - y), add: false, subtract: false, clone: false,
});
const box = (id: string, x: number) => nodeFromJson({
  id, kind: "box", name: `Box${id}`, color: "#1a9a70", params: { width: 10, length: 10, height: 10 }, transform: { position: [x, 0, 0] },
}) as PrimitiveNode;
const setup = () => {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Setup", (scene) => addNode(addNode(scene, box("n1", -40)), box("n2", 40)));
  const prompts: string[] = [];
  const lines: unknown[] = [];
  const context: ToolContext = {
    session, snapping: () => false, angleSnapping: () => false, constraint: () => "xy", grid: () => grid,
    creationParams: (kind) => defaults(createSpecs(kind)), prompt: (text) => prompts.push(text), region: (region) => lines.push(region),
  };
  const parentOf = (id: string) => (session.stored().nodes.find((node) => node.id === id) as PrimitiveNode).parent;
  return { session, context, prompts, lines, parentOf };
};

describe("Select and Link", () => {
  it("links the object pressed on to the object let go over, drawing a line meanwhile", () => {
    const { session, context, prompts, lines, parentOf } = setup();
    const tool = linkTool(context);
    expect(tool.down(pointer(-40, 0))).toBe(true);
    expect(session.selection()).toEqual(["n1"]);
    tool.move(pointer(0, 0));
    tool.move(pointer(40, 0));
    expect(lines.at(-1)).toMatchObject({ slot: 0, line: true, region: { x0: 60, y0: 100, x1: 140, y1: 100 } });
    expect(prompts.at(-1)).toBe("Link Boxn1 to Boxn2.");
    tool.up(pointer(40, 0));
    expect([parentOf("n1"), session.undoLabel(), prompts.at(-1), lines.at(-1)]).toEqual(["n2", "Link Boxn1 to Boxn2", "Linked Boxn1 to Boxn2.", undefined]);
  });

  it("links nothing when let go over nothing or over itself, and refuses a loop", () => {
    const { context, prompts, parentOf } = setup();
    const tool = linkTool(context);
    tool.down(pointer(-40, 0));
    tool.move(pointer(-20, 60));
    tool.up(pointer(-20, 60));
    expect([parentOf("n1"), prompts.at(-1)]).toEqual([undefined, "Nothing was linked; let go over another object to link to it."]);
    tool.down(pointer(-40, 0)); tool.move(pointer(40, 0)); tool.up(pointer(40, 0));
    tool.down(pointer(40, 0)); tool.move(pointer(-40, 0)); tool.up(pointer(-40, 0));
    expect([parentOf("n2"), prompts.at(-1)]).toEqual([undefined, "Boxn2 cannot hang from Boxn1, which hangs from it."]);
  });

  it("attaches the selection to the group clicked, and waits for a group otherwise", () => {
    const { session, context, prompts, parentOf } = setup();
    session.apply("Group", (scene) => groupNodes(scene, ["n2"], "Group001").scene);
    session.select(["n1"]);
    let done = 0;
    const tool = attachTool(context, () => { done += 1; });
    tool.down(pointer(0, 70));
    expect([done, prompts.at(-1)]).toEqual([0, "Click the group the selection should join; Esc stops."]);
    tool.down(pointer(40, 0));
    const head = session.stored().nodes.find((node) => node.type === "group")!.id;
    expect([parentOf("n1"), done, prompts.at(-1)]).toEqual([head, 1, "Attached Boxn1 to Group001."]);
  });
});
