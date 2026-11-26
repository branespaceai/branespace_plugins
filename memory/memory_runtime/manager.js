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
  var clearButton = button("Clear search", function () {
    searchInput.value = "";
    submitSearch();
  });
  clearButton.hidden = true;
  var refreshButton = button("Refresh", function () { load(trail, search); });
  refreshButton.title = "Refresh this page";
  form.append(searchInput, searchButton, clearButton, refreshButton);
  searchInput.onkeydown = function (event) {
    if (event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      submitSearch();
    }
  };
  function submitSearch() { load([undefined], searchInput.value.trim() || undefined); }
  var scroller = element("div", undefined, "memory-manager__results");
  var table = element("table");
  table.setAttribute("aria-label", "Saved memories, newest first");
  var head = table.createTHead().insertRow();
  ["Memory", "Scope", "Actions"].forEach(function (label) {
    var cell = element("th", label);
    cell.scope = "col";
    head.append(cell);
  });
  var list = table.createTBody();
  scroller.append(table);
  var footer = element("footer");
  var pagination = element("nav", undefined, "memory-manager__pagination");
  pagination.setAttribute("aria-label", "Memory pages");
  var previous = button("Previous", function () { load(trail.slice(0, -1), search); });
  var next = button("Next", function () { load(trail.concat([nextCursor]), search); });
  pagination.append(previous, next);
  var pageLabel = element("span", undefined, "memory-manager__page");
  footer.append(pageLabel, pagination);
  root.className = "memory-manager";
  root.append(form, scroller, footer, status);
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
      var payload = { schema_version: 1, limit: 25 };
      if (nextSearch !== undefined) payload.search = nextSearch;
      if (nextTrail[nextTrail.length - 1] !== undefined) payload.cursor = nextTrail[nextTrail.length - 1];
      var response = await invoke("query", payload);
      if (response.outcome !== "completed" || !response.result || !Array.isArray(response.result.items)) throw new Error("Unavailable");
      items = response.result.items;
      nextCursor = response.result.next_cursor;
      trail = nextTrail;
      search = nextSearch;
      clearButton.hidden = !search;
      pagination.hidden = !nextCursor && trail.length === 1;
      var groupCount = renderItems();
      pageLabel.textContent = (pagination.hidden ? "" : "Page " + trail.length + " · ") +
        items.length + (items.length === 1 ? " memory" : " memories") +
        (search ? " matching this search" : " · Newest first") +
        (items.length > groupCount ? " · " + groupCount + " distinct rows" : "");
      status.textContent = "";
      scroller.scrollTop = 0;
    } catch (_error) {
      status.textContent = "Memory could not be read. Refresh to try again. The previous list may be stale.";
    } finally { setBusy(false); }
  }

  function renderItems() {
    list.replaceChildren();
    if (!items.length) {
      var empty = list.insertRow().insertCell();
      empty.colSpan = 3;
      empty.className = "memory-manager__empty";
      empty.textContent = nextCursor ? "No matches on this page. Next checks older memories." :
        search ? "No memories match your search." : "No saved memories on this page.";
    }
    var groups = new Map();
    items.forEach(function (item) {
      var key = JSON.stringify([item.memory_scope_id, item.text]);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    });
    groups.forEach(function (copies) {
      var item = copies[0];
      var row = list.insertRow();
      var fact = element("th", item.text);
      fact.scope = "row";
      row.append(fact);
      row.insertCell().textContent = item.memory_scope_id;
      var actions = row.insertCell();
      if (copies.length === 1) {
        actions.append(forgetButton(item));
        return;
      }
      var detail = list.insertRow();
      detail.hidden = true;
      detail.id = "memory-copies-" + list.rows.length;
      var cell = detail.insertCell();
      cell.colSpan = 3;
      cell.className = "memory-manager__copies";
      copies.forEach(function (copy, index) {
        var line = element("div");
        line.append(element("span", (index === 0 ? "Newest copy" : "Copy " + (index + 1)) +
          " · Revision " + copy.revision), forgetButton(copy));
        cell.append(line);
      });
      var toggle = button(copies.length + " copies", function () {
        detail.hidden = !detail.hidden;
        toggle.setAttribute("aria-expanded", String(!detail.hidden));
      });
      toggle.title = "Show identical copies on this page";
      toggle.setAttribute("aria-controls", detail.id);
      toggle.setAttribute("aria-expanded", "false");
      actions.append(toggle);
    });
    return groups.size;
  }

  function forgetButton(item) {
    var action = button("Forget", function () { forget(item); });
    action.classList.add("ui-action--danger");
    action.title = "Review removal of this memory";
    return action;
  }

  async function forget(item) {
    if (busy) return;
    setBusy(true);
    var message;
    try {
      // The host derives the displayed text and retains the private action id.
      var response = await invoke("forget", { memory_id: item.memory_id,
        memory_scope_id: item.memory_scope_id, expected_revision: item.revision });
      if (response.outcome === "cancelled") { status.textContent = "Forget cancelled."; return; }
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
    } finally { setBusy(false); }
    await load(trail, search);
    status.textContent = message + (status.textContent ? " " + status.textContent : "");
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
