import "@brane-uikit/styles.css";
import "../app/studio.css";
import { editorViewTypeId, projectType } from "../app/config";
import { createContextBridge } from "./bridge";
import { mountView } from "./common";
import { Editor } from "./Editor";

// Subscribe before returning execution to the fixed host. Do not defer this until a Solid effect.
const bridge = createContextBridge(editorViewTypeId, projectType.id);
mountView(bridge, () => <Editor bridge={bridge} />);
