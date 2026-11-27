// @vitest-environment node
import { describe, expect, it } from "vitest";
import { conversationOpener, previewSubject, PreviewSubjectError, readCardContext, type BraneView } from "../../src/platform/host/view";

describe("opening this window's conversation", () => {
  it("is offered only by a host that has the call, which runs on the host's own Agent object", () => {
    expect(conversationOpener(undefined)).toBeUndefined();
    expect(conversationOpener({} as BraneView)).toBeUndefined();
    expect(conversationOpener({ agent: { openDocument() {} } } as unknown as BraneView)).toBeUndefined();
    const receivers: unknown[] = [];
    const agent = { openDocument() {}, openConversation(this: unknown) { receivers.push(this); } };
    const open = conversationOpener({ agent } as unknown as BraneView);
    open?.();
    expect(receivers).toEqual([agent]);
  });
});

describe("the file a card's preview receives", () => {
  const blob = new Blob([new Uint8Array([1, 2, 3])]);

  it("is the host's one bounded Blob with its name, read with context.read", async () => {
    const asked: unknown[] = [];
    const view = { request: async (method: string, parameters?: unknown) => {
      asked.push([method, parameters]);
      return { name: "t1.shumbark", mediaType: "application/vnd.branespace.shumbark", sizeBytes: 3, capturedAt: "2026-11-26T21:52:00Z", blob };
    } } as unknown as BraneView;
    expect(await readCardContext(view)).toEqual({ kind: "file", subject: {
      name: "t1.shumbark", mediaType: "application/vnd.branespace.shumbark", sizeBytes: 3, capturedAt: "2026-11-26T21:52:00Z", blob,
    } });
    expect(asked).toEqual([["context.read", undefined]]);
  });

  it("is a saved tool result when the host names the subject tool_result, with its snapshot as data", async () => {
    const data = { schema_version: 1, format: "shumbark.scene_card.v1" };
    const view = { request: async () => ({ schema_version: 1, subject: { kind: "tool_result", result_id: "r1", conversation_id: "c1" }, data }) } as unknown as BraneView;
    expect(await readCardContext(view)).toEqual({ kind: "result", data });
    const other = { request: async () => ({ schema_version: 1, subject: { kind: "domain_record" }, data }) } as unknown as BraneView;
    await expect(readCardContext(other)).rejects.toThrow(PreviewSubjectError);
  });

  it("is refused when it is not one usable file", () => {
    const big = new (class extends Blob { override get size() { return 16 * 1024 * 1024 + 1; } })();
    for (const value of [undefined, null, [], "t1.shumbark", { name: "t1.shumbark" }, { name: "t1.shumbark", blob: "bytes" },
      { name: "", blob }, { name: "../t1.shumbark", blob }, { name: "a\\b.shumbark", blob }, { name: "x".repeat(256), blob },
      { name: "t1.shumbark", sizeBytes: 4, blob }, { name: "huge.shumbark", blob: big }]) {
      expect(() => previewSubject(value)).toThrow(PreviewSubjectError);
    }
  });

  it("keeps only bounded optional details", () => {
    expect(previewSubject({ name: "t1.shumbark", mediaType: 7, capturedAt: "x".repeat(65), blob })).toEqual({ name: "t1.shumbark", mediaType: "", sizeBytes: 3, blob });
  });
});
