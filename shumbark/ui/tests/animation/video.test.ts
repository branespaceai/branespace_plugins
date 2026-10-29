// @vitest-environment node
import { describe, expect, it } from "vitest";
import { canEncodeVideo, encodeWebm, webm, type VideoChunk } from "../../src/animation/video";

interface Element { id: number; body: Uint8Array; children?: Element[] }
const MASTERS = new Set([0x1a45dfa3, 0x18538067, 0x1654ae6b, 0xae, 0xe0, 0x1f43b675, 0x1549a966]);
/** EBML read back: IDs keep their length marker, sizes are variable-length integers. */
function parse(bytes: Uint8Array, start = 0, end = bytes.length): Element[] {
  const out: Element[] = [];
  let at = start;
  const vint = (keepMarker: boolean) => {
    const first = bytes[at]!;
    let length = 1;
    while (length <= 8 && !(first & (0x80 >> (length - 1)))) length += 1;
    let value = keepMarker ? first : first & (0xff >> length);
    for (let index = 1; index < length; index += 1) value = value * 256 + bytes[at + index]!;
    at += length;
    return value;
  };
  while (at < end) {
    const id = vint(true), size = vint(false);
    const body = bytes.subarray(at, at + size);
    out.push({ id, body, ...(MASTERS.has(id) ? { children: parse(bytes, at, at + size) } : {}) });
    at += size;
  }
  expect(at).toBe(end);
  return out;
}
const find = (elements: readonly Element[], id: number) => elements.find((element) => element.id === id)!;
const text = (element: Element) => String.fromCharCode(...element.body);
const uint = (element: Element) => element.body.reduce((value, byte) => value * 256 + byte, 0);

describe("WebM video", () => {
  it("write a header, one video track and clusters that start at key frames", () => {
    const chunk = (time: number, key: boolean): VideoChunk => ({ data: Uint8Array.of(1, 2, 3), time, key });
    const bytes = webm({ width: 320, height: 240, fps: 25, codec: "V_VP9" }, [chunk(0, true), chunk(40, false), chunk(80, true), chunk(120, false)]);
    const [header, segment] = parse(bytes);
    expect(text(find(header!.children!, 0x4282))).toBe("webm");
    const track = find(find(segment!.children!, 0x1654ae6b).children!, 0xae);
    expect([text(find(track.children!, 0x86)), uint(find(find(track.children!, 0xe0).children!, 0xb0)), uint(find(track.children!, 0x23e383))]).toEqual(["V_VP9", 320, 40_000_000]);
    const clusters = segment!.children!.filter((element) => element.id === 0x1f43b675);
    expect(clusters.map((cluster) => uint(find(cluster.children!, 0xe7)))).toEqual([0, 80]);
    // Each block: track 1, its time from the cluster's, the key frame flag, then the frame's bytes.
    const blocks = clusters[0]!.children!.filter((element) => element.id === 0xa3).map((block) => Array.from(block.body));
    expect(blocks).toEqual([[0x81, 0, 0, 0x80, 1, 2, 3], [0x81, 0, 40, 0, 1, 2, 3]]);
    expect(new DataView(find(find(segment!.children!, 0x1549a966).children!, 0x4489).body.slice().buffer).getFloat64(0)).toBe(160);
  });

  it("say so where the browser has no encoder", async () => {
    expect(canEncodeVideo()).toBe(false);
    await expect(encodeWebm([new Blob()], 30)).rejects.toThrow(/cannot encode video/);
  });
});
