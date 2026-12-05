CREATE TABLE `review_events` (
	`event_id` text PRIMARY KEY NOT NULL,
	`round_id` text NOT NULL,
	`member_id` text NOT NULL,
	`case_id` text NOT NULL,
	`source_sha256` text NOT NULL,
	`phase` text NOT NULL,
	`payload_json` text NOT NULL,
	`created_at` text NOT NULL
);
--> statement-breakpoint
CREATE INDEX `review_events_member_round` ON `review_events` (`member_id`,`round_id`,`created_at`);--> statement-breakpoint
CREATE UNIQUE INDEX `review_events_first_answer` ON `review_events` (`round_id`,`member_id`,`case_id`,`source_sha256`) WHERE "review_events"."phase" = 'answer';