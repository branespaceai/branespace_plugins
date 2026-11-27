/**
 * The frame of Shumbark's contextual cards: a scene shown live and read-only. It serves the tool-result card
 * `shumbark.scene.result.v1`, whose saved snapshot is a change set on an empty scene, and the file card holding
 * one saved .shumbark file.
 */
import { sceneOfCard } from "../changes/sceneCard";
import { readCapturedScene } from "../platform/host/resultCard";
import { hostView, readCardContext, readyHost } from "../platform/host/view";
import { CardPreview } from "../render/cardPreview";

for (const element of [document.documentElement, document.body]) Object.assign(element.style, { margin: "0", height: "100%", overflow: "hidden" });
// The fixed host document provides this root; any other page gets one appended.
const root = document.getElementById("branespace-plugin-root") ?? document.body.appendChild(document.createElement("div"));
const preview = new CardPreview(root);

void (async () => {
  try {
    const api = hostView();
    const view = api && await readyHost(api);
    if (api && !view) throw new Error("The file preview could not connect to Branespace.");
    const context = view ? await readCardContext(view) : await readCapturedScene();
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
