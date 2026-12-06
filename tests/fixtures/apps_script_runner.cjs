// Isolated Apps Script runtime for exercising the exact Code.gs with fictional inputs.
const fs = require("node:fs");
const vm = require("node:vm");
const crypto = require("node:crypto");
const path = require("node:path");
const input = JSON.parse(fs.readFileSync(0, "utf8"));
const properties = new Map([["ANCHOR_BRIDGE_KEY", input.key], ["ANCHOR_USER", "demo"]]);
const calls = [];
const context = {
  Utilities: {
    Charset: {UTF_8: "utf-8"}, DigestAlgorithm: {SHA_256: "sha256"},
    computeDigest: (_, text) => Array.from(crypto.createHash("sha256").update(text).digest()),
    computeHmacSha256Signature: (text, key) => Array.from(crypto.createHmac("sha256", key).update(text).digest())
  },
  ContentService: {MimeType: {JSON: "json"}, createTextOutput: text => ({setMimeType: () => JSON.parse(text)})},
  PropertiesService: {getScriptProperties: () => ({
    getProperty: k => properties.get(k), setProperty: (k, v) => properties.set(k, v)
  })},
  ScriptApp: {AuthMode: {FULL: "full"}, AuthorizationStatus: {NOT_REQUIRED: "ready"},
    getAuthorizationInfo: () => ({getAuthorizationStatus: () => input.denyPermission ? "required" : "ready"})},
  LockService: {getScriptLock: () => ({tryLock: () => true, releaseLock: () => {}})},
  MailApp: {sendEmail: message => {
    calls.push(message);
    if (input.interrupt) throw Error("Interrupted at provider");
  }},
  CalendarApp: {getDefaultCalendar: () => ({createEvent: (title, start, end, options) => {
    calls.push({title, start, end, options});
    return {getId: () => "fictional-event"};
  }})}
};
vm.createContext(context);
const source = fs.readFileSync(path.join(__dirname, "../../app/integrations/apps_script_bridge/Code.gs"), "utf8");
vm.runInContext(source, context);
const responses = input.requests.map(request =>
  context.doPost({postData: {contents: JSON.stringify(request)}}));
process.stdout.write(JSON.stringify({calls, responses}));
