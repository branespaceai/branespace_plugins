(function () {
  "use strict";

  var PROTOCOL = "branespace.sandbox_view.bridge.v1";
  var PLUGIN_ID = "ai.branespace.crm.simple";
  var VIEW_TYPE_ID = "crm.simple.workspace.view.v2";
  var RECORD_REQUEST_TIMEOUT_MS = 30000;
  var PRESENTATION_REQUEST_TIMEOUT_MS = 31 * 60 * 1000;
  var MAX_PENDING_REQUESTS = 16;
  var MAX_STRING_LENGTH = 32768;
  var MAX_DOCUMENT_NODES = 512;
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
      id: "crm.account.v1",
      singular: "account",
      plural: "Accounts",
      empty: "No active accounts yet.",
    }),
    Object.freeze({
      id: "crm.contact.v2",
      singular: "contact",
      plural: "Contacts",
      empty: "No active contacts yet.",
    }),
    Object.freeze({
      id: "crm.contact_account_relationship.v1",
      singular: "relationship",
      plural: "Relationships",
      empty: "No active relationships yet.",
    }),
    Object.freeze({
      id: "crm.opportunity.v1",
      singular: "opportunity",
      plural: "Opportunities",
      empty: "No active opportunities yet.",
    }),
    Object.freeze({
      id: "crm.activity.v1",
      singular: "activity",
      plural: "Activities",
      empty: "No active activities yet.",
    }),
  ]);

  var port = null;
  var mountNonce = null;
  var nextRequestNumber = 1;
  var pending = new Map();
  var currentTypeIndex = 0;
  var records = [];
  var selectedRecord = null;
  var currentCursor = null;
  var nextCursor = null;
  var previousCursors = [];
  var appReady = false;
  var bridgeReady = false;

  var app;
  var nav;
  var list;
  var listStatus;
  var detail;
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
    app = element("main", "crm-app");
    app.setAttribute("aria-label", "Simple CRM workspace");

    var toolbar = element("header", "crm-toolbar");
    var titleGroup = element("div", "crm-title-group");
    titleGroup.appendChild(element("h1", "crm-heading", "Simple CRM"));
    titleGroup.appendChild(
      element("p", "crm-subheading", "Accounts, people, pipeline, and activity"),
    );
    toolbar.appendChild(titleGroup);

    var toolbarActions = element("div", "crm-toolbar-actions");
    createButton = button("Create account", "crm-primary", function () {
      presentOperation("domain_records.present_create");
    });
    refreshButton = button("Refresh", "", function () {
      loadRecords(currentCursor, false);
    });
    toolbarActions.appendChild(createButton);
    toolbarActions.appendChild(refreshButton);
    toolbar.appendChild(toolbarActions);

    nav = element("nav", "crm-type-nav");
    nav.setAttribute("aria-label", "CRM record types");
    RECORD_TYPES.forEach(function (typeValue, index) {
      var navButton = button(typeValue.plural, "crm-type-button", function () {
        switchType(index);
      });
      navButton.setAttribute("aria-pressed", index === currentTypeIndex ? "true" : "false");
      navButtons.push(navButton);
      nav.appendChild(navButton);
    });

    var body = element("div", "crm-body");
    var listPanel = element("section", "crm-list-panel");
    listPanel.setAttribute("aria-label", "CRM records");
    listStatus = element("p", "crm-status", "Connecting to Branespace…");
    listStatus.setAttribute("role", "status");
    list = element("ul", "crm-list");
    var pagination = element("div", "crm-toolbar-actions");
    previousButton = button("Previous", "", function () {
      if (!previousCursors.length) {
        return;
      }
      loadRecords(previousCursors.pop(), false);
    });
    nextButton = button("Next", "", function () {
      if (!nextCursor) {
        return;
      }
      previousCursors.push(currentCursor);
      loadRecords(nextCursor, false);
    });
    pagination.appendChild(previousButton);
    pagination.appendChild(nextButton);
    listPanel.appendChild(listStatus);
    listPanel.appendChild(list);
    listPanel.appendChild(pagination);

    detail = element("section", "crm-detail-panel");
    detail.setAttribute("aria-label", "CRM record details");
    renderEmptyDetail("Select an account to review its current record.");
    body.appendChild(listPanel);
    body.appendChild(detail);

    status = element("p", "crm-status crm-global-status", "Waiting for the secure host bridge.");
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
    selectedRecord = null;
    currentCursor = null;
    nextCursor = null;
    previousCursors = [];
    navButtons.forEach(function (node, itemIndex) {
      node.setAttribute("aria-pressed", itemIndex === index ? "true" : "false");
    });
    createButton.textContent = "Create " + currentType().singular;
    renderEmptyDetail(
      "Select a " + currentType().singular + " to review its current record.",
    );
    loadRecords(null, true);
  }

  function setControlsDisabled(disabled) {
    [createButton, refreshButton, previousButton, nextButton].concat(navButtons)
      .forEach(function (node) {
        if (node) {
          node.disabled = disabled;
        }
      });
    if (!disabled) {
      previousButton.disabled = previousCursors.length === 0;
      nextButton.disabled = !nextCursor;
    }
  }

  function setStatus(message, isError) {
    status.textContent = boundedText(message, "Status message");
    status.className = isError
      ? "crm-error crm-global-status"
      : "crm-status crm-global-status";
  }

  function startApplication() {
    if (!appReady || !bridgeReady) {
      return;
    }
    setControlsDisabled(false);
    setStatus("Connected through the bounded Branespace record bridge.", false);
    loadRecords(null, true);
  }

  function loadRecords(cursor, resetHistory) {
    var typeValue = currentType();
    listStatus.textContent = "Loading " + typeValue.plural.toLowerCase() + "…";
    setControlsDisabled(true);
    var fields = { limit: 50 };
    if (cursor) {
      fields.cursor = cursor;
    }
    request("domain_records.query", typeValue.id, fields)
      .then(function (result) {
        if (typeValue !== currentType()) {
          return;
        }
        var page = result;
        records = page.records;
        currentCursor = cursor || null;
        nextCursor = page.next_cursor || null;
        if (resetHistory) {
          previousCursors = [];
        }
        renderList();
        setStatus(
          "Showing " + records.length + " active " + typeValue.singular + " records.",
          false,
        );
      })
      .catch(function (error) {
        if (typeValue !== currentType()) {
          return;
        }
        listStatus.textContent = typeValue.plural + " are unavailable.";
        setStatus(error.message, true);
      })
      .finally(function () {
        if (typeValue === currentType()) {
          setControlsDisabled(port === null);
        }
      });
  }

  function renderList() {
    var typeValue = currentType();
    list.textContent = "";
    listStatus.textContent = records.length
      ? records.length + " " + typeValue.plural.toLowerCase()
      : typeValue.empty;
    records.forEach(function (record) {
      var item = element("li", "");
      var recordButton = button("", "crm-record-button", function () {
        loadRecord(record.record_id);
      });
      recordButton.setAttribute(
        "aria-current",
        selectedRecord && selectedRecord.record.record_id === record.record_id
          ? "true"
          : "false",
      );
      recordButton.appendChild(element("span", "crm-record-title", record.label));
      if (record.summary) {
        recordButton.appendChild(element("span", "crm-record-summary", record.summary));
      }
      item.appendChild(recordButton);
      list.appendChild(item);
    });
    previousButton.disabled = previousCursors.length === 0;
    nextButton.disabled = !nextCursor;
  }

  function loadRecord(recordId) {
    var typeValue = currentType();
    renderEmptyDetail("Loading " + typeValue.singular + "…");
    request("domain_records.read", typeValue.id, { record_id: recordId })
      .then(function (result) {
        if (typeValue !== currentType()) {
          return;
        }
        var parsed = result;
        if (parsed.record.record_id !== recordId) {
          throw new Error("The host returned a different CRM record.");
        }
        selectedRecord = parsed;
        renderList();
        renderDetail();
      })
      .catch(function (error) {
        if (typeValue !== currentType()) {
          return;
        }
        selectedRecord = null;
        renderEmptyDetail("This " + typeValue.singular + " is unavailable.", true);
        setStatus(error.message, true);
      });
  }

  function renderEmptyDetail(message, isError) {
    detail.textContent = "";
    detail.appendChild(element("div", isError ? "crm-error" : "crm-empty", message));
  }

  function renderDetail() {
    detail.textContent = "";
    if (!selectedRecord) {
      renderEmptyDetail(
        "Select a " + currentType().singular + " to review its current record.",
      );
      return;
    }
    var record = selectedRecord.record;
    var documentValue = selectedRecord.document;
    var card = element("article", "crm-detail-card");
    var eyebrow = element("p", "crm-eyebrow", currentType().singular);
    card.appendChild(eyebrow);
    card.appendChild(element("h2", "crm-detail-title", record.label));
    if (record.summary) {
      card.appendChild(element("p", "crm-muted", record.summary));
    }
    var fields = element("dl", "crm-fields");
    Object.keys(documentValue).sort().forEach(function (name) {
      var fieldNode = element("div", "crm-field");
      fieldNode.appendChild(element("dt", "", humanize(name)));
      fieldNode.appendChild(element("dd", "", displayValue(documentValue[name])));
      fields.appendChild(fieldNode);
    });
    card.appendChild(fields);
    card.appendChild(
      element(
        "p",
        "crm-muted",
        "Revision " + record.revision + " · changed " + record.changed_at,
      ),
    );
    var actions = element("div", "crm-detail-actions");
    actions.appendChild(
      button("Edit in trusted form", "crm-primary", function () {
        presentOperation("domain_records.present_update", record.record_id);
      }),
    );
    actions.appendChild(
      button("Remove using trusted confirmation", "crm-danger", function () {
        presentOperation("domain_records.present_delete", record.record_id);
      }),
    );
    card.appendChild(actions);
    detail.appendChild(card);
  }

  function humanize(value) {
    return value.replaceAll("_", " ").replace(/^./, function (first) {
      return first.toUpperCase();
    });
  }

  function displayValue(value) {
    if (Array.isArray(value)) {
      return value.length ? value.join(", ") : "Not set";
    }
    if (typeof value === "string" && value) {
      return value;
    }
    if (typeof value === "number" && Number.isSafeInteger(value)) {
      return String(value);
    }
    if (typeof value === "boolean") {
      return value ? "Yes" : "No";
    }
    return "Not set";
  }

  function presentOperation(method, recordId) {
    var typeValue = currentType();
    var fields = {};
    if (recordId) {
      fields.record_id = recordId;
    }
    setStatus("Opening a trusted Branespace form…", false);
    request(method, typeValue.id, fields)
      .then(function (response) {
        if (typeValue !== currentType()) {
          return;
        }
        if (response.outcome === "completed") {
          setStatus("The trusted operation completed. Refreshing current records…", false);
          selectedRecord = null;
          renderEmptyDetail(
            "Select a " + typeValue.singular + " to review its current record.",
          );
          loadRecords(currentCursor, false);
          return;
        }
        var messages = {
          cancelled: "The trusted operation was cancelled.",
          conflict: "The record changed. Refresh before trying again.",
          unavailable: "The trusted operation is currently unavailable.",
          outcome_unknown:
            "The operation outcome is unknown. Refresh exact state before deciding what to do.",
        };
        setStatus(messages[response.outcome] || "The trusted operation did not complete.", true);
      })
      .catch(function (error) {
        if (typeValue === currentType()) {
          setStatus(error.message, true);
        }
      });
  }

  function request(method, recordTypeId, fields) {
    if (!port || !mountNonce) {
      return Promise.reject(new Error("The secure host bridge is unavailable."));
    }
    if (!recordType(recordTypeId)) {
      return Promise.reject(new Error("The CRM record type is unavailable."));
    }
    if (pending.size >= MAX_PENDING_REQUESTS) {
      return Promise.reject(new Error("Too many CRM requests are already in progress."));
    }
    var requestId = "crm-request-" + nextRequestNumber;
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
        method === "domain_records.query" || method === "domain_records.read"
          ? RECORD_REQUEST_TIMEOUT_MS
          : PRESENTATION_REQUEST_TIMEOUT_MS;
      var timeout = window.setTimeout(function () {
        pending.delete(requestId);
        reject(new Error("The CRM request timed out."));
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
        reject(new Error("The CRM request could not be sent."));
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
    if (active.method === "domain_records.query" || active.method === "domain_records.read") {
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
        active.resolve(
          active.method === "domain_records.query"
            ? parseQueryResult(message.result, active.recordTypeId)
            : parseReadResult(message.result, active.recordTypeId),
        );
      } catch (error) {
        active.reject(error);
        closeBridge("The host bridge returned invalid CRM data.");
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
      active.reject(new Error("The secure host bridge closed."));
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
      throw new Error("The host returned an invalid CRM page.");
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
      throw new Error("The host returned an invalid CRM page.");
    }
    return {
      records: value.records.map(function (record) {
        return parseRecordSummary(record, false);
      }),
      next_cursor: value.next_cursor,
    };
  }

  function parseReadResult(value, expectedRecordTypeId) {
    if (
      !isObject(value) ||
      !hasExactKeys(value, ["schema_version", "record", "document", "corpus_revision"]) ||
      value.schema_version !== 1 ||
      !Number.isSafeInteger(value.corpus_revision) ||
      value.corpus_revision < 0 ||
      !isObject(value.document)
    ) {
      throw new Error("The host returned an invalid CRM record.");
    }
    var record = parseRecordSummary(value.record, true);
    if (
      record.record_type_id !== expectedRecordTypeId ||
      record.declaring_plugin_id !== PLUGIN_ID
    ) {
      throw new Error("The host returned a record from another CRM type.");
    }
    return {
      record: record,
      document: parseDocument(value.document),
    };
  }

  function parseRecordSummary(value, extended) {
    if (!isObject(value)) {
      throw new Error("The host returned an invalid CRM summary.");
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
    if (extended) {
      keys.push("declaring_plugin_id", "record_type_id", "declaration_digest");
    }
    if (!hasExactKeys(value, keys) || value.lifecycle_state !== "active") {
      throw new Error("The host returned an invalid CRM summary.");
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
      throw new Error("The host returned an invalid CRM revision.");
    }
    if (
      extended &&
      (typeof value.declaration_digest !== "string" ||
        !SHA256_DIGEST.test(value.declaration_digest))
    ) {
      throw new Error("The host returned an invalid declaration digest.");
    }
    return value;
  }

  function parseDocument(value) {
    var budget = { nodes: 0 };
    validateJsonValue(value, 0, budget);
    return value;
  }

  function validateJsonValue(value, depth, budget) {
    budget.nodes += 1;
    if (budget.nodes > MAX_DOCUMENT_NODES || depth > 8) {
      throw new Error("The host returned an excessive CRM document.");
    }
    if (
      value === null ||
      typeof value === "boolean" ||
      (typeof value === "number" && Number.isSafeInteger(value))
    ) {
      return;
    }
    if (typeof value === "string") {
      boundedText(value, "CRM field", MAX_STRING_LENGTH);
      return;
    }
    if (Array.isArray(value)) {
      if (value.length > 64) {
        throw new Error("The host returned an excessive CRM list.");
      }
      value.forEach(function (item) {
        validateJsonValue(item, depth + 1, budget);
      });
      return;
    }
    if (isObject(value)) {
      var keys = Object.keys(value);
      if (keys.length > 64) {
        throw new Error("The host returned an excessive CRM object.");
      }
      keys.forEach(function (key) {
        boundedText(key, "CRM field name", 128);
        validateJsonValue(value[key], depth + 1, budget);
      });
      return;
    }
    throw new Error("The host returned an invalid CRM field.");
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
