/**
 * Undo and redo over immutable values: every entry is a complete document, and unchanged parts are
 * shared between entries, so undo is exact and cheap. Each entry carries the label of the change that
 * produced it ("Create Box001"), which is what Undo and Redo name.
 */

export interface HistoryEntry<T> { readonly id: number; readonly label: string; readonly value: T }

export class History<T> {
  #past: HistoryEntry<T>[] = [];
  #future: HistoryEntry<T>[] = [];
  #present: HistoryEntry<T>;
  #nextId = 1;

  constructor(initial: T, readonly limit = 200) {
    this.#present = { id: 0, label: "", value: initial };
  }

  get value(): T { return this.#present.value; }
  /** Identity of the current entry; equal ids mean the same recorded change. */
  get id(): number { return this.#present.id; }
  get undoLabel(): string | undefined { return this.#past.length ? this.#present.label : undefined; }
  get redoLabel(): string | undefined { return this.#future.at(-1)?.label; }

  /** Record a change. A value identical to the present one records nothing. */
  push(label: string, value: T): boolean {
    if (value === this.#present.value) return false;
    this.#past.push(this.#present);
    if (this.#past.length > this.limit) this.#past.shift();
    this.#present = { id: this.#nextId++, label, value };
    this.#future = [];
    return true;
  }

  undo(): boolean {
    const previous = this.#past.pop();
    if (!previous) return false;
    this.#future.push(this.#present);
    this.#present = previous;
    return true;
  }

  redo(): boolean {
    const next = this.#future.pop();
    if (!next) return false;
    this.#past.push(this.#present);
    this.#present = next;
    return true;
  }

  /** Change the present value without recording a step, for state that is not a change of its own (the selection). */
  replace(value: T): void {
    this.#present = { ...this.#present, value };
  }

  /** Start over from a new document (New, Open). */
  reset(value: T): void {
    this.#past = [];
    this.#future = [];
    this.#present = { id: this.#nextId++, label: "", value };
  }
}
