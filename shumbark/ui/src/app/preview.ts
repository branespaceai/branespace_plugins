/**
 * The frame of Shumbark's contextual cards: a scene shown live and read-only. It serves the tool-result card
 * `shumbark.scene.result.v1`, whose saved snapshot is a change set on an empty scene (agent_tools/), and, once Core
 * admits bridge version 7, a file card holding one saved .shumbark file. It has no file, worker, record or Agent access.
 */
import { sceneOfCard } from "../changes/sceneCard";
import { hostView, readCardContext, readyHost } from "../platform/host/view";
import { CardPreview } from "../render/cardPreview";

for (const element of [document.documentElement, document.body]) Object.assign(element.style, { margin: "0", height: "100%", overflow: "hidden" });
// The fixed host document provides this root; any other page gets one appended.
const root = document.getElementById("branespace-plugin-root") ?? document.body.appendChild(document.createElement("div"));
const preview = new CardPreview(root);

void (async () => {
  const view = await readyHost(hostView());
  if (!view) {
    preview.fail("This preview needs a newer Branespace.");
    return;
  }
  try {
    const context = await readCardContext(view);
    if (context.kind === "result") {
      const card = sceneOfCard(context.data);
      await preview.present(card.scene, card.title);
    } else {
      await preview.show(context.subject.blob, context.subject.name);
    }
  } catch (error) {
    preview.fail(error instanceof Error && error.message ? error.message : "The scene could not be shown.");
  }
})();
