import test from "node:test";
import assert from "node:assert/strict";
import {cardProgressLabel,draftKey,nextUnfinished,restoreForm,reviewSignature,transcriptRows,unchangedReview,readableTime,relativeQuestionDay} from "../lib/review-ui-state.ts";
import type {CardView} from "../lib/review-contracts.ts";
const card:CardView={id:"fictional-card",member:"fixture-member",component:"agent",language:"ur",split:"dev",source_sha256:"a".repeat(64),source:"Fixture only",english:"Fixture only",now:"2031-04-09T10:00:00+05:00",ledger:[],review_units:[],answer:{tool:"draft_email",approval_needed:false},review:{decision:"fix",reason:"arguments",language_checks:{}},status:"flagged"};
test("returning to a submitted card restores the actual answer and verdict without reopening submission",()=>{
  const state=restoreForm(card);assert.equal(state.tool,"draft_email");assert.equal(state.approval,false);assert.equal(state.decision,"fix");assert.equal(state.reason,"arguments");assert.equal(state.editing,false);
  assert.match(cardProgressLabel(card),/Submitted/);assert.equal(unchangedReview(card,{decision:"fix",reason:"arguments",language_checks:{}}),true);
});
test("draft selections survive navigation but cannot cross source versions, people or later server reviews",()=>{
  const fresh={...card,answer:null,review:null,status:"waiting" as const};const form={...restoreForm(fresh),tool:"add_task",approval:false,questionIndex:0};
  const draft={source_sha256:fresh.source_sha256,reviewSignature:reviewSignature(fresh),form};
  assert.equal(restoreForm(fresh,draft).tool,"add_task");assert.equal(restoreForm({...fresh,source_sha256:"b".repeat(64)},draft).tool,"");
  assert.equal(restoreForm(card,draft).decision,"fix");assert.notEqual(draftKey("person-a",card),draftKey("person-b",card));
});
test("next navigation skips saved and flagged submissions, then wraps to unfinished work",()=>{
  const cards=[card,{...card,id:"waiting",status:"waiting" as const,answer:null,review:null},{...card,id:"done",status:"accepted" as const}];
  assert.equal(nextUnfinished(cards,0),1);assert.equal(nextUnfinished(cards,2),1);assert.equal(nextUnfinished([card],0),-1);
});
test("folding repeated messages retains every original text, timestamp and chronological position",()=>{
  const history=[{id:"turn-a",role:"user",content:"Fictional repeated text",timestamp:"first"},{id:"turn-b",role:"assistant",content:"Fictional repeated text",timestamp:"second"},{id:"turn-c",role:"user",content:"Fictional repeated text",timestamp:"third"}];
  const rows=transcriptRows(history);assert.equal(rows.length,history.length);assert.equal(rows[0].repeatedFrom,null);assert.equal(rows[1].repeatedFrom,null);assert.equal(rows[2].repeatedFrom,1);assert.equal(rows[2].timestamp,"third");assert.equal(rows[2].content,history[2].content);
});
test("simple dates and same-day/next-day labels use Karachi calendar days, including an exact midnight boundary",()=>{
  const origin="2031-04-09T23:59:00+05:00";
  assert.equal(relativeQuestionDay("2031-04-09T23:59:59+05:00",origin),"Same day as this message");
  assert.equal(relativeQuestionDay("2031-04-10T00:00:00+05:00",origin),"Next day after this message");
  assert.equal(relativeQuestionDay("2031-04-11T00:00:00+05:00",origin),"2 days after this message");
  assert.ok(readableTime(origin).includes("9 Apr 2031"));
});
