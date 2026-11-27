/**
 * A scene card: the snapshot the scene tool (agent_tools/) saves for its tool-result view, a change set on an empty
 * scene. The card builds the scene with the Studio's own operations, so it shows exactly what the Studio would make.
 */
import { newScene, type Scene } from "../document/scene";
import { ChangeSetError, readChangeSet } from "./format";
import { applyChanges } from "./operations";

export const SCENE_CARD_FORMAT = "shumbark.scene_card.v1";

/** Why a card cannot show its scene, phrased for the person. */
export class SceneCardError extends Error {}

export interface SceneCard {
  readonly title: string;
  readonly scene: Scene;
}

/** The scene a card's snapshot describes, built whole; a snapshot that cannot be built throws with its reasons. */
export function sceneOfCard(data: unknown): SceneCard {
  if (data === null || typeof data !== "object" || Array.isArray(data)) throw new SceneCardError("The card holds no scene.");
  const item = data as Readonly<Record<string, unknown>>;
  if (item.format !== SCENE_CARD_FORMAT || item.schema_version !== 1) {
    throw new SceneCardError("The card's scene was made by another release of Shumbark Studio 3D.");
  }
  if (item.changes === null || typeof item.changes !== "object" || Array.isArray(item.changes)) throw new SceneCardError("The card holds no scene.");
  let set;
  try {
    set = readChangeSet(JSON.stringify(item.changes));
  } catch (error) {
    throw new SceneCardError(error instanceof ChangeSetError ? error.message : "The card's scene could not be read.");
  }
  const outcome = applyChanges(newScene(), set, new Set(set.groups.map((_, index) => index)), { problems: true });
  const refused = outcome.groups.flatMap((group) => (group.applied ? [] : group.problems?.length ? group.problems : [group.reason ?? "A group could not be built."]));
  if (refused.length) throw new SceneCardError(`The scene could not be built: ${refused.slice(0, 3).join(" ")}`);
  return { title: typeof item.title === "string" && item.title.trim() ? item.title : set.title, scene: outcome.scene };
}
