(function () {
  "use strict";

  var PROTOCOL = "branespace.sandbox_view.bridge.v1";
  var PLUGIN_ID = "ai.branespace.erp.simple";
  var VIEW_TYPE_ID = "erp.simple.workspace.view.v1";
  // The host owns a 30-second record-query deadline. Keep the iframe timer
  // slightly longer so the host's typed deadline response wins the race.
  var RECORD_REQUEST_TIMEOUT_MS = 31000;
  var PRESENTATION_REQUEST_TIMEOUT_MS = 31 * 60 * 1000;
  var MAX_PENDING_REQUESTS = 16;
  var MAX_STRING_LENGTH = 32768;
  var SHA256_DIGEST = /^sha256:[0-9a-f]{64}$/;
  var ERROR_CODES = Object.freeze([
    "invalid_request",
    "not_found",
    "not_current",
    "rate_limited",
    "deadline_exceeded",
    "unavailable",
    "internal_error",
  ]);
  var RECORD_TYPES = Object.freeze([
    Object.freeze({
      id: "erp.business_partner.v1",
      singular: "business partner",
      plural: "Partners",
      labelColumn: "Partner",
      summaryColumn: "Code, role, status & country",
      empty: "No active business partners yet.",
    }),
    Object.freeze({
      id: "erp.item.v1",
      singular: "item",
      plural: "Items",
      labelColumn: "Item",
      summaryColumn: "SKU, kind, category & status",
      empty: "No active items yet.",
    }),
    Object.freeze({
      id: "erp.warehouse.v1",
      singular: "warehouse",
      plural: "Warehouses",
      labelColumn: "Warehouse",
      summaryColumn: "Code, city, country & status",
      empty: "No active warehouses yet.",
    }),
    Object.freeze({
      id: "erp.stock_position.v1",
      singular: "stock position",
      plural: "Inventory",
      labelColumn: "Position",
      summaryColumn: "Bin, status & count date",
      empty: "No active stock positions yet.",
    }),
    Object.freeze({
      id: "erp.order.v1",
      singular: "order",
      plural: "Orders",
      labelColumn: "Order",
      summaryColumn: "Kind, dates, status & currency",
      empty: "No active orders yet.",
    }),
    Object.freeze({
      id: "erp.order_line.v1",
      singular: "order line",
      plural: "Order lines",
      labelColumn: "Description",
      summaryColumn: "Status",
      empty: "No active order lines yet.",
    }),
    Object.freeze({
      id: "erp.invoice.v1",
      singular: "invoice",
      plural: "Invoices",
      labelColumn: "Invoice",
      summaryColumn: "Dates, status & currency",
      empty: "No active invoices yet.",
    }),
    Object.freeze({
      id: "erp.payment.v1",
      singular: "payment",
      plural: "Payments",
      labelColumn: "Payment",
      summaryColumn: "Date, method & status",
      empty: "No active payments yet.",
    }),
  ]);

  var port = null;
  var mountNonce = null;
  var nextRequestNumber = 1;
  var pending = new Map();
  var currentTypeIndex = 0;
  var records = [];
  var currentCursor = null;
  var nextCursor = null;
  var previousCursors = [];
  var appReady = false;
  var bridgeReady = false;
  var presentationPending = false;
  var loadGeneration = 0;
  var controlsDisabled = true;

  var app;
  var nav;
  var grid;
  var gridCaption;
  var gridScroll;
  var gridHead;
  var gridBody;
  var listStatus;
  var searchInput;
  var clearSearchButton;
  var status;
  var createButton;
  var refreshButton;
  var previousButton;
  var nextButton;
  var navButtons = [];

  function currentType() {
    return RECORD_TYPES[currentTypeIndex];
  }

  function element(name, className, text) {
    var node = document.createElement(name);
    if (className) {
      node.className = className;
    }
    if (text !== undefined) {
      node.textContent = text;
    }
    return node;
  }

  function button(label, className, action) {
    var node = element("button", className, label);
    node.type = "button";
    node.addEventListener("click", action);
    return node;
  }

  function buildApp() {
    if (appReady) {
      return;
    }
    appReady = true;
    document.body.textContent = "";
    app = element("main", "erp-app");
    app.setAttribute("aria-label", "Simple ERP workspace");

    var toolbar = element("header", "erp-toolbar");
    var titleGroup = element("div", "erp-title-group");
    titleGroup.appendChild(element("h1", "erp-heading", "Simple ERP"));
    titleGroup.appendChild(
      element(
        "p",
        "erp-subheading",
        "Partners, products, inventory, orders, invoices, and payments",
      ),
    );
    toolbar.appendChild(titleGroup);

    var toolbarActions = element("div", "erp-toolbar-actions");
    createButton = button("Create business partner", "erp-primary", function () {
      presentOperation("domain_records.present_create");
    });
    refreshButton = button("Refresh", "", function () {
      loadRecords(null, true, refreshButton);
    });
    toolbarActions.appendChild(createButton);
    toolbarActions.appendChild(refreshButton);
    toolbar.appendChild(toolbarActions);

    nav = element("nav", "erp-type-nav");
    nav.setAttribute("aria-label", "ERP record types");
    RECORD_TYPES.forEach(function (typeValue, index) {
      var navButton = button(typeValue.plural, "erp-type-button", function () {
        switchType(index);
      });
      navButton.setAttribute("aria-pressed", index === currentTypeIndex ? "true" : "false");
      navButtons.push(navButton);
      nav.appendChild(navButton);
    });

    var body = element("section", "erp-content");
    body.setAttribute("aria-label", "ERP records");

    var gridToolbar = element("div", "erp-grid-toolbar");
    var searchLabel = element("label", "erp-search");
    searchLabel.appendChild(element("span", "erp-search-label", "Search this page"));
    searchInput = element("input", "erp-search-input");
    searchInput.type = "search";
    searchInput.autocomplete = "off";
    searchInput.placeholder = "Search loaded partners";
    searchInput.addEventListener("input", renderGrid);
    searchLabel.appendChild(searchInput);
    clearSearchButton = button("Clear", "erp-quiet", function () {
      searchInput.value = "";
      searchInput.focus();
      renderGrid();
    });
    clearSearchButton.setAttribute("aria-label", "Clear record search");
    var searchGroup = element("div", "erp-search-group");
    searchGroup.appendChild(searchLabel);
    searchGroup.appendChild(clearSearchButton);
    listStatus = element("p", "erp-status", "Connecting to Branespace…");
    listStatus.setAttribute("role", "status");
    gridToolbar.appendChild(searchGroup);
    gridToolbar.appendChild(listStatus);

    gridScroll = element("div", "erp-grid-scroll");
    gridScroll.tabIndex = 0;
    gridScroll.setAttribute("role", "region");
    gridScroll.setAttribute("aria-label", "Scrollable ERP records");
    grid = element("table", "erp-data-grid");
    gridCaption = element("caption", "erp-visually-hidden", "Partner records");
    grid.appendChild(gridCaption);
    gridHead = element("thead", "");
    gridBody = element("tbody", "");
    grid.appendChild(gridHead);
    grid.appendChild(gridBody);
    gridScroll.appendChild(grid);

    var pagination = element("div", "erp-pagination");
    previousButton = button("Previous", "", function () {
      if (!previousCursors.length) {
        return;
      }
      var previousCursor = previousCursors[previousCursors.length - 1];
      loadRecords(previousCursor, false, previousButton, function () {
        previousCursors.pop();
      });
    });
    nextButton = button("Next", "", function () {
      if (!nextCursor) {
        return;
      }
      var departureCursor = currentCursor;
      var nextPageCursor = nextCursor;
      loadRecords(nextPageCursor, false, nextButton, function () {
        previousCursors.push(departureCursor);
      });
    });
    pagination.appendChild(previousButton);
    pagination.appendChild(nextButton);
    body.appendChild(gridToolbar);
    body.appendChild(gridScroll);
    body.appendChild(pagination);
    renderGridHeader();

    status = element("p", "erp-status erp-global-status", "Connecting to Branespace…");
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");

    app.appendChild(toolbar);
    app.appendChild(nav);
    app.appendChild(body);
    app.appendChild(status);
    document.body.appendChild(app);
    setControlsDisabled(true);
    if (bridgeReady) {
      startApplication();
    }
  }

  function switchType(index) {
    if (!Number.isSafeInteger(index) || index < 0 || index >= RECORD_TYPES.length) {
      return;
    }
    currentTypeIndex = index;
    records = [];
    currentCursor = null;
    nextCursor = null;
    previousCursors = [];
    navButtons.forEach(function (node, itemIndex) {
      node.setAttribute("aria-pressed", itemIndex === index ? "true" : "false");
    });
    createButton.textContent = "Create " + currentType().singular;
    searchInput.value = "";
    searchInput.placeholder = "Search loaded " + currentType().plural.toLowerCase();
    renderGridHeader();
    renderGrid();
    loadRecords(null, true);
  }

  function setControlsDisabled(disabled) {
    controlsDisabled = disabled;
    var rowActions = gridBody
      ? Array.from(gridBody.querySelectorAll(".erp-row-action"))
      : [];
    [createButton, refreshButton, previousButton, nextButton, searchInput]
      .concat(navButtons, rowActions)
      .forEach(function (node) {
        if (node) {
          node.disabled = disabled;
        }
      });
    if (!disabled) {
      previousButton.disabled = previousCursors.length === 0;
      nextButton.disabled = !nextCursor;
    }
    if (clearSearchButton) {
      clearSearchButton.disabled = disabled || searchInput.value.length === 0;
    }
  }

  function setStatus(message, isError) {
    status.textContent = boundedText(message, "Status message");
    status.className = isError
      ? "erp-error erp-global-status"
      : "erp-status erp-global-status";
  }

  function startApplication() {
    if (!appReady || !bridgeReady) {
      return;
    }
    setControlsDisabled(false);
    setStatus("Ready.", false);
    loadRecords(null, true);
  }

  function loadRecords(cursor, resetHistory, focusTarget, commitHistory) {
    var typeValue = currentType();
    var generation = ++loadGeneration;
    var restoreTarget = focusTarget || document.activeElement;
    listStatus.textContent = "Loading " + typeValue.plural.toLowerCase() + "…";
    setControlsDisabled(true);
    var fields = { limit: 50 };
    if (cursor) {
      fields.cursor = cursor;
    }
    request("domain_records.query", typeValue.id, fields)
      .then(function (result) {
        if (typeValue !== currentType() || generation !== loadGeneration) {
          return;
        }
        var page = result;
        records = page.records;
        currentCursor = cursor || null;
        nextCursor = page.next_cursor || null;
        if (resetHistory) {
          previousCursors = [];
        } else if (typeof commitHistory === "function") {
          commitHistory();
        }
        renderGrid();
        setStatus(
          "Loaded " + records.length + " " + typeValue.plural.toLowerCase() + ".",
          false,
        );
      })
      .catch(function (error) {
        if (typeValue !== currentType() || generation !== loadGeneration) {
          return;
        }
        listStatus.textContent = typeValue.plural + " are unavailable.";
        if (port !== null) {
          setStatus(error.message, true);
        }
      })
      .finally(function () {
        if (typeValue === currentType() && generation === loadGeneration) {
          setControlsDisabled(port === null);
          if (port !== null) {
            restoreKeyboardFocus(restoreTarget);
          }
        }
      });
  }

  function restoreKeyboardFocus(node) {
    if (!node || node === document.body) {
      return;
    }
    var target = node;
    if (
      !document.body.contains(target) ||
      target.disabled ||
      typeof target.focus !== "function"
    ) {
      target = gridScroll;
    }
    if (target && document.body.contains(target) && typeof target.focus === "function") {
      target.focus();
    }
  }

  function renderGridHeader() {
    var typeValue = currentType();
    gridCaption.textContent = typeValue.plural + " records";
    gridHead.textContent = "";
    var row = element("tr", "");
    [typeValue.labelColumn, typeValue.summaryColumn, "Updated", "Revision", "Actions"]
      .forEach(function (label, index, headings) {
        var heading = element(
          "th",
          index === headings.length - 1 ? "erp-actions-column" : "",
          label,
        );
        heading.scope = "col";
        row.appendChild(heading);
      });
    gridHead.appendChild(row);
  }

  function filteredRecords() {
    var searchTerm = searchInput.value.trim().toLocaleLowerCase();
    if (!searchTerm) {
      return records;
    }
    return records.filter(function (record) {
      return (record.label + "\n" + record.summary)
        .toLocaleLowerCase()
        .includes(searchTerm);
    });
  }

  function renderGrid() {
    var typeValue = currentType();
    var visibleRecords = filteredRecords();
    gridBody.textContent = "";
    clearSearchButton.disabled = searchInput.disabled || searchInput.value.length === 0;
    if (!records.length) {
      listStatus.textContent = typeValue.empty;
    } else if (visibleRecords.length === records.length) {
      listStatus.textContent = records.length + " on this page";
    } else {
      listStatus.textContent =
        visibleRecords.length + " of " + records.length + " on this page";
    }

    if (!visibleRecords.length) {
      var emptyRow = element("tr", "");
      var emptyCell = element(
        "td",
        "erp-grid-empty",
        records.length ? "No loaded records match this search." : typeValue.empty,
      );
      emptyCell.colSpan = 5;
      emptyRow.appendChild(emptyCell);
      gridBody.appendChild(emptyRow);
      return;
    }

    visibleRecords.forEach(function (record) {
      var row = element("tr", "erp-grid-row");
      var label = element("th", "erp-grid-primary", record.label);
      label.scope = "row";
      row.appendChild(label);
      row.appendChild(
        element(
          "td",
          "erp-grid-summary",
          record.summary ? record.summary.replaceAll("\n", " · ") : "Not set",
        ),
      );
      row.appendChild(
        element("td", "erp-grid-time", displayTimestamp(record.changed_at)),
      );
      row.appendChild(element("td", "erp-grid-revision", String(record.revision)));
      var actions = element("td", "erp-row-actions");
      var actionGroup = element("div", "erp-row-action-group");
      var editButton = button("Edit", "erp-row-action erp-row-action--primary", function () {
        presentOperation("domain_records.present_update", record.record_id);
      });
      editButton.setAttribute("aria-label", "Edit " + record.label.slice(0, 160));
      var removeButton = button("Remove", "erp-row-action erp-row-action--danger", function () {
        presentOperation("domain_records.present_delete", record.record_id);
      });
      removeButton.setAttribute(
        "aria-label",
        "Remove " + record.label.slice(0, 160),
      );
      editButton.disabled = controlsDisabled;
      removeButton.disabled = controlsDisabled;
      actionGroup.appendChild(editButton);
      actionGroup.appendChild(removeButton);
      actions.appendChild(actionGroup);
      row.appendChild(actions);
      gridBody.appendChild(row);
    });
  }

  function displayTimestamp(value) {
    var parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) {
      return value;
    }
    return new Intl.DateTimeFormat(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(parsed);
  }

  function presentOperation(method, recordId) {
    if (presentationPending) {
      return;
    }
    var typeValue = currentType();
    var invokingControl = document.activeElement;
    var fields = {};
    if (recordId) {
      fields.record_id = recordId;
    }
    var openingMessage =
      method === "domain_records.present_create"
        ? "Opening new " + typeValue.singular + " form…"
        : method === "domain_records.present_update"
          ? "Opening " + typeValue.singular + " editor…"
          : "Opening remove confirmation…";
    presentationPending = true;
    setControlsDisabled(true);
    setStatus(openingMessage, false);
    request(method, typeValue.id, fields)
      .then(function (response) {
        if (typeValue !== currentType()) {
          presentationPending = false;
          setControlsDisabled(port === null);
          return;
        }
        if (response.outcome === "completed") {
          var completedMessage =
            method === "domain_records.present_delete"
              ? "Record removed. Refreshing this page…"
              : method === "domain_records.present_create"
                ? "Record created. Refreshing this page…"
                : "Changes saved. Refreshing this page…";
          setStatus(completedMessage, false);
          presentationPending = false;
          loadRecords(null, true, refreshButton);
          return;
        }
        var messages = {
          cancelled: "Operation cancelled.",
          conflict: "The record changed. Refresh before trying again.",
          unavailable: "This operation is currently unavailable.",
          outcome_unknown:
            "The operation outcome is unknown. Refresh exact state before deciding what to do.",
        };
        setStatus(messages[response.outcome] || "The operation did not complete.", true);
        presentationPending = false;
        setControlsDisabled(port === null);
        restoreKeyboardFocus(invokingControl);
      })
      .catch(function (error) {
        if (typeValue === currentType() && port !== null) {
          setStatus(error.message, true);
        }
        presentationPending = false;
        setControlsDisabled(port === null);
        restoreKeyboardFocus(invokingControl);
      });
  }

  function request(method, recordTypeId, fields) {
    if (!port || !mountNonce) {
      return Promise.reject(new Error("The Branespace bridge is unavailable."));
    }
    if (!recordType(recordTypeId)) {
      return Promise.reject(new Error("The ERP record type is unavailable."));
    }
    if (pending.size >= MAX_PENDING_REQUESTS) {
      return Promise.reject(new Error("Too many ERP requests are already in progress."));
    }
    var requestId = "erp-request-" + nextRequestNumber;
    nextRequestNumber += 1;
    var envelope = Object.assign(
      {
        protocol: PROTOCOL,
        kind: "request",
        mount_nonce: mountNonce,
        request_id: requestId,
        method: method,
        record_type_id: recordTypeId,
      },
      fields,
    );
    return new Promise(function (resolve, reject) {
      var timeoutMilliseconds =
        method === "domain_records.query"
          ? RECORD_REQUEST_TIMEOUT_MS
          : PRESENTATION_REQUEST_TIMEOUT_MS;
      var timeout = window.setTimeout(function () {
        pending.delete(requestId);
        reject(new Error("The ERP request timed out."));
      }, timeoutMilliseconds);
      pending.set(requestId, {
        method: method,
        recordTypeId: recordTypeId,
        resolve: resolve,
        reject: reject,
        timeout: timeout,
      });
      try {
        port.postMessage(envelope);
      } catch (_error) {
        window.clearTimeout(timeout);
        pending.delete(requestId);
        reject(new Error("The ERP request could not be sent."));
      }
    });
  }

  function recordType(recordTypeId) {
    return RECORD_TYPES.find(function (candidate) {
      return candidate.id === recordTypeId;
    });
  }

  function onPortMessage(event) {
    var message = event.data;
    if (
      !isObject(message) ||
      message.protocol !== PROTOCOL ||
      message.mount_nonce !== mountNonce ||
      typeof message.request_id !== "string" ||
      message.request_id.length === 0 ||
      message.request_id.length > 128
    ) {
      closeBridge("The host bridge message did not match this view.");
      return;
    }
    var active = pending.get(message.request_id);
    if (!active) {
      closeBridge("The host bridge returned an unknown request.");
      return;
    }
    window.clearTimeout(active.timeout);
    pending.delete(message.request_id);
    if (message.kind === "error") {
      if (
        !hasExactKeys(message, [
          "protocol",
          "kind",
          "mount_nonce",
          "request_id",
          "code",
          "message",
        ]) ||
        ERROR_CODES.indexOf(message.code) === -1 ||
        typeof message.message !== "string" ||
        message.message.length === 0 ||
        message.message.length > 1024
      ) {
        active.reject(new Error("The host bridge returned an invalid error."));
        closeBridge("The host bridge returned an invalid error.");
        return;
      }
      active.reject(new Error(message.message));
      return;
    }
    if (
      message.kind !== "response" ||
      message.method !== active.method ||
      typeof message.outcome !== "string"
    ) {
      active.reject(new Error("The host bridge returned an invalid response."));
      closeBridge("The host bridge returned an invalid response.");
      return;
    }
    if (active.method === "domain_records.query") {
      if (
        message.outcome !== "completed" ||
        !hasExactKeys(message, [
          "protocol",
          "kind",
          "mount_nonce",
          "request_id",
          "method",
          "outcome",
          "result",
        ])
      ) {
        active.reject(new Error("The host bridge returned an invalid record response."));
        closeBridge("The host bridge returned an invalid record response.");
        return;
      }
      try {
        active.resolve(parseQueryResult(message.result, active.recordTypeId));
      } catch (error) {
        active.reject(error);
        closeBridge("The host bridge returned invalid ERP data.");
      }
      return;
    }
    if (
      !hasExactKeys(message, [
        "protocol",
        "kind",
        "mount_nonce",
        "request_id",
        "method",
        "outcome",
      ]) ||
      ["completed", "cancelled", "conflict", "unavailable", "outcome_unknown"].indexOf(
        message.outcome,
      ) === -1
    ) {
      active.reject(new Error("The host bridge returned an invalid presentation response."));
      closeBridge("The host bridge returned an invalid presentation response.");
      return;
    }
    active.resolve({ outcome: message.outcome });
  }

  function closeBridge(message) {
    if (port) {
      port.close();
      port = null;
    }
    pending.forEach(function (active) {
      window.clearTimeout(active.timeout);
      active.reject(new Error("The Branespace bridge closed."));
    });
    pending.clear();
    setControlsDisabled(true);
    if (status) {
      setStatus(message, true);
    }
  }

  function onInitialize(event) {
    var message = event.data;
    if (
      port ||
      event.source !== window.parent ||
      event.ports.length !== 1 ||
      !isObject(message) ||
      !hasExactKeys(message, ["protocol", "kind", "mount_nonce", "view_type_id"]) ||
      message.protocol !== PROTOCOL ||
      message.kind !== "initialize" ||
      message.view_type_id !== VIEW_TYPE_ID ||
      typeof message.mount_nonce !== "string" ||
      message.mount_nonce.length === 0 ||
      message.mount_nonce.length > 256
    ) {
      return;
    }
    mountNonce = message.mount_nonce;
    port = event.ports[0];
    port.onmessage = onPortMessage;
    port.onmessageerror = function () {
      closeBridge("The host bridge could not decode a message.");
    };
    port.start();
    port.postMessage({
      protocol: PROTOCOL,
      kind: "ready",
      mount_nonce: mountNonce,
    });
    window.removeEventListener("message", onInitialize);
    bridgeReady = true;
    if (appReady) {
      startApplication();
    }
  }

  function parseQueryResult(value, expectedRecordTypeId) {
    if (
      !isObject(value) ||
      value.schema_version !== 1 ||
      value.declaring_plugin_id !== PLUGIN_ID ||
      value.record_type_id !== expectedRecordTypeId ||
      typeof value.declaration_digest !== "string" ||
      !SHA256_DIGEST.test(value.declaration_digest) ||
      !Number.isSafeInteger(value.corpus_revision) ||
      value.corpus_revision < 0 ||
      !Array.isArray(value.records) ||
      value.records.length > 50
    ) {
      throw new Error("The host returned an invalid ERP page.");
    }
    var allowed = [
      "schema_version",
      "declaring_plugin_id",
      "record_type_id",
      "declaration_digest",
      "corpus_revision",
      "records",
    ];
    if (Object.prototype.hasOwnProperty.call(value, "next_cursor")) {
      allowed.push("next_cursor");
      boundedText(value.next_cursor, "Next cursor", 512);
    }
    if (!hasExactKeys(value, allowed)) {
      throw new Error("The host returned an invalid ERP page.");
    }
    return {
      records: value.records.map(function (record) {
        return parseRecordSummary(record);
      }),
      next_cursor: value.next_cursor,
    };
  }

  function parseRecordSummary(value) {
    if (!isObject(value)) {
      throw new Error("The host returned an invalid ERP summary.");
    }
    var keys = [
      "record_id",
      "revision",
      "lifecycle_state",
      "label",
      "summary",
      "created_event_sequence",
      "created_at",
      "changed_event_sequence",
      "changed_at",
    ];
    if (!hasExactKeys(value, keys) || value.lifecycle_state !== "active") {
      throw new Error("The host returned an invalid ERP summary.");
    }
    boundedText(value.record_id, "Record identity", 255);
    boundedText(value.label, "Record label", 4096);
    boundedText(value.summary, "Record summary", 4096);
    boundedText(value.created_at, "Created time", 64);
    boundedText(value.changed_at, "Changed time", 64);
    if (
      !Number.isSafeInteger(value.revision) ||
      value.revision < 1 ||
      !Number.isSafeInteger(value.created_event_sequence) ||
      value.created_event_sequence < 1 ||
      !Number.isSafeInteger(value.changed_event_sequence) ||
      value.changed_event_sequence < value.created_event_sequence
    ) {
      throw new Error("The host returned an invalid ERP revision.");
    }
    return value;
  }

  function boundedText(value, label, maximum) {
    var limit = maximum === undefined ? MAX_STRING_LENGTH : maximum;
    if (typeof value !== "string" || value.length > limit) {
      throw new Error(label + " is invalid.");
    }
    return value;
  }

  function hasExactKeys(value, expected) {
    var keys = Object.keys(value).sort();
    var wanted = expected.slice().sort();
    return keys.length === wanted.length && keys.every(function (key, index) {
      return key === wanted[index];
    });
  }

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  window.addEventListener("message", onInitialize);
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", buildApp, { once: true });
  } else {
    buildApp();
  }
})();
