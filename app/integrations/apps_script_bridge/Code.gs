// Standalone Anchor project. The owner's signing key lives in Script Properties.
function hex_(bytes) {
  return bytes.map(value => ("0" + (value & 255).toString(16)).slice(-2)).join("");
}

function sign_(key, kind, body) {
  return hex_(Utilities.computeHmacSha256Signature("anchor-v1/" + kind + "\n" + body,
    key, Utilities.Charset.UTF_8));
}

function matches_(expected, supplied) {
  if (typeof supplied !== "string" || !/^[0-9a-f]{64}$/.test(supplied)) return false;
  let different = 0;
  for (let i = 0; i < expected.length; i++) {
    different |= expected.charCodeAt(i) ^ supplied.charCodeAt(i);
  }
  return different === 0;
}

function output_(value) {
  return ContentService.createTextOutput(JSON.stringify(value)).setMimeType(ContentService.MimeType.JSON);
}

function signedResult_(key, requestMac, result) {
  const body = JSON.stringify({request_mac: requestMac, result});
  return output_({body, mac: sign_(key, "response", body)});
}

function fields_(object, names) {
  return object !== null && typeof object === "object" && !Array.isArray(object) &&
    Object.keys(object).sort().join(",") === names.slice().sort().join(",");
}

function text_(value, max, allowEmpty) {
  return typeof value === "string" && value.length <= max && (allowEmpty || value.trim().length > 0);
}

function validAction_(action, p) {
  if (action === "send_email") {
    const recipients = list => Array.isArray(list) && list.every(value => typeof value === "string" &&
      /^[^\s,;@<>]+@[^\s,;@<>]+\.[^\s,;@<>]+$/u.test(value));
    return fields_(p, ["to", "cc", "subject", "body"]) && recipients(p.to) && p.to.length > 0 &&
      recipients(p.cc) && text_(p.subject, 300, false) && !/[\r\n]/.test(p.subject) && text_(p.body, 12000, false);
  }
  if (action === "create_event" && fields_(p, ["summary", "description", "start_at", "end_at"])) {
    const aware = value => typeof value === "string" && /T.*(?:Z|[+-]\d\d:\d\d)$/.test(value);
    return text_(p.summary, 300, false) && text_(p.description, 12000, true) &&
      aware(p.start_at) && aware(p.end_at) && Date.parse(p.start_at) > Date.now() &&
      Date.parse(p.end_at) > Date.parse(p.start_at);
  }
  return false;
}

function runAction_(request) {
  const p = request.payload;
  if (request.action === "send_email") {
    const message = {to: p.to.join(","), subject: p.subject, body: p.body};
    if (p.cc.length) message.cc = p.cc.join(",");
    MailApp.sendEmail(message);
    return {status: "accepted_by_mailapp"};
  }
  const event = CalendarApp.getDefaultCalendar().createEvent(p.summary, new Date(p.start_at),
    new Date(p.end_at), {description: p.description, sendInvites: false});
  return {status: "created", event_id: event.getId()};
}

function process_(request, properties) {
  if (!fields_(request, ["reference", "user", "timestamp", "action", "payload"]) ||
      !/^anchor[a-f0-9]{32}$/.test(request.reference) ||
      request.user !== properties.getProperty("ANCHOR_USER") ||
      !Number.isSafeInteger(request.timestamp) ||
      Math.abs(Math.floor(Date.now() / 1000) - request.timestamp) > 180) return {status: "rejected"};

  const authorized = ScriptApp.getAuthorizationInfo(ScriptApp.AuthMode.FULL).getAuthorizationStatus() ===
    ScriptApp.AuthorizationStatus.NOT_REQUIRED;
  if (!authorized) return {status: "rejected"};
  if (request.action === "check") {
    return {status: fields_(request.payload, []) ? "authorized" : "rejected"};
  }
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return {status: "unknown"};
  try {
    const recordKey = "action:" + request.reference;
    const digest = hex_(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256,
      JSON.stringify([request.action, request.payload]), Utilities.Charset.UTF_8));
    const stored = properties.getProperty(recordKey);
    if (stored) {
      const previous = JSON.parse(stored);
      return previous.digest === digest ? previous.result : {status: "unknown"};
    }
    if (!validAction_(request.action, request.payload)) return {status: "rejected"};
    // A crash after Google writes must never cause a duplicate on replay.
    properties.setProperty(recordKey, JSON.stringify({digest, result: {status: "unknown"}}));
    const result = runAction_(request);
    properties.setProperty(recordKey, JSON.stringify({digest, result}));
    return result;
  } finally {
    lock.releaseLock();
  }
}

function doPost(e) {
  let key, packet;
  try {
    const raw = e.postData.contents;
    if (raw.length > 200000) return output_({error: "invalid request"});
    packet = JSON.parse(raw);
    const properties = PropertiesService.getScriptProperties();
    key = properties.getProperty("ANCHOR_BRIDGE_KEY");
    if (!key || !/^[a-f0-9]{64}$/.test(key) || !fields_(packet, ["body", "mac"]) ||
        typeof packet.body !== "string" || !matches_(sign_(key, "request", packet.body), packet.mac)) {
      return output_({error: "invalid request"});
    }
    try {
      return signedResult_(key, packet.mac, process_(JSON.parse(packet.body), properties));
    } catch (_) {
      return signedResult_(key, packet.mac, {status: "unknown"});
    }
  } catch (_) {
    return output_({error: "invalid request"});
  }
}
