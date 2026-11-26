import type { Accessor, JSX } from "solid-js";
import type { Document } from "../bridge/validation";
import type { AgentPreview } from "../agent/preview";
import type { RenderOptions, RenderResult, RenderSources } from "../export/renderer";
import type { InspectorRow } from "../panels/Inspector";
import type { TimelineDocument } from "../timeline/model";
import type { SessionMedia, Selection } from "./App";
import type { FileOutcome } from "./files";
import type { TimelineState } from "./timelineState";

/** The project the cut follows: its label and record document (name, format, frame rate). */
export interface HostProject { label: string; document: Document | null }
export interface InspectorView { title: string; rows: InspectorRow[]; note: string }
/** A cut that arrived from outside the tab; each new value replaces the timeline unless it is the same cut. */
export interface LoadedCut { document: TimelineDocument; load: number }
/** What the running Studio hands its host: the cut, the selection and the session bin. */
export interface StudioHandle {
  timeline: TimelineState;
  selection: Accessor<Selection>;
  select(selection: Selection): void;
  sessionMedia: Accessor<SessionMedia[]>;
  addFiles(files: File[]): Promise<void>;
  report(text: string, error?: boolean): void;
  /** The Agent's pending preview and the person's decision on it, for a menu that offers Apply and Discard. */
  agent: { pending: Accessor<AgentPreview | undefined>; complete(apply: boolean): void };
}
/**
 * Where the Studio runs. The application host (bridge v6) lists records, opens the host forms, keeps cuts as
 * project files on the person's computer, exports renders and renders in a worker. The editor host (bridge v3)
 * binds one project record, loads its saved cut and saves through the reviewed propose_update path. The Studio
 * itself only edits.
 */
export interface StudioHost {
  kind: "workspace" | "editor";
  connected: Accessor<boolean>;
  closed: Accessor<boolean>;
  /** Host work in progress (a form open, a read, a save under review). */
  busy: Accessor<boolean>;
  requests: Accessor<number>;
  status: Accessor<{ text: string; error: boolean }>;
  project: Accessor<HostProject | null>;
  cut?: Accessor<LoadedCut | null>;
  /** The open cut's own name for the Agent's consent (the project file, or an unsaved cut); never the Library selection. */
  documentLabel?: Accessor<string>;
  /** Called once, before the Studio renders, with the handle its library, toolbar and footer may use. */
  attach(studio: StudioHandle): void;
  /** Inspector content for the host's own selection kinds; null leaves the selection to the Studio. */
  inspect(selection: Selection): InspectorView | null;
  /** The browser's Library tab, its header tools and its tab count. Created once; keep them reactive through signals. */
  library(): JSX.Element;
  libraryTools?(): JSX.Element;
  /** Host content under the inspector's facts (an edit action, or editable project settings). Created once. */
  inspectorPanel?(): JSX.Element;
  libraryCount(): number;
  toolbar(): JSX.Element;
  footer(): JSX.Element;
  /** Requests the bridge allows in one mount; absent when the profile has no lifetime budget (the application host). */
  requestBudget?: number;
  /** A menu rendered first in the toolbar (the application host's File menu). Created once. */
  menu?(): JSX.Element;
  /** Renders the cut away from this thread (the application host's worker); the Studio renders here when absent. */
  render?(document: TimelineDocument, sources: RenderSources, options: RenderOptions): Promise<RenderResult>;
  /** Hands a rendered file to the person through the host's Export; absent when the host cannot write files. */
  exportFile?(file: File): Promise<FileOutcome>;
}
