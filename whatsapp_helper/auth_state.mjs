// Private linked-device key store in Baileys' multi-file layout. Unlike the
// upstream demo store, every write is atomic and unreadable credentials fail
// closed instead of being replaced by a new, unlinked identity.

import {randomBytes} from 'node:crypto';
import {chmod, lstat, mkdir, open, readFile, readdir, rename, unlink} from 'node:fs/promises';
import {join} from 'node:path';
import {BufferJSON, initAuthCreds, proto} from '@whiskeysockets/baileys';

const MAX_FILE_BYTES = 4 * 1024 * 1024;

function fileName(name) {
  const fixed = name.replace(/\//g, '__').replace(/:/g, '-');
  if (!/^[A-Za-z0-9._@=+-]{1,200}\.json$/.test(fixed)) throw new Error('invalid_key_name');
  return fixed;
}

/**
 * mode 'link' requires an empty private folder; other modes require linked
 * credentials. `onFailure` stops the helper when a write cannot be proven.
 */
export async function openAuthState(folder, {mode, onFailure}) {
  await mkdir(folder, {recursive: true, mode: 0o700});
  const info = await lstat(folder);
  if (!info.isDirectory() || info.isSymbolicLink()) throw new Error('invalid_device_folder');
  await chmod(folder, 0o700);
  const queues = new Map();
  let failed = false;

  const serialize = (file, task) => {
    const next = (queues.get(file) ?? Promise.resolve()).then(task);
    queues.set(file, next.catch(() => {}));
    return next;
  };
  const target = name => join(folder, fileName(name));

  async function readJson(name) {
    const path = target(name);
    return serialize(path, async () => {
      let text;
      try {
        text = await readFile(path, {encoding: 'utf8'});
      } catch (error) {
        if (error?.code === 'ENOENT') return null;
        throw error;
      }
      if (text.length > MAX_FILE_BYTES) throw new Error('key_file_too_large');
      return JSON.parse(text, BufferJSON.reviver);
    });
  }

  async function writeJson(name, value) {
    const path = target(name);
    return serialize(path, async () => {
      const temporary = `${path}.${randomBytes(6).toString('hex')}.tmp`;
      const handle = await open(temporary, 'wx', 0o600);
      try {
        await handle.writeFile(JSON.stringify(value, BufferJSON.replacer));
        await handle.sync();
      } finally {
        await handle.close();
      }
      await rename(temporary, path);
    }).catch(error => {
      if (!failed) { failed = true; onFailure('auth_write_failed'); }
      throw error;
    });
  }

  async function removeJson(name) {
    const path = target(name);
    return serialize(path, async () => {
      try { await unlink(path); } catch (error) { if (error?.code !== 'ENOENT') throw error; }
    }).catch(error => {
      if (!failed) { failed = true; onFailure('auth_write_failed'); }
      throw error;
    });
  }

  const entries = (await readdir(folder)).filter(name => !name.startsWith('.'));
  let creds;
  if (mode === 'link') {
    if (entries.length) throw new Error('device_folder_not_empty');
    creds = initAuthCreds();
  } else {
    creds = await readJson('creds.json');
    if (!creds?.me?.id) throw new Error('not_linked');
  }

  return {
    state: {
      creds,
      keys: {
        get: async (type, ids) => {
          const values = {};
          await Promise.all(ids.map(async id => {
            let value = await readJson(`${type}-${id}.json`);
            if (type === 'app-state-sync-key' && value) {
              value = proto.Message.AppStateSyncKeyData.fromObject(value);
            }
            values[id] = value;
          }));
          return values;
        },
        set: async data => {
          const tasks = [];
          for (const category in data) {
            for (const id in data[category]) {
              const value = data[category][id];
              const name = `${category}-${id}.json`;
              tasks.push(value ? writeJson(name, value) : removeJson(name));
            }
          }
          await Promise.all(tasks);
        },
      },
    },
    saveCreds: () => writeJson('creds.json', creds),
    flush: async () => { await Promise.allSettled([...queues.values()]); },
    get failed() { return failed; },
  };
}
