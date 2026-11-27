// @vitest-environment node
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { SCENE_CARD_FORMAT, SceneCardError, sceneOfCard } from "../../src/changes/sceneCard";
import type { Scene } from "../../src/document/scene";

interface Example { readonly name: string; readonly scene: Record<string, unknown>; readonly counts?: Readonly<Record<string, number>> }
// The scenes the Python scene tool's tests accept and refuse (shumbark/tests/test_scene_tool.py reads the same file).
const examples = JSON.parse(readFileSync(new URL("../../../tests/scene_tool_examples.json", import.meta.url), "utf8")) as { accepted: Example[]; rejected: Example[] };
const card = (changes: unknown, title = "Card") => ({ schema_version: 1, format: SCENE_CARD_FORMAT, release: "0.0.50", title, changes });

const counted = (scene: Scene) => ({
  objects: scene.nodes.filter((node) => node.type === "primitive").length,
  lights: scene.nodes.filter((node) => node.type === "light").length,
  cameras: scene.nodes.filter((node) => node.type === "camera").length,
  materials: scene.materials.length,
  modifiers: scene.nodes.reduce((total, node) => total + ("modifiers" in node ? node.modifiers.length : 0), 0),
});

describe("a scene card", () => {
  it.each(examples.accepted.map((example) => [example.name, example] as const))("builds every scene the tool accepts: %s", (_name, example) => {
    const built = sceneOfCard(card(example.scene, String(example.scene.title)));
    expect(built.title).toBe(example.scene.title);
    expect(counted(built.scene)).toEqual(example.counts);
  });

  it("refuses a snapshot from another release or without a change set", () => {
    expect(() => sceneOfCard(undefined)).toThrow(SceneCardError);
    expect(() => sceneOfCard({ ...card(examples.accepted[0]!.scene), format: "shumbark.scene_card.v2" })).toThrow(/another release/);
    expect(() => sceneOfCard({ ...card(examples.accepted[0]!.scene), changes: "text" })).toThrow(SceneCardError);
  });

  it("says why when the Studio cannot build a scene, rather than showing part of it", () => {
    const unworn = examples.rejected.find((example) => example.name === "material not worn")!;
    expect(() => sceneOfCard(card(unworn.scene))).toThrow(/could not be built: .*no object wears it/);
  });
});
