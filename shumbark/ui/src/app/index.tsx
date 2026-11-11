import "@brane-uikit/styles.css";
import "./studio.css";
import "../chrome/chrome.css";
import { render } from "solid-js/web";
import { App } from "./App";

// The fixed v5 host document provides this root; any other page gets one appended.
const root = document.getElementById("branespace-plugin-root") ?? document.body.appendChild(document.createElement("div"));
root.classList.add("sb-root");
render(() => <App />, root);
