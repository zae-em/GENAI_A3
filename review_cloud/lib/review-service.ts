import { LANGUAGE_CHECKS, REASONS, SCOPES, TOOLS } from "./review-contracts.ts";
import type { Batch, EventRow, JsonObject, ReviewCase, ReviewState } from "./review-contracts.ts";

export interface D1Like {
  prepare(sql: string): { bind(...values: unknown[]): { all<T>(): Promise<{ results: T[] }>;
    first<T>(): Promise<T | null>; run(): Promise<unknown> } };
}
export class ReviewError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}
export async function sha256(value: string) {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
}
export async function authenticate(request: Request, hashes: string | undefined, batch: Batch): Promise<string> {
  if (!hashes) throw new ReviewError(503, "Review access is not configured yet.");
  const token = request.headers.get("Authorization")?.match(/^Bearer (.+)$/)?.[1];
  if (!token || token.length < 8) throw new ReviewError(401, "Open your personal review link.");
  const digest = await sha256(token);
  const configured = JSON.parse(hashes) as Record<string, string>;
  const member = Object.keys(batch.members).find(id => configured[id] === digest);
  if (!member) throw new ReviewError(401, "This private link is not valid.");
  const expected = new URL(request.url).searchParams.get("member");
  if (expected && expected !== member) throw new ReviewError(403, "Use the link assigned to your own name.");
  return member;
}
function object(value: unknown): JsonObject {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new ReviewError(400, "Choose the required options.");
  return value as JsonObject;
}
function only(value: JsonObject, keys: string[]) {
  if (Object.keys(value).some(key => !keys.includes(key))) throw new ReviewError(400, "Unexpected response field.");
}
function validated(phase: "answer" | "review", input: unknown, item: ReviewCase): JsonObject {
  const value = object(input);
  if (phase === "answer") {
    if (item.component === "memory") {
      only(value, ["probe_answers"]);
      const answers = object(value.probe_answers);
      const probes = item.probes ?? [];
      if (!probes.length || Object.keys(answers).length !== probes.length ||
          probes.some(probe => !probe.options.some(option => option.id === answers[probe.id])))
        throw new ReviewError(400, "Choose an answer for every memory question.");
      return { probe_answers: answers };
    }
    if (item.component === "extraction") {
      only(value, ["is_instruction", "scope_type"]);
      if (typeof value.is_instruction !== "boolean" || typeof value.scope_type !== "string" || !(value.scope_type in SCOPES))
        throw new ReviewError(400, "Choose the message type and time scope.");
      if (!value.is_instruction && value.scope_type !== "until_revoked") throw new ReviewError(400, "A non-rule has no time scope.");
      return { is_instruction: value.is_instruction, scope_type: value.scope_type };
    }
    only(value, ["tool", "approval_needed"]);
    if (typeof value.tool !== "string" || !(value.tool in TOOLS) || typeof value.approval_needed !== "boolean")
      throw new ReviewError(400, "Choose the action and approval answer.");
    return { tool: value.tool, approval_needed: value.approval_needed };
  }
  only(value, ["decision", "reason", "checked", "language_checks"]);
  if (!["accept", "fix", "unsure"].includes(String(value.decision)) || value.checked !== true)
    throw new ReviewError(400, "Read the example and confirm your own review.");
  const checks = object(value.language_checks ?? {});
  only(checks, [...Object.keys(LANGUAGE_CHECKS), "natural_wording"]);
  if (value.decision === "accept" && item.language !== "en" &&
      (!Object.keys(LANGUAGE_CHECKS).every(key => checks[key] === true) || typeof checks.natural_wording !== "number" || ![1, 2, 3].includes(checks.natural_wording)))
    throw new ReviewError(400, "Complete the language checks and wording choice.");
  if (value.decision !== "accept" && (typeof value.reason !== "string" || !(value.reason in REASONS)))
    throw new ReviewError(400, "Choose what needs attention.");
  return { decision: value.decision, reason: value.decision === "accept" ? "checked" : value.reason,
    checked: true, language_checks: checks };
}
export async function readEvents(db: D1Like, batch: Batch, member: string): Promise<EventRow[]> {
  return (await db.prepare("SELECT * FROM review_events WHERE round_id = ? AND member_id = ? ORDER BY rowid")
    .bind(batch.round_id, member).all<EventRow>()).results;
}
export async function getState(db: D1Like, batch: Batch, member: string): Promise<ReviewState> {
  const events = await readEvents(db, batch, member);
  const cards = batch.cases.filter(item => item.member === member).map(item => {
    const relevant = events.filter(row => row.case_id === item.id && row.source_sha256 === item.source_sha256);
    const answer = events.find(row => row.case_id === item.id && row.phase === "answer" &&
      (row.source_sha256 === item.source_sha256 || (item.prior_answer_hashes ?? []).includes(row.source_sha256)));
    const reviews = relevant.filter(row => row.phase === "review");
    const review = reviews.length ? JSON.parse(reviews[reviews.length-1].payload_json) as JsonObject : null;
    const { gold, resolved_gold, ...source } = item;
    return { ...source, ...(answer ? { gold, resolved_gold } : {}),
      answer: answer ? JSON.parse(answer.payload_json) as JsonObject : null, review,
      answer_from_earlier_key: !!answer && answer.source_sha256 !== item.source_sha256,
      status: (review ? review.decision === "accept" ? "accepted" : "flagged" : "waiting") as "accepted" | "flagged" | "waiting" };
  });
  const accepted = cards.filter(card => card.status === "accepted").length;
  const flagged = cards.filter(card => card.status === "flagged").length;
  return { round_id: batch.round_id, member_id: member, person: batch.members[member], cards, events,
    total: cards.length, saved: accepted+flagged, accepted, flagged, scope: batch.scope };
}
export async function submit(db: D1Like, batch: Batch, member: string, raw: unknown): Promise<void> {
  const input = object(raw);
  only(input, ["event_id", "case_id", "source_sha256", "phase", "data", "confirmed_self", "checked_source", "review_context_mode"]);
  if (input.confirmed_self !== true || input.checked_source !== true)
    throw new ReviewError(400, "Confirm your own identity and read this example before saving.");
  if (typeof input.event_id !== "string" || !/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(input.event_id))
    throw new ReviewError(400, "Invalid save identifier. Reload this card.");
  const item = batch.cases.find(candidate => candidate.id === input.case_id && candidate.member === member);
  if (!item) throw new ReviewError(403, "This example is not assigned to you.");
  if (input.source_sha256 !== item.source_sha256) throw new ReviewError(409, "This example changed. Reload and check the current version.");
  if (input.phase !== "answer" && input.phase !== "review") throw new ReviewError(400, "Invalid review step.");
  if(input.review_context_mode!==undefined&&!['full_source','exact_source_excerpts'].includes(String(input.review_context_mode)))
    throw new ReviewError(400, "Unknown review context mode.");
  if(input.review_context_mode==='exact_source_excerpts'&&(item.component!=="memory"||!item.probes?.every(probe=>probe.facts?.length)))
    throw new ReviewError(400, "Short source context is unavailable for this card.");
  const payload = JSON.stringify({ ...validated(input.phase, input.data, item), confirmed_self: true, checked_source: true,
    ...(input.review_context_mode?{review_context_mode:input.review_context_mode}:{}) });
  const duplicate = await db.prepare("SELECT * FROM review_events WHERE event_id = ?").bind(input.event_id).first<EventRow>();
  if (duplicate) {
    if (duplicate.member_id !== member || duplicate.case_id !== item.id || duplicate.phase !== input.phase || duplicate.payload_json !== payload)
      throw new ReviewError(409, "This save identifier was already used for a different response.");
    return;
  }
  const original = (await readEvents(db, batch, member)).find(row => row.case_id === item.id && row.phase === "answer" &&
    (row.source_sha256 === item.source_sha256 || (item.prior_answer_hashes ?? []).includes(row.source_sha256)));
  if (input.phase === "answer" && original) throw new ReviewError(409, "Your original answer is already saved. Reload to review the proposed key.");
  if (input.phase === "review" && JSON.parse(payload).decision === "accept" && !original)
    throw new ReviewError(409, "Save your own answer before accepting the proposed key.");
  await db.prepare("INSERT INTO review_events (event_id, round_id, member_id, case_id, source_sha256, phase, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING")
    .bind(input.event_id, batch.round_id, member, item.id, item.source_sha256, input.phase, payload, new Date().toISOString()).run();
  const saved = await db.prepare("SELECT event_id FROM review_events WHERE event_id = ?").bind(input.event_id).first<{event_id:string}>();
  if (!saved) throw new ReviewError(409, "Another response was just saved. Reload this example.");
}
