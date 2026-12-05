export const SCOPES: Record<string, string> = {
  permanent: "Always / permanent", until_revoked: "Until the user cancels it", today: "Today only", tomorrow: "Tomorrow only",
  date: "One stated date / until a date", date_range: "A date range", relative_days: "For a number of days",
  weekday: "A named weekday", conditional: "Only when a condition holds",
};
export const TOOLS: Record<string, string> = {
  set_reminder: "Set a reminder", add_task: "Add a task", draft_email: "Prepare an email draft", reply: "Reply / ask for details",
};
export const REASONS: Record<string, string> = {
  label: "Instruction or action label is wrong", time: "Time limit is wrong or unclear", target: "Wrong person, address or value",
  arguments: "Tool or its details are wrong", approval: "Approval / permission answer is wrong", translation: "Translation changes the meaning",
  negation: "Do / do not meaning is wrong", wording: "Language wording needs a rewrite", unclear: "The example is unclear", unsure: "I am not sure",
};
export const LANGUAGE_CHECKS: Record<string, string> = {
  meaning_equivalent: "Meaning matches the English version", negation_correct: "Do / do not wording is correct",
  time_limit_correct: "Time limits match", value_correct: "Names, numbers and values match",
};
export type JsonObject = Record<string, unknown>;
export type ReviewCase = {
  id: string; member: string; component: "extraction" | "agent" | "memory"; language: "en" | "ur" | "ru"; split: string;
  source_sha256: string; source: string; english: string; now: string; ledger: JsonObject[];
  gold: JsonObject; resolved_gold: Record<string, string | null> | null; review_units: string[];
  prior_answer_hashes?: string[]; review_note?: string;
  history?: {id:string;role:string;content:string;timestamp:string}[];
  probes?: {id:string;question:string;timestamp:string;english_question?:string;
    facts?:{id:string;content:string;english:string;timestamp:string}[];
    options:{id:string;text:string;english_text?:string}[]}[];
};
export type Batch = { round_id: string; members: Record<string, { name: string; short_name: string }>; cases: ReviewCase[]; scope: string };
export type EventRow = { event_id: string; round_id: string; member_id: string; case_id: string; source_sha256: string;
  phase: "answer" | "review"; payload_json: string; created_at: string };
export type CardView = Omit<ReviewCase, "gold" | "resolved_gold"> & { gold?: JsonObject; resolved_gold?: ReviewCase["resolved_gold"];
  answer: JsonObject | null; review: JsonObject | null; answer_from_earlier_key?: boolean; status: "waiting" | "accepted" | "flagged" };
export type ReviewState = { round_id: string; member_id: string; person: { name: string; short_name: string };
  cards: CardView[]; events: EventRow[]; total: number; saved: number; accepted: number; flagged: number; scope: string };
