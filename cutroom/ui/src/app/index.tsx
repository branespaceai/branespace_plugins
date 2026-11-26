import { applyTheme, themeDefaults } from "@brane-uikit";
import "@brane-uikit/styles.css";
import "./studio.css";
import { render } from "solid-js/web";
import { StudioApplication } from "./appHost";

applyTheme(document.documentElement, themeDefaults);
// The fixed application host (bridge v6) installs window.braneView before evaluating this bundle and owns the handshake; nothing to register here.
const view = window.braneView;
let dispose: (() => void) | undefined;
function mount() {
  const root = document.getElementById("branespace-plugin-root") ?? document.body;
  root.replaceChildren();
  if (!view) {
    const notice = document.createElement("p");
    notice.className = "br-error";
    notice.textContent = "Cutroom Studio needs the Branespace application host (bridge v6).";
    root.append(notice);
    return;
  }
  dispose = render(() => <StudioApplication view={view} />, root);
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, { once: true });
else mount();
window.addEventListener("pagehide", () => { dispose?.(); }, { once: true });
