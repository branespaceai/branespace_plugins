/**
 * A ZIP archive of files stored as they are: rendered frames are PNGs, compressed already. Names are UTF-8;
 * every entry is dated 1 January 1980, as the format has no "no date". Archives past the plain format's
 * limits (65,535 entries, 4 GiB) are refused rather than written wrong.
 */

export class ZipError extends Error {}

export interface ZipEntry {
  readonly name: string;
  readonly data: Blob;
}

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

/** The CRC-32 the ZIP format checks each file by. */
export function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (let at = 0; at < bytes.length; at += 1) crc = CRC_TABLE[(crc ^ bytes[at]!) & 0xff]! ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

const LIMIT = 0xffffffff;
const DOS_DATE = (1 << 5) | 1;
const UTF8 = 0x0800;

export async function zipStored(entries: readonly ZipEntry[]): Promise<Blob> {
  if (entries.length > 0xffff) throw new ZipError("A ZIP archive holds at most 65,535 files.");
  const parts: BlobPart[] = [];
  const central: Uint8Array<ArrayBuffer>[] = [];
  let offset = 0;
  for (const entry of entries) {
    const name = new TextEncoder().encode(entry.name);
    const size = entry.data.size;
    if (offset + size + 30 + name.length > LIMIT) throw new ZipError("The frames are more than a ZIP archive can hold (4 GiB).");
    const crc = crc32(new Uint8Array(await entry.data.arrayBuffer()));
    const local = new Uint8Array(30 + name.length);
    const head = new DataView(local.buffer);
    head.setUint32(0, 0x04034b50, true);
    head.setUint16(4, 20, true);
    head.setUint16(6, UTF8, true);
    head.setUint16(12, DOS_DATE, true);
    head.setUint32(14, crc, true);
    head.setUint32(18, size, true);
    head.setUint32(22, size, true);
    head.setUint16(26, name.length, true);
    local.set(name, 30);
    const record = new Uint8Array(46 + name.length);
    const fields = new DataView(record.buffer);
    fields.setUint32(0, 0x02014b50, true);
    fields.setUint16(4, 20, true);
    fields.setUint16(6, 20, true);
    fields.setUint16(8, UTF8, true);
    fields.setUint16(14, DOS_DATE, true);
    fields.setUint32(16, crc, true);
    fields.setUint32(20, size, true);
    fields.setUint32(24, size, true);
    fields.setUint16(28, name.length, true);
    fields.setUint32(42, offset, true);
    record.set(name, 46);
    central.push(record);
    parts.push(local, entry.data);
    offset += local.length + size;
  }
  const directory = central.reduce((total, record) => total + record.length, 0);
  if (offset + directory > LIMIT) throw new ZipError("The frames are more than a ZIP archive can hold (4 GiB).");
  const end = new Uint8Array(22);
  const tail = new DataView(end.buffer);
  tail.setUint32(0, 0x06054b50, true);
  tail.setUint16(8, entries.length, true);
  tail.setUint16(10, entries.length, true);
  tail.setUint32(12, directory, true);
  tail.setUint32(16, offset, true);
  return new Blob([...parts, ...central, end], { type: "application/zip" });
}
