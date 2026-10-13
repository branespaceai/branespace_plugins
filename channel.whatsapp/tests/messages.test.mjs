// Pure message normalization; runs without node_modules or WhatsApp.
import test from 'node:test';
import assert from 'node:assert/strict';
import {directJid, normalizeMessage} from '../whatsapp_helper/messages.mjs';

const own = '420700000001@s.whatsapp.net';
const lid = '77000000000001@lid';
const allowed = new Set([own, lid]);
const raw = (extra = {}) => ({
  key: {id: '3EB0C4F5A1B2C3D4', remoteJid: own, fromMe: true},
  messageTimestamp: 1_790_000_000, message: {conversation: '!brane ping'}, ...extra,
});

test('device, agent and legacy suffixes normalize', () => {
  assert.equal(directJid('420700000001:2@s.whatsapp.net'), own);
  assert.equal(directJid('420700000001_1:3@c.us'), own);
  assert.equal(directJid('77000000000001:9@lid'), lid);
});

test('groups, broadcasts, newsletters and malformed ids are not direct chats', () => {
  for (const jid of ['123456789@g.us', 'status@broadcast', '12345@newsletter', 'bad', '', 7, null]) {
    assert.equal(directJid(jid), '');
  }
});

test('live text in an authorized chat is forwarded exactly', () => {
  assert.deepEqual(normalizeMessage(raw(), 'notify', allowed), {
    id: '3EB0C4F5A1B2C3D4', chat: own, chat_alt: '', from_me: true, timestamp: 1_790_000_000,
    text: '!brane ping',
  });
});

test('history, other chats and group participants are dropped', () => {
  assert.equal(normalizeMessage(raw(), 'append', allowed), null);
  assert.equal(normalizeMessage(raw({key: {id: 'ABCDEFGH12', remoteJid: '420700000002@s.whatsapp.net'}}),
    'notify', allowed), null);
  assert.equal(normalizeMessage(raw({key: {id: 'ABCDEFGH12', remoteJid: own, participant: lid}}),
    'notify', allowed), null);
});

test('LID-addressed self chat keeps both identities', () => {
  const result = normalizeMessage(raw({key: {id: 'ABCDEFGH12', remoteJid: lid, remoteJidAlt: own, fromMe: true}}),
    'notify', allowed);
  assert.equal(result.chat, lid);
  assert.equal(result.chat_alt, own);
});

test('extended and disappearing text are text; everything else is not', () => {
  const text = body => normalizeMessage(raw({message: body}), 'notify', allowed)?.text ?? null;
  assert.equal(text({extendedTextMessage: {text: '!brane status', contextInfo: {expiration: 86400}}}), '!brane status');
  assert.equal(text({ephemeralMessage: {message: {conversation: '!brane ping'}}}), '!brane ping');
  assert.equal(text({conversation: '!brane ping', messageContextInfo: {deviceListMetadata: {}}}), '!brane ping');
  for (const body of [
    {imageMessage: {caption: '!brane job'}},
    {protocolMessage: {editedMessage: {conversation: '!brane job'}}},
    {reactionMessage: {text: '👍'}},
    {viewOnceMessageV2: {message: {conversation: '!brane job'}}},
    {extendedTextMessage: {text: '!brane job', contextInfo: {quotedMessage: {conversation: 'x'}}}},
    {extendedTextMessage: {text: '!brane job', contextInfo: {isForwarded: true}}},
    {extendedTextMessage: {text: '!brane job', contextInfo: {forwardingScore: 2}}},
    {conversation: '!brane a', extendedTextMessage: {text: '!brane b'}},
    {conversation: ''},
  ]) {
    assert.equal(text(body), null, JSON.stringify(body));
  }
});

test('size, NUL, id and timestamp bounds', () => {
  assert.equal(normalizeMessage(raw({message: {conversation: 'é'.repeat(8193)}}), 'notify', allowed), null);
  assert.equal(normalizeMessage(raw({message: {conversation: 'a\0b'}}), 'notify', allowed), null);
  assert.equal(normalizeMessage(raw({key: {id: 'short', remoteJid: own}}), 'notify', allowed), null);
  assert.equal(normalizeMessage(raw({messageTimestamp: 'bad'}), 'notify', allowed), null);
  assert.equal(normalizeMessage(raw({messageTimestamp: -1}), 'notify', allowed), null);
});
