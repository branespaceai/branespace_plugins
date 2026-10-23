/** Byte ranges of samples inside a file and grouped reads of contiguous ranges. */
export interface ByteRange { offset: number; size: number }

/** Groups ranges that sit back to back into one read each, preserving the input order. */
export function groupContiguous(ranges: readonly ByteRange[]): Array<{ offset: number; size: number; members: number[] }> {
  const groups: Array<{ offset: number; size: number; members: number[] }> = [];
  ranges.forEach((range, index) => {
    const last = groups[groups.length - 1];
    if (last && last.offset + last.size === range.offset) { last.size += range.size; last.members.push(index); }
    else groups.push({ offset: range.offset, size: range.size, members: [index] });
  });
  return groups;
}

/** Reads every range from the file with one slice per contiguous group; returns views in input order. */
export async function readRanges(file: Blob, ranges: readonly ByteRange[]): Promise<Uint8Array[]> {
  const output: Uint8Array[] = new Array(ranges.length);
  const groups = groupContiguous(ranges);
  await Promise.all(groups.map(async (group) => {
    const buffer = await file.slice(group.offset, group.offset + group.size).arrayBuffer();
    if (buffer.byteLength !== group.size) throw new Error("The file ended before a sample could be read.");
    let cursor = 0;
    for (const index of group.members) {
      const range = ranges[index]!;
      output[index] = new Uint8Array(buffer, cursor, range.size);
      cursor += range.size;
    }
  }));
  return output;
}
