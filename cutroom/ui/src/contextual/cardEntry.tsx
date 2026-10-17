import "@brane-uikit/styles.css";
import "./contextual.css";
import { projectCardViewTypeId, projectType } from "../app/config";
import { createContextBridge } from "./bridge";
import { mountView } from "./common";
import { ProjectCard } from "./ProjectCard";

// Subscribe before returning execution to the fixed host. Do not defer this until a Solid effect.
const bridge = createContextBridge(projectCardViewTypeId, projectType.id);
mountView(bridge, () => <ProjectCard bridge={bridge} />);
