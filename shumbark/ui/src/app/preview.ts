/**
 * The scene preview a conversation's card shows: the one saved file the host binds to the card, live and read-only.
 * It is the frame of the contextual view `shumbark.scene.preview.v1`, which Core admits once its bridge version 7
 * exists. The view has no file, worker, record or Agent access; the card's Text and 3D switch belongs to the Shell.
 */
import { hostView, readPreviewSubject, readyHost } from "../platform/host/view";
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
    const subject = await readPreviewSubject(view);
    await preview.show(subject.blob, subject.name);
  } catch (error) {
    preview.fail(error instanceof Error && error.message ? error.message : "The scene could not be shown.");
  }
})();
