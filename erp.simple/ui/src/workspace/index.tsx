import { applyTheme, themeDefaults } from "@brane-uikit";
import "@brane-uikit/styles.css";
import "./workspace.css";
import { render } from "solid-js/web";
import { WorkspaceApp } from "./App";
import { createWorkspaceBridge } from "./bridge";

applyTheme(document.documentElement, themeDefaults);
// Subscribe before returning execution to the fixed host. Do not defer this until a Solid effect.
const bridge = createWorkspaceBridge();
let dispose: (() => void) | undefined;
function mount() {
  document.body.replaceChildren();
  dispose = render(() => <WorkspaceApp bridge={bridge} />, document.body);
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, { once: true });
else mount();
window.addEventListener("pagehide", () => { dispose?.(); bridge.dispose(); }, { once: true });
