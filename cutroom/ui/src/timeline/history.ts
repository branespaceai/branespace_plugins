import type { TimelineDocument } from "./model";

const LIMIT = 100;

/** Undo/redo over immutable document snapshots. */
export class TimelineHistory {
  private past: TimelineDocument[] = [];
  private future: TimelineDocument[] = [];
  constructor(private current: TimelineDocument) {}
  get document(): TimelineDocument { return this.current; }
  get canUndo(): boolean { return this.past.length > 0; }
  get canRedo(): boolean { return this.future.length > 0; }
  /** Records a new state; a no-op when the document is the same object. */
  push(document: TimelineDocument): TimelineDocument {
    if (document === this.current) return document;
    this.past.push(this.current);
    if (this.past.length > LIMIT) this.past.shift();
    this.future = [];
    this.current = document;
    return document;
  }
  /** Starts over from a loaded document: no past, no future. */
  reset(document: TimelineDocument): TimelineDocument { this.past = []; this.future = []; this.current = document; return document; }
  /** Replaces the current state without a history entry, for transient drags. */
  replace(document: TimelineDocument): TimelineDocument { this.current = document; return document; }
  undo(): TimelineDocument {
    const previous = this.past.pop();
    if (!previous) return this.current;
    this.future.push(this.current);
    this.current = previous;
    return previous;
  }
  redo(): TimelineDocument {
    const next = this.future.pop();
    if (!next) return this.current;
    this.past.push(this.current);
    this.current = next;
    return next;
  }
}
