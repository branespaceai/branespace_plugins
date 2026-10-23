import { describe, expect, it } from "vitest";
import type { Document } from "../src/bridge/validation";
import type { MediaFacts } from "../src/media/inspect";
import { buildProposal, buildYieldText, canonical, documentBytes, factChanges, markProblem, matchFile, parseMedia, proposalProblem, sameDocument } from "../src/contextual/mediaModel";

const PRINT = `sha256:${"a".repeat(64)}`;
function facts(overrides: Partial<MediaFacts> = {}): MediaFacts {
  return { name: "take3.mp4", kind: "video", size_bytes: 4_096, mime: "video/mp4", container: "mp4", duration_ms: 6_080, width: 1280, height: 720,
    video_codec: "avc1.64001f", audio_codec: "mp4a.40.2", frame_rate_milli: 30_000, fingerprint: PRINT, warning: null, ...overrides };
}
function document(overrides: Document = {}): Document {
  return { name: "take3.mp4", kind: "video", description: "", tags: ["interview"], notes: "good lighting from 1:20", marks: [{ label: "intro", in_ms: 0, out_ms: 1_000 }], ...overrides };
}

describe("media record parsing", () => {
  it("reads optional fields as nulls and refuses malformed marks or kinds", () => {
    const record = parseMedia(document());
    expect(record.duration_ms).toBeNull();
    expect(record.marks).toEqual([{ label: "intro", in_ms: 0, out_ms: 1_000 }]);
    expect(() => parseMedia(document({ kind: "film" }))).toThrow("kind");
    expect(() => parseMedia(document({ marks: [{ label: "", in_ms: 0, out_ms: 1 }] }))).toThrow("label");
    expect(() => parseMedia(document({ marks: [{ label: "x", in_ms: 5, out_ms: 1 }] }))).toThrow("in point");
    expect(() => parseMedia(document({ marks: [{ label: "x", in_ms: 0.5, out_ms: 1 }] }))).toThrow("whole milliseconds");
    expect(() => parseMedia(document({ duration_ms: 90_000_000 }))).toThrow("duration_ms");
  });
});

describe("relinking", () => {
  it("treats a recorded fingerprint as authoritative", () => {
    const record = parseMedia(document({ fingerprint: PRINT }));
    expect(matchFile(record, facts())).toEqual({ ok: true, verified: true, warnings: [] });
    const other = matchFile(record, facts({ name: "take3.mp4", fingerprint: `sha256:${"b".repeat(64)}` }));
    expect(other.ok).toBe(false);
    if (!other.ok) expect(other.reason).toContain("fingerprint differs");
  });
  it("binds a record without a fingerprint and warns about name and size differences", () => {
    const record = parseMedia(document({ size_bytes: 10 }));
    const verdict = matchFile(record, facts({ name: "other.mp4" }));
    expect(verdict.ok).toBe(true);
    if (verdict.ok) {
      expect(verdict.verified).toBe(false);
      expect(verdict.warnings.join(" ")).toContain("file name (other.mp4) differs");
      expect(verdict.warnings.join(" ")).toContain("size differs");
      expect(verdict.warnings.at(-1)).toContain("No fingerprint is recorded yet");
    }
  });
});

describe("proposals", () => {
  it("fills computed facts, removes stale ones, keeps user fields and writes yield text without the fingerprint", () => {
    const before = document({ audio_codec: "mp4a.40.2", width: 100, height: 50 });
    const draft = buildProposal(before, facts({ audio_codec: null, width: null, height: null }), [{ label: "best answer", in_ms: 80_000, out_ms: 95_000 }]);
    expect(draft).toEqual({ name: "take3.mp4", kind: "video", description: "", tags: ["interview"], notes: "good lighting from 1:20", container: "mp4", video_codec: "avc1.64001f",
      duration_ms: 6_080, size_bytes: 4_096, fingerprint: PRINT, marks: [{ label: "best answer", in_ms: 80_000, out_ms: 95_000 }],
      yield_text: "take3.mp4\ninterview\nbest answer\ngood lighting from 1:20" });
    expect(draft).not.toHaveProperty("audio_codec");
    expect(JSON.stringify(draft.yield_text)).not.toContain("sha256");
    expect(factChanges(before, facts({ audio_codec: null, width: null, height: null })).map((change) => `${change.key}:${change.before}>${change.after}`))
      .toEqual(["container:not set>mp4", "video_codec:not set>avc1.64001f", "audio_codec:mp4a.40.2>removed", "duration_ms:not set>6080", "width:100>removed", "height:50>removed", `size_bytes:not set>4096`, `fingerprint:not set>${PRINT}`]);
    expect(proposalProblem(draft)).toBeNull();
    expect(sameDocument(draft, buildProposal(before, facts({ audio_codec: null, width: null, height: null }), [{ label: "best answer", in_ms: 80_000, out_ms: 95_000 }]))).toBe(true);
  });
  it("leaves facts alone without a linked file and only rewrites marks and yield text", () => {
    const draft = buildProposal(document({ fingerprint: PRINT, duration_ms: 5 }), null, []);
    expect(draft.fingerprint).toBe(PRINT);
    expect(draft.duration_ms).toBe(5);
    expect(draft.marks).toEqual([]);
    expect(draft.yield_text).toBe("take3.mp4\ninterview\ngood lighting from 1:20");
  });
  it("caps yield text at 2 KiB and skips repeated parts", () => {
    const text = buildYieldText("name", ["name", "tag"], [{ label: "tag", in_ms: 0, out_ms: 1 }], "n".repeat(5_000));
    expect(text.length).toBe(2048);
    expect(text.startsWith("name\ntag\nnnn")).toBe(true);
  });
  it("refuses floats, too many marks and documents above the bridge budget", () => {
    expect(markProblem("x", 1, 0)).toContain("in point");
    expect(markProblem("x".repeat(81), 0, 1)).toContain("at most 80");
    expect(proposalProblem(document({ size_bytes: 1.5 }))).toContain("whole numbers");
    expect(proposalProblem(document({ marks: Array.from({ length: 33 }, (_, index) => ({ label: `m${index}`, in_ms: 0, out_ms: 1 })) }))).toContain("At most 32");
    expect(proposalProblem(document({ notes: "n".repeat(66_000) }))).toContain("64 KiB");
    expect(documentBytes({ b: 1, a: "é" })).toBe(new TextEncoder().encode('{"a":"é","b":1}').length);
    expect(canonical({ z: [1, { y: null, x: true }], a: "s" })).toBe('{"a":"s","z":[1,{"x":true,"y":null}]}');
  });
});
