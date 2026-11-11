/** A .gltf file with its data embedded, built from arrays: buffer views 4-byte aligned in one buffer. */
type Json = Record<string, unknown>;

export class Kit {
  readonly chunks: Uint8Array[] = [];
  length = 0;
  readonly bufferViews: Json[] = [];
  readonly accessors: Json[] = [];

  view(bytes: Uint8Array): number {
    const pad = (4 - (this.length % 4)) % 4;
    if (pad) { this.chunks.push(new Uint8Array(pad)); this.length += pad; }
    this.bufferViews.push({ buffer: 0, byteOffset: this.length, byteLength: bytes.byteLength });
    this.chunks.push(bytes);
    this.length += bytes.byteLength;
    return this.bufferViews.length - 1;
  }

  floats(values: number[], type: "SCALAR" | "VEC2" | "VEC3" | "VEC4", extra: Json = {}): number {
    const size = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[type];
    const data = new Float32Array(values);
    this.accessors.push({ bufferView: this.view(new Uint8Array(data.buffer)), componentType: 5126, count: values.length / size, type, ...extra });
    return this.accessors.length - 1;
  }

  json(rest: Json): Json {
    const bin = new Uint8Array(this.length);
    let at = 0;
    for (const chunk of this.chunks) { bin.set(chunk, at); at += chunk.byteLength; }
    let text = "";
    for (const byte of bin) text += String.fromCharCode(byte);
    return {
      asset: { version: "2.0" },
      ...(this.length ? { buffers: [{ byteLength: this.length, uri: `data:application/octet-stream;base64,${btoa(text)}` }] } : {}),
      bufferViews: this.bufferViews, accessors: this.accessors, ...rest,
    };
  }

  bytes(rest: Json): Uint8Array {
    return new TextEncoder().encode(JSON.stringify(this.json(rest)));
  }
}
