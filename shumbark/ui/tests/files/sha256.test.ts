// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";
import { decodePayload, encodePayload, sha256 } from "../../src/files/scene/payload";
import { sha256Portable } from "../../src/files/scene/sha256";

afterEach(() => { vi.unstubAllGlobals(); });

const hex = (bytes: Uint8Array) => [...bytes].map((value) => value.toString(16).padStart(2, "0")).join("");
const webCrypto = async (bytes: Uint8Array) => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes as Uint8Array<ArrayBuffer>)));

describe("portable SHA-256 (workers without WebCrypto)", () => {
  it("matches the FIPS 180-4 examples", () => {
    expect(hex(sha256Portable(new Uint8Array()))).toBe("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    expect(hex(sha256Portable(new TextEncoder().encode("abc")))).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    expect(hex(sha256Portable(new TextEncoder().encode("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"))))
      .toBe("248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  });

  it("matches WebCrypto at every padding boundary and for a megabyte", async () => {
    for (const length of [1, 55, 56, 57, 63, 64, 65, 119, 120, 127, 128, 1000, 1 << 20]) {
      const bytes = new Uint8Array(length);
      for (let index = 0; index < length; index += 1) bytes[index] = (index * 7919 + 13) & 0xff;
      expect(hex(sha256Portable(bytes)), String(length)).toBe(await webCrypto(bytes));
    }
  });

  it("lets the payload codec work where WebCrypto is missing, as in the sandboxed frame's worker", async () => {
    const raw = new TextEncoder().encode("shumbark ".repeat(300));
    const expected = await webCrypto(raw);
    vi.stubGlobal("crypto", { getRandomValues: crypto.getRandomValues.bind(crypto) });
    expect(globalThis.crypto.subtle).toBeUndefined();
    expect(hex(await sha256(raw))).toBe(expected);
    const encoded = await encodePayload(raw, true);
    expect(hex(encoded.sha256)).toBe(expected);
    const decoded = await decodePayload(encoded.stored, encoded.flags, encoded.rawLength, encoded.sha256, raw.length);
    expect(new TextDecoder().decode(decoded)).toBe("shumbark ".repeat(300));
  });

  it("hashes a view without reading outside it", async () => {
    const backing = new Uint8Array(200).fill(9);
    const view = backing.subarray(17, 150);
    expect(hex(sha256Portable(view))).toBe(await webCrypto(view.slice()));
  });
});
