import "@brane-uikit/styles.css";
import "./contextual.css";
import { mediaPlayerViewTypeId, mediaType } from "../app/config";
import { createContextBridge } from "./bridge";
import { mountView } from "./common";
import { MediaPlayer } from "./MediaPlayer";

// Subscribe before returning execution to the fixed host. Do not defer this until a Solid effect.
const bridge = createContextBridge(mediaPlayerViewTypeId, mediaType.id);
mountView(bridge, () => <MediaPlayer bridge={bridge} />);
