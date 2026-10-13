import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import test from "node:test";
const ui = fileURLToPath(new URL("../ui/", import.meta.url));
test("Solid/Kobalte workspace and contextual bridge interactions", { timeout: 29_000 }, () => {
  assert.ok(existsSync(new URL("../ui/node_modules/vitest/vitest.mjs", import.meta.url)), "Install locked UI test dependencies first: cd ui && npm ci");
  const result = spawnSync("npm", ["test"], { cwd: ui, encoding: "utf8", timeout: 25_000 });
  assert.equal(result.status, 0, `${result.stdout ?? ""}\n${result.stderr ?? ""}\n${result.error ?? ""}`);
});
