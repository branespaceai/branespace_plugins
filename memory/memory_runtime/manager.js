(function () {
  "use strict";

  var protocol = "branespace.sandbox_view.bridge.v2";
  var port;
  var nonce;
  var sequence = 0;
  var pending = new Map();
  var root = document.getElementById("branespace-plugin-root");
  var items = [];
  var trail = [undefined];
  var search;
  var nextCursor;
  var busy = false;

  function element(tag, text, className) {
    var node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  var heading = element("h2", "Saved memories");
  var description = element("p", "Inspect retained propositions and remove an exact revision from active recall. Private history may remain.");
  var status = element("p", "Connecting…", "memory-manager__status");
  status.setAttribute("role", "status");
  var form = element("div", undefined, "memory-manager__toolbar");
  form.setAttribute("role", "search");
  var searchInput = element("input");
  searchInput.type = "search";
  searchInput.maxLength = 256;
  searchInput.placeholder = "Search saved memories";
  searchInput.setAttribute("aria-label", "Search saved memories");
  var searchButton = button("Search", submitSearch);
  var refreshButton = button("Refresh", function () { load(trail, search); });
  form.append(searchInput, searchButton, refreshButton);
  searchInput.onkeydown = function (event) {
    if (event.key !== "Enter") return;
    event.preventDefault();
    submitSearch();
  };
  function submitSearch() { load([undefined], searchInput.value || undefined); }
  var list = element("div", undefined, "memory-manager__list");
  list.setAttribute("aria-label", "Saved memory items");
  var pagination = element("nav", undefined, "memory-manager__pagination");
  pagination.setAttribute("aria-label", "Memory pages");
  var previous = button("Previous", function () { load(trail.slice(0, -1), search); });
  var next = button("Next", function () { load(trail.concat([nextCursor]), search); });
  pagination.append(previous, next);
  root.className = "memory-manager";
  root.append(heading, description, form, status, list, pagination);
  setBusy(true);

  function button(label, click) {
    var node = element("button", label, "ui-action");
    node.type = "button";
    node.onclick = click;
    return node;
  }

  function setBusy(value) {
    busy = value;
    root.setAttribute("aria-busy", String(value));
    root.querySelectorAll("button,input").forEach(function (node) { node.disabled = value; });
    previous.disabled = value || trail.length < 2;
    next.disabled = value || !nextCursor;
  }

  function invoke(operationId, payload) {
    if (!port) return Promise.reject(new Error("Unavailable"));
    var id = "memory-" + (++sequence);
    return new Promise(function (resolve, reject) {
      var timer = window.setTimeout(function () {
        pending.delete(id);
        reject(new Error("Outcome unavailable"));
      }, operationId === "query" ? 35000 : 31 * 60000);
      pending.set(id, { resolve: resolve, reject: reject, timer: timer });
      port.postMessage({ protocol: protocol, kind: "request", mount_nonce: nonce,
        request_id: id, method: "plugin.operation", operation_id: operationId, payload: payload });
    });
  }

  async function load(nextTrail, nextSearch) {
    if (busy) return;
    setBusy(true);
    status.textContent = "Reading saved memories…";
    try {
      var payload = { schema_version: 1, limit: 50 };
      if (nextSearch !== undefined) payload.search = nextSearch;
      if (nextTrail[nextTrail.length - 1] !== undefined) payload.cursor = nextTrail[nextTrail.length - 1];
      var response = await invoke("query", payload);
      if (response.outcome !== "completed" || !response.result || !Array.isArray(response.result.items)) throw new Error("Unavailable");
      items = response.result.items;
      nextCursor = response.result.next_cursor;
      trail = nextTrail;
      search = nextSearch;
      renderItems();
      status.textContent = items.length ? "Showing " + items.length + " memories, newest first." : "No saved memories match this view.";
    } catch (_error) {
      status.textContent = "Memory could not be read. Refresh to try again; the previous list may be stale.";
    } finally { setBusy(false); }
  }

  function renderItems() {
    list.replaceChildren();
    items.forEach(function (item) {
      var card = element("article", undefined, "memory-manager__item");
      card.append(element("p", item.text, "memory-manager__text"));
      card.append(element("small", "Scope: " + item.memory_scope_id + " · Revision " + item.revision));
      var forgetButton = button("Forget", function () { forget(item); });
      forgetButton.classList.add("ui-action--danger");
      card.append(forgetButton);
      list.append(card);
    });
  }

  async function forget(item) {
    if (busy) return;
    setBusy(true);
    var message;
    try {
      // The host derives the displayed text and retains the private action id.
      var response = await invoke("forget", { memory_id: item.memory_id,
        memory_scope_id: item.memory_scope_id, expected_revision: item.revision });
      if (response.outcome === "cancelled") { message = "Forget cancelled."; return; }
      if (response.outcome === "outcome_unknown") {
        message = "The forget outcome is uncertain. Use the host's Retry / reconcile control above; nothing was retried automatically.";
      } else if (response.outcome !== "completed") {
        message = "The forget request was refused. Refresh the current list before trying again.";
      } else {
        var outcome = response.result.outcome;
        message = outcome === "forgotten" || outcome === "already_forgotten"
          ? "Removed from active recall. Private historical records may remain."
          : outcome === "revision_conflict" ? "Memory changed. Review the refreshed revision."
          : outcome === "revectorization_in_progress" ? "Memory is being reindexed. Try again after reindexing finishes."
          : "The selected memory is no longer available.";
      }
    } catch (_error) {
      message = "The outcome could not be confirmed. Review the host's uncertain-action controls before trying again.";
    } finally {
      setBusy(false);
      await load(trail, search);
      status.textContent = message;
    }
  }

  function initialize(event) {
    var value = event.data;
    if (port || event.source !== window.parent || !value || value.protocol !== protocol ||
        value.kind !== "initialize" || value.view_type_id !== "memory.manager.v2" ||
        typeof value.mount_nonce !== "string" || event.ports.length !== 1) return;
    window.removeEventListener("message", initialize);
    nonce = value.mount_nonce;
    port = event.ports[0];
    port.onmessage = function (reply) {
      var data = reply.data;
      if (!data || data.protocol !== protocol || data.mount_nonce !== nonce) return;
      var request = pending.get(data.request_id);
      if (!request) return;
      window.clearTimeout(request.timer);
      pending.delete(data.request_id);
      if (data.kind === "response") request.resolve(data);
      else request.reject(new Error("Operation unavailable"));
    };
    port.start();
    port.postMessage({ protocol: protocol, kind: "ready", mount_nonce: nonce });
    setBusy(false);
    load(trail, search);
  }

  window.addEventListener("message", initialize);
})();
