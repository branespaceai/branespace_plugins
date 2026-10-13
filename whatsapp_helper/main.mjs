// WhatsApp helper for the Branespace channel plugin. stdout carries only strict
// JSON-RPC 2.0 lines; the Python provider owns lifecycle, admission and effects.
//
//   node main.mjs link    <device-folder>  QR device linking for an empty folder
//   node main.mjs session <device-folder>  one live connection; no reconnect
//   node main.mjs logout  <device-folder>  remove this linked device

import {isAbsolute} from 'node:path';
import readline from 'node:readline';
import makeWASocket, {Browsers, DisconnectReason, isJidBroadcast, isJidGroup, isJidNewsletter,
  makeCacheableSignalKeyStore} from '@whiskeysockets/baileys';
import pino from 'pino';
import QRCode from 'qrcode';
import {openAuthState} from './auth_state.mjs';
import {MAX_TEXT_BYTES, directJid, normalizeMessage} from './messages.mjs';

// Library diagnostics can contain account data; they never reach any stream.
for (const name of ['log', 'info', 'warn', 'error', 'debug', 'trace']) console[name] = () => {};
process.umask(0o077);

const MAX_INPUT_LINE = 65_536;
const REPLY_PREFIX = '[Branespace] ';
const LINK_SETTLE_MS = 4_000;
const logger = pino({level: 'silent'});
const encoder = new TextEncoder();
const [mode, folder] = process.argv.slice(2);
// The phone's Linked devices list names this OS. A fixed preset per OS sends no
// host details; Browsers.appropriate would also send this computer's OS release.
const BROWSER = ({darwin: Browsers.macOS, win32: Browsers.windows}[process.platform] ??
  Browsers.ubuntu)('Desktop');

let socket;
let auth;
let stopped = false;

const write = frame => process.stdout.write(JSON.stringify({jsonrpc: '2.0', ...frame}) + '\n');
const notify = (method, params = {}) => write({method, params});
const statusCode = update => {
  const code = update?.lastDisconnect?.error?.output?.statusCode;
  return Number.isSafeInteger(code) ? code : null;
};
const refusal = code => Object.assign(new Error(code), {refusal: code});

function ownIds() {
  const account = directJid(socket?.user?.id ?? auth?.state.creds.me?.id);
  const lid = directJid(socket?.user?.lid ?? auth?.state.creds.me?.lid ?? '');
  return {account: account.endsWith('@s.whatsapp.net') ? account : '',
    lid: lid.endsWith('@lid') ? lid : ''};
}

function connect(getMessage = async () => undefined) {
  socket = makeWASocket({
    auth: {creds: auth.state.creds, keys: makeCacheableSignalKeyStore(auth.state.keys, logger)},
    logger, browser: BROWSER, markOnlineOnConnect: false,
    syncFullHistory: false, shouldSyncHistoryMessage: () => false,
    shouldIgnoreJid: jid => isJidGroup(jid) || isJidBroadcast(jid) || isJidNewsletter(jid),
    generateHighQualityLinkPreview: false, connectTimeoutMs: 25_000,
    defaultQueryTimeoutMs: 20_000, getMessage,
  });
  socket.ev.on('creds.update', () => { auth.saveCreds().catch(() => {}); });
  return socket;
}

async function stop(reason, code = null) {
  if (stopped) return;
  stopped = true;
  if (reason) notify('closed', {reason, code});
  try {
    socket?.ev.removeAllListeners();
    socket?.end(undefined);
  } catch { /* The connection is being discarded either way. */ }
  try { await auth?.flush(); } catch { /* Failed writes already stopped the helper. */ }
  process.stdout.write('', () => process.exit(0));
}

function link() {
  let paired = false;
  let restarted = false;
  const start = () => {
    const sock = connect();
    sock.ev.on('connection.update', async update => {
      if (stopped || sock !== socket) return;
      if (update.qr && !paired) {
        try {
          notify('qr', {png: await QRCode.toDataURL(update.qr,
            {errorCorrectionLevel: 'M', margin: 2, width: 320})});
        } catch { await stop('qr_render_failed'); return; }
      }
      if (update.isNewLogin && !paired) { paired = true; notify('paired'); }
      if (update.connection === 'open') {
        const ids = ownIds();
        if (!ids.account) { await stop('identity_unavailable'); return; }
        // Let first-login key uploads settle before the connection closes.
        setTimeout(async () => {
          if (stopped) return;
          await auth.flush();
          if (auth.failed) { await stop('auth_write_failed'); return; }
          notify('linked', ids);
          await stop(null);
        }, LINK_SETTLE_MS);
      }
      if (update.connection === 'close') {
        const code = statusCode(update);
        if (code === DisconnectReason.restartRequired && paired && !restarted) {
          restarted = true;
          start();
          return;
        }
        await stop(!paired && code === DisconnectReason.timedOut ? 'qr_expired' : 'connection_closed', code);
      }
    });
  };
  start();
  return {};
}

function session() {
  const allowed = new Set();
  const sent = new Map();
  let open = false;
  let pending = false;
  let live = false;
  let sending = false;
  const sock = connect(async key => sent.get(key.id));
  const becomeLive = async () => {
    if (live || !open || !pending || stopped) return;
    const ids = ownIds();
    if (!ids.account) { await stop('identity_unavailable'); return; }
    live = true;
    notify('state', {state: 'live', ...ids});
  };
  sock.ev.on('connection.update', async update => {
    if (stopped) return;
    if (update.connection === 'open') { open = true; notify('state', {state: 'open'}); }
    // Pending offline messages are flushed before this flag: they are never live input.
    if (update.receivedPendingNotifications === true) pending = true;
    await becomeLive();
    if (update.connection === 'close') await stop('connection_closed', statusCode(update));
  });
  sock.ev.on('messages.upsert', ({messages, type}) => {
    if (!live || stopped) return;
    for (const raw of messages) {
      const message = normalizeMessage(raw, type, allowed);
      if (message && !sent.has(message.id)) notify('message', message);
    }
  });
  return {
    authorize: ({chats}) => {
      if (!live) throw refusal('not_live');
      const ids = ownIds();
      if (!Array.isArray(chats) || chats.length > 2) throw refusal('invalid_request');
      const accepted = new Set();
      for (const chat of chats) {
        // This release pairs only the account's own chat.
        if (directJid(chat) !== chat || (chat !== ids.account && chat !== ids.lid)) {
          throw refusal('not_authorized');
        }
        accepted.add(chat);
      }
      allowed.clear();
      for (const chat of accepted) allowed.add(chat);
      return {};
    },
    send: async ({chat, text}) => {
      if (!live) throw refusal('not_live');
      if (typeof chat !== 'string' || directJid(chat) !== chat || !allowed.has(chat)) {
        throw refusal('not_authorized');
      }
      if (typeof text !== 'string' || !text.startsWith(REPLY_PREFIX) || text.includes('\0') ||
          encoder.encode(text).length > MAX_TEXT_BYTES) throw refusal('invalid_text');
      if (sending) throw refusal('send_busy');
      sending = true;
      try {
        const result = await sock.sendMessage(chat, {text});
        const id = result?.key?.id;
        if (typeof id !== 'string' || !id) throw new Error('send_unknown');
        sent.set(id, result.message);
        while (sent.size > 128) sent.delete(sent.keys().next().value);
        return {id};
      } catch {
        throw refusal('send_unknown');
      } finally {
        sending = false;
      }
    },
  };
}

function logout() {
  let done = false;
  const sock = connect();
  sock.ev.on('connection.update', async update => {
    if (stopped || done) return;
    if (update.connection === 'open') {
      done = true;
      try {
        await sock.logout();
        notify('logged_out', {already: false});
        await stop(null);
      } catch {
        await stop('logout_unknown');
      }
    } else if (update.connection === 'close') {
      done = true;
      const code = statusCode(update);
      if (code === DisconnectReason.loggedOut) {
        notify('logged_out', {already: true});
        await stop(null);
      } else {
        await stop('connection_closed', code);
      }
    }
  });
  return {};
}

async function main() {
  if (!['link', 'session', 'logout'].includes(mode) || typeof folder !== 'string' || !isAbsolute(folder)) {
    notify('closed', {reason: 'invalid_arguments', code: null});
    process.exit(2);
  }
  try {
    auth = await openAuthState(folder, {mode, onFailure: reason => { void stop(reason); }});
  } catch (error) {
    await stop(error?.message === 'not_linked' ? 'not_linked' : 'device_unavailable');
    return;
  }
  const methods = {link, session, logout}[mode]();
  const input = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
  input.on('line', async line => {
    let request;
    try {
      if (line.length > MAX_INPUT_LINE) throw new Error();
      request = JSON.parse(line);
      if (!request || request.jsonrpc !== '2.0' || !Number.isSafeInteger(request.id) ||
          typeof request.method !== 'string' || typeof request.params !== 'object' ||
          request.params === null || Array.isArray(request.params)) throw new Error();
    } catch {
      await stop('protocol_violation');
      return;
    }
    if (request.method === 'close') {
      write({id: request.id, result: {}});
      await stop(null);
      return;
    }
    const handler = Object.hasOwn(methods, request.method) ? methods[request.method] : undefined;
    try {
      if (!handler) throw refusal('unknown_method');
      write({id: request.id, result: await handler(request.params)});
    } catch (error) {
      write({id: request.id, error: {code: error?.refusal ?? 'operation_failed'}});
    }
  });
  input.on('close', () => { void stop(null); });
}

process.on('SIGTERM', () => { void stop(null); });
process.on('uncaughtException', () => { void stop('helper_exception'); });
process.on('unhandledRejection', () => { void stop('helper_exception'); });
await main();
