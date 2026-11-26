// @vitest-environment node
import { describe, expect, it } from "vitest";
import { conversationOpener, type BraneView } from "../../src/platform/host/view";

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
