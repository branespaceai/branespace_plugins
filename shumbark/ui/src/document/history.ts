/**
 * Undo and redo over immutable values: every entry is a complete document, and unchanged parts are
 * shared between entries, so undo is exact and cheap. Each entry carries the label of the change that
 * produced it ("Create Box001"), which is what Undo and Redo name. Each entry may also say what memory it
 * holds that its predecessor does not (a mesh edit's new arrays); the oldest steps go when the total passes
 * the budget, so large meshes cannot fill memory with undo steps.
 */

export interface HistoryEntry<T> { readonly id: number; readonly label: string; readonly value: T; readonly cost: number }

export class History<T> {
  #past: HistoryEntry<T>[] = [];
  #future: HistoryEntry<T>[] = [];
  #present: HistoryEntry<T>;
  #nextId = 1;
  #cost = 0;

  constructor(initial: T, readonly limit = 200, readonly budget = Infinity) {
    this.#present = { id: 0, label: "", value: initial, cost: 0 };
  }

  get value(): T { return this.#present.value; }
  /** Identity of the current entry; equal ids mean the same recorded change. */
  get id(): number { return this.#present.id; }
  get undoLabel(): string | undefined { return this.#past.length ? this.#present.label : undefined; }
  get redoLabel(): string | undefined { return this.#future.at(-1)?.label; }

  /** Record a change, with the bytes it holds beyond its predecessor. A value identical to the present one records nothing. */
  push(label: string, value: T, cost = 0): boolean {
    if (value === this.#present.value) return false;
    this.#past.push(this.#present);
    for (const entry of this.#future) this.#cost -= entry.cost;
    this.#future = [];
    this.#present = { id: this.#nextId++, label, value, cost };
    this.#cost += cost;
    while (this.#past.length > this.limit || (this.#cost > this.budget && this.#past.length > 0)) this.#cost -= this.#past.shift()!.cost;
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
    this.#present = { id: this.#nextId++, label: "", value, cost: 0 };
    this.#cost = 0;
  }
}
