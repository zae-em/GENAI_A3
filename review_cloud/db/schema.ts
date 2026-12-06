import { sql } from "drizzle-orm";
import { index, sqliteTable, text, uniqueIndex } from "drizzle-orm/sqlite-core";

export const reviewEvents = sqliteTable("review_events", {
  eventId: text("event_id").primaryKey(),
  roundId: text("round_id").notNull(),
  memberId: text("member_id").notNull(),
  caseId: text("case_id").notNull(),
  sourceSha: text("source_sha256").notNull(),
  phase: text("phase").notNull(),
  payload: text("payload_json").notNull(),
  createdAt: text("created_at").notNull(),
}, (table) => [
  index("review_events_member_round").on(table.memberId, table.roundId, table.createdAt),
  uniqueIndex("review_events_first_answer").on(table.roundId, table.memberId, table.caseId, table.sourceSha)
    .where(sql`${table.phase} = 'answer'`),
  uniqueIndex("review_events_final_phase_once").on(table.roundId, table.memberId, table.caseId, table.sourceSha, table.phase)
    .where(sql`${table.roundId} = 'a4-final-closeout-02'`),
]);
