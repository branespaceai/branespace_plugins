const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const script = readFileSync(resolve(__dirname, "../memory_runtime/manager.js"), "utf8");
const item = (id, text) => ({ memory_id: id, memory_scope_id: "default", revision: 1, text });

test("search and page through saved facts, then review one exact duplicate", async (t) => {
  const dom = new JSDOM('<main id="branespace-plugin-root"></main>', { runScripts: "outside-only" });
  t.after(() => dom.window.close());
  const { window } = dom;
  const { document } = window;
  const requests = [];
  const port = {
    start() {},
    postMessage(data) { if (data.kind === "request") requests.push(data); },
  };
  const button = (name) => [...document.querySelectorAll("button")].find(el => el.textContent === name);
  async function respond(outcome, result) {
    const message = requests.at(-1);
    port.onmessage({ data: { ...message, kind: "response", outcome, result } });
    await new Promise(resolve => setImmediate(resolve));
  }
  window.eval(script);
  window.dispatchEvent(new window.MessageEvent("message", {
    source: window.parent, ports: [port],
    data: { protocol: "branespace.sandbox_view.bridge.v2", kind: "initialize", mount_nonce: "test", view_type_id: "memory.manager.v2" },
  }));
  assert.equal(requests.length, 1);
  assert.equal(requests[0].payload.limit, 25);
  const copies = [item("newer", "The user likes optics."), item("older", "The user likes optics.")];
  await respond("completed", { items: copies, next_cursor: "older-page" });
  assert.equal(document.querySelectorAll("tbody th").length, 1);
  button("2 copies").click();
  assert.equal(button("2 copies").getAttribute("aria-expanded"), "true");
  const forget = [...document.querySelectorAll("button")].filter(el => el.textContent === "Forget");
  forget[1].click();
  assert.equal(requests.at(-1).payload.memory_id, "older");
  assert.equal(requests.at(-1).payload.expected_revision, 1);
  await respond("cancelled");
  assert.equal(requests.length, 2);
  button("Next").click();
  assert.equal(requests.at(-1).payload.cursor, "older-page");
  await respond("completed", { items: [] });
  assert.equal(button("Previous").disabled, false);
  const input = document.querySelector('input[type="search"]');
  input.value = "optics";
  input.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  assert.equal(requests.at(-1).payload.search, "optics");
  assert.equal(requests.at(-1).payload.cursor, undefined);
  await respond("completed", { items: [] });
  assert.equal(document.querySelector("tbody td").textContent, "No memories match your search.");
  button("Clear search").click();
  assert.equal(requests.at(-1).payload.search, undefined);
  await respond("completed", { items: [copies[0]] });
  assert.equal(document.querySelector("tbody th").textContent, copies[0].text);
});
