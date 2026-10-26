/**
 * Placing lights and cameras: each click puts one in front of the construction plane, looking into it, as
 * free lights and cameras are made in the classic modeller. They stand ten grid squares off the plane, so a
 * light made in the Top view shines down on the grid from above.
 */
import { addNode } from "../document/edits";
import { CAMERA_KIND, placeLabel, placePrefix, type PlaceKind } from "../document/lights";
import { fileCoordinate, nextNodeId, nextNodeName, type CameraNode, type LightNode, type Transform } from "../document/nodes";
import { viewRay } from "../viewports/camera";
import { constructionPlane, planePoint, planeRotation, snap } from "./creation";
import { isOrtho, ndc, type PointerTool, type ToolContext } from "./tools";

/** How far in front of the construction plane a new light or camera stands, in grid squares. */
export const PLACE_HEIGHT = 10;

export const placePrompt = (kind: PlaceKind) => `Click in a viewport to place a ${placeLabel(kind)}.`;

export function placeTool(context: ToolContext, kind: PlaceKind): PointerTool {
  return {
    down(pointer) {
      const plane = constructionPlane(pointer.state);
      const hit = planePoint(viewRay(pointer.camera, ndc(pointer)), plane, isOrtho(pointer));
      if (!hit) return false;
      const spacing = context.grid().spacing;
      const [u, v] = context.snapping() ? [snap(hit[0], spacing), snap(hit[1], spacing)] : hit;
      const lift = PLACE_HEIGHT * spacing;
      const at = (axis: 0 | 1 | 2) => fileCoordinate(plane.right[axis] * u + plane.up[axis] * v + plane.normal[axis] * lift);
      const transform: Transform = { position: [at(0), at(1), at(2)], rotation: planeRotation(plane), scale: [1, 1, 1] };
      const scene = context.session.scene();
      const id = nextNodeId(scene.nodes);
      const name = nextNodeName(scene.nodes, placePrefix(kind));
      const common = { id, name, params: context.creationParams(kind), transform, hidden: false, frozen: false, extraParams: {}, extra: {} };
      const node: LightNode | CameraNode = kind === CAMERA_KIND ? { type: "camera", ...common } : { type: "light", kind, ...common };
      context.session.apply(`Create ${name}`, (base) => addNode(base, node), [id]);
      context.created?.(id);
      context.prompt(`Created ${name}. Click to place another ${placeLabel(kind)}.`);
      return false;
    },
    move: () => undefined,
    up: () => undefined,
    cancel: () => false,
    engaged: () => false,
  };
}
