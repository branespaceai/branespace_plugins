// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ChangeSetError, MAX_CHANGES_BYTES, MAX_GROUPS, MAX_OPERATIONS, readChangeSet } from "../../src/changes/format";

const valid = { format: "shumbark.changes", version: 1, title: "Warm", groups: [{ title: "Sun", ops: [{ op: "render", settings: { ev: 13 } }] }] };
const read = (value: unknown) => readChangeSet(JSON.stringify(value));
const refusal = (value: unknown) => { try { read(value); } catch (error) { expect(error).toBeInstanceOf(ChangeSetError); return (error as Error).message; } throw new Error("It was read."); };

describe("reading a change set", () => {
  it("reads the fields it knows, and its basis as a map", () => {
    const set = read({ ...valid, by: "Agent", basis: { scene: "Room", revision: "abc", objects: { n7: "Daylight001" } } });
    expect(set.title).toBe("Warm");
    expect(set.by).toBe("Agent");
    expect(set.basis.objects.get("n7")).toBe("Daylight001");
    expect(set.groups[0]!.ops[0]!.op).toBe("render");
  });

  it("finds the change set in an answer copied whole", () => {
    const answer = `Here it is:\n\n\`\`\`text\nnot this\n\`\`\`\n\n\`\`\`json\n${JSON.stringify(valid, null, 2)}\n\`\`\`\n\nPaste it in.`;
    expect(readChangeSet(answer).title).toBe("Warm");
  });

  it("says why something is not one", () => {
    expect(() => readChangeSet("not json")).toThrow(/not valid JSON/);
    expect(refusal({ ...valid, format: "other" })).toMatch(/format/);
    expect(refusal([])).toMatch(/malformed/);
    expect(refusal({ ...valid, version: 2 })).toMatch(/newer release/);
    expect(refusal({ ...valid, version: "1" })).toMatch(/version/);
    expect(refusal({ ...valid, title: "" })).toMatch(/title/);
    expect(refusal({ ...valid, title: "a\u0007b" })).toMatch(/title/);
    expect(refusal({ ...valid, groups: [] })).toMatch(/groups/);
    expect(refusal({ ...valid, groups: [{ title: "x", ops: [] }] })).toMatch(/no operations/);
    expect(refusal({ ...valid, groups: [{ title: "x", ops: [{}] }] })).toMatch(/does not say/);
  });

  it("refuses what it does not know, at every level it reads", () => {
    expect(refusal({ ...valid, variants: [] })).toMatch(/does not know: variants/);
    expect(refusal({ ...valid, basis: { extra: 1 } })).toMatch(/does not know: extra/);
    expect(refusal({ ...valid, groups: [{ ...valid.groups[0], colour: "red" }] })).toMatch(/does not know: colour/);
  });

  it("holds to its limits", () => {
    const group = valid.groups[0]!;
    expect(refusal({ ...valid, groups: Array.from({ length: MAX_GROUPS + 1 }, () => group) })).toMatch(/groups/);
    const op = group.ops[0]!;
    expect(refusal({ ...valid, groups: Array.from({ length: 2 }, () => ({ title: "x", ops: Array.from({ length: MAX_OPERATIONS / 2 + 1 }, () => op) })) })).toMatch(/operations/);
    expect(() => readChangeSet(" ".repeat(MAX_CHANGES_BYTES + 1))).toThrow(/larger than 768 KiB/);
    // A long multi-byte title counts its bytes against the limit, and __proto__ is only a name.
    expect(() => readChangeSet(`{"format":"shumbark.changes","version":1,"title":"${"é".repeat(MAX_CHANGES_BYTES)}","groups":[]}`)).toThrow(/larger/);
    const set = readChangeSet(`{"format":"shumbark.changes","version":1,"title":"x","basis":{"objects":{"__proto__":"Box"}},"groups":[${JSON.stringify(group)}]}`);
    expect(set.basis.objects.get("__proto__")).toBe("Box");
    expect(({} as Record<string, unknown>).Box).toBeUndefined();
  });
});
