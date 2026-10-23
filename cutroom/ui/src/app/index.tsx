import { applyTheme, themeDefaults } from "@brane-uikit";
import "@brane-uikit/styles.css";
import "./studio.css";
import { render } from "solid-js/web";
import { createStudioBridge } from "../bridge/client";
import { StudioWorkspace } from "./workspaceHost";

applyTheme(document.documentElement, themeDefaults);
// Subscribe before returning execution to the fixed host. Do not defer this until a Solid effect.
const bridge = createStudioBridge();
let dispose: (() => void) | undefined;
function mount() {
  const root = document.getElementById("branespace-plugin-root") ?? document.body;
  root.replaceChildren();
  dispose = render(() => <StudioWorkspace bridge={bridge} />, root);
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, { once: true });
else mount();
window.addEventListener("pagehide", () => { dispose?.(); bridge.dispose(); }, { once: true });
