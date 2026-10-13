// Pure WhatsApp message normalization. No dependency imports, so it is testable
// without node_modules. Python validates every field again before Core sees it.

export const MAX_TEXT_BYTES = 16_384;
const JID = /^([1-9][0-9]{4,19})(?:_[0-9]{1,5})?(?::[0-9]{1,5})?@(s\.whatsapp\.net|c\.us|lid)$/;
const MESSAGE_ID = /^[A-Za-z0-9]{8,64}$/;
const encoder = new TextEncoder();

/** One exact direct-user JID without agent or device suffix, or ''. */
export function directJid(value) {
  if (typeof value !== 'string' || value.length > 64) return '';
  const match = JID.exec(value);
  if (!match) return '';
  return `${match[1]}@${match[2] === 'c.us' ? 's.whatsapp.net' : match[2]}`;
}

function unwrap(content) {
  let body = content;
  for (let depth = 0; depth < 3 && body && typeof body === 'object' && body.ephemeralMessage; depth++) {
    body = body.ephemeralMessage.message;
  }
  return body && typeof body === 'object' ? body : undefined;
}

// Exactly one original text payload. Edits, reactions, media, captions, polls,
// view-once content, quotes and identified forwards are not text requests.
function textOf(body) {
  const keys = Object.keys(body).filter(key =>
    key !== 'messageContextInfo' && body[key] !== undefined && body[key] !== null);
  if (keys.length !== 1) return undefined;
  if (keys[0] === 'conversation') return typeof body.conversation === 'string' ? body.conversation : undefined;
  if (keys[0] !== 'extendedTextMessage') return undefined;
  const message = body.extendedTextMessage;
  const context = message?.contextInfo;
  if (context && (context.quotedMessage || context.stanzaId || context.isForwarded ||
      Number(context.forwardingScore) > 0)) return undefined;
  return typeof message?.text === 'string' ? message.text : undefined;
}

/**
 * Normalize one live `messages.upsert` entry for an authorized direct chat.
 * History appends, groups, other chats and non-text content return null.
 */
export function normalizeMessage(raw, type, allowedChats) {
  if (type !== 'notify' || !raw || typeof raw !== 'object') return null;
  const key = raw.key ?? {};
  if (typeof key.id !== 'string' || !MESSAGE_ID.test(key.id) || key.participant) return null;
  const chat = directJid(key.remoteJid);
  const alt = key.remoteJidAlt ? directJid(key.remoteJidAlt) : '';
  if (!chat || (key.remoteJidAlt && !alt)) return null;
  if (!allowedChats.has(chat) && !(alt && allowedChats.has(alt))) return null;
  const body = unwrap(raw.message);
  if (!body) return null;
  const text = textOf(body);
  if (typeof text !== 'string' || !text || text.includes('\0') ||
      encoder.encode(text).length > MAX_TEXT_BYTES) return null;
  const timestamp = Number(raw.messageTimestamp);
  if (!Number.isSafeInteger(timestamp) || timestamp <= 0) return null;
  return {id: key.id, chat, chat_alt: alt, from_me: key.fromMe === true, timestamp, text};
}
