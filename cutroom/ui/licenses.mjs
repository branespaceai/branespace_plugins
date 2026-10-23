// Collect the exact licence text of every production dependency into metadata/licenses.
import { readFile, readdir, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const root = fileURLToPath(new URL(".", import.meta.url));
const lock = JSON.parse(await readFile(join(root, "package-lock.json"), "utf8"));
const entries = [];
for (const [path, info] of Object.entries(lock.packages)) {
  if (!path || info.dev) continue;
  const name = path.slice(path.lastIndexOf("node_modules/") + "node_modules/".length);
  const directory = join(root, path);
  const manifest = JSON.parse(await readFile(join(directory, "package.json"), "utf8"));
  const files = (await readdir(directory)).filter((file) => /^(licen[cs]e|copying)/i.test(file));
  const texts = [];
  for (const file of files) texts.push((await readFile(join(directory, file), "utf8")).trim());
  const license = typeof manifest.license === "string" ? manifest.license : JSON.stringify(manifest.license);
  if (!/^(MIT|BSD-3-Clause|BSD-2-Clause|ISC|Apache-2.0|0BSD)$/.test(license)) throw new Error(`${name}@${manifest.version} has a non-permissive or unknown licence: ${license}`);
  entries.push({ name, version: manifest.version, license, text: texts.join("\n\n") || "(no licence file in package; see package.json)" });
}
entries.sort((a, b) => a.name.localeCompare(b.name));
const output = entries.map((entry) => `${entry.name} ${entry.version} (${entry.license})\n${"=".repeat(72)}\n${entry.text}\n`).join("\n\n");
await writeFile(join(root, "metadata/licenses/runtime-dependencies.txt"), output);
console.log(`${entries.length} runtime dependencies recorded`);
for (const entry of entries) console.log(`  ${entry.name}@${entry.version} ${entry.license}`);
