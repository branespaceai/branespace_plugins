/** Text that crosses to the Shell's Agent: bounded, well formed and free of control characters. */
const LABEL_LIMIT = 120;
/** The host carries a refusal of at most 512 UTF-8 bytes; a longer one ends the attachment. */
export const REASON_BYTES = 512;
const OPEN_QUOTE = String.fromCharCode(0x201c);
const CLOSE_QUOTE = String.fromCharCode(0x201d);
const encoder = new TextEncoder();
const byteLength = (text: string) => encoder.encode(text).byteLength;
/** Core's canonical JSON refuses a lone surrogate, which would end the attachment; a name cut inside a pair, or a malformed one, gets U+FFFD. */
export function wellFormed(text: string): string {
  let out = "";
  for (let index = 0; index < text.length; index++) {
    const code = text.charCodeAt(index);
    const next = text.charCodeAt(index + 1);
    if (code >= 0xd800 && code <= 0xdbff && next >= 0xdc00 && next <= 0xdfff) { out += text.slice(index, index + 2); index++; }
    else out += code >= 0xd800 && code <= 0xdfff ? "\ufffd" : text[index];
  }
  return out;
}
/** Text for the model: control characters carry nothing and only inflate the page. */
export const plain = (text: string, limit: number) => text.replace(/[\u0000-\u001f\u007f-\u009f]/g, " ").slice(0, limit);
/** The host refuses control and bidirectional formatting characters and names above 128 characters. */
export function documentLabel(name: string): string {
  return wellFormed(name.replace(/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g, " ").trim().slice(0, LABEL_LIMIT)) || "Untitled cut";
}
/** A name as a person reads it in a sentence: in typographic quotes and shortened. */
export function quote(text: string, limit = 40): string {
  const shown = plain(text, limit + 1);
  return `${OPEN_QUOTE}${shown.length > limit ? `${wellFormed(shown.slice(0, limit))}...` : shown}${CLOSE_QUOTE}`;
}
export const seconds = (time_us: number) => `${(time_us / 1_000_000).toFixed(2)} s`;
/** The text within a UTF-8 byte bound, cut between characters. */
export function withinBytes(text: string, bytes: number): string {
  if (byteLength(text) <= bytes) return text;
  let out = "";
  let used = 0;
  for (const character of text) {
    const size = byteLength(character);
    if (used + size > bytes) break;
    out += character; used += size;
  }
  return out;
}
/** One refusal out of several corrections: whole corrections while they fit the host's bound, then how many were left out. */
export function refusal(parts: readonly string[]): string {
  const clean = parts.map((part) => wellFormed(plain(part, 2000)).trim()).filter(Boolean);
  if (!clean.length) return "The edits could not be staged.";
  const more = (count: number) => count > 0 ? ` (${count} more not shown.)` : "";
  let out = "";
  let shown = 0;
  for (const part of clean) {
    const next = out ? `${out} ${part}` : part;
    if (byteLength(next + more(clean.length - shown - 1)) > REASON_BYTES) break;
    out = next; shown++;
  }
  if (shown) return out + more(clean.length - shown);
  const note = more(clean.length - 1);
  return withinBytes(clean[0]!, REASON_BYTES - byteLength(note)) + note;
}
