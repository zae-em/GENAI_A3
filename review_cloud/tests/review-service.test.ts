// Isolated fictional cases and temporary SQLite only. No real human reviews are submitted.
import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { readFileSync, readdirSync } from "node:fs";
import { authenticate, getState, ReviewError, sha256, submit } from "../lib/review-service.ts";
import type { D1Like } from "../lib/review-service.ts";
import type { Batch } from "../lib/review-contracts.ts";

const batch: Batch = {
  round_id:"fixture-round",scope:"Test fixtures only",members:{musa:{name:"Fixture Musa",short_name:"Musa"},abdullah:{name:"Fixture Abdullah",short_name:"Abdullah"}},
  cases:[{id:"fixture-en",member:"musa",component:"extraction",language:"en",split:"dev",source_sha256:"a".repeat(64),source:"Fictional rule",english:"Fictional rule",now:"2026-12-04T10:00:00+05:00",ledger:[],gold:{is_instruction:true,scope_type:"today",value:"PROPOSED-KEY-SENTINEL"},resolved_gold:null,review_units:["fixture-en"]},
    {id:"fixture-ur",member:"abdullah",component:"agent",language:"ur",split:"dev",source_sha256:"b".repeat(64),source:"Fictional language fixture",english:"Fictional language fixture",now:"2026-12-04T10:00:00+05:00",ledger:[],gold:{tool:"add_task",approval_needed:false,allowed:true,arguments:{}},resolved_gold:null,review_units:["fixture-ur"]}],
};
function database(): D1Like {
  const sqlite=new DatabaseSync(":memory:");
  for(const file of readdirSync(new URL("../drizzle/",import.meta.url)).filter(name=>name.endsWith(".sql")))sqlite.exec(readFileSync(new URL(`../drizzle/${file}`,import.meta.url),"utf8"));
  return {prepare(sql:string){const statement=sqlite.prepare(sql);return {bind(...raw:unknown[]){const values=raw as (string|number|null)[];return {
    async all<T>(){return {results:statement.all(...values) as T[]};},async first<T>(){return (statement.get(...values)??null) as T|null;},async run(){return statement.run(...values);},
  };}};}};
}
function body(id="fixture-en",phase="answer",data:Record<string,unknown>={is_instruction:true,scope_type:"today"}) {
  return {event_id:crypto.randomUUID(),case_id:id,source_sha256:id==="fixture-en"?"a".repeat(64):"b".repeat(64),phase,data,confirmed_self:true,checked_source:true};
}
const rejects=(promise:Promise<unknown>,status:number)=>assert.rejects(promise,error=>error instanceof ReviewError&&error.status===status);

test("private links enforce member ownership; unknown credentials are denied",async()=>{
  const hashes=JSON.stringify({musa:await sha256("fixture-musa"),abdullah:await sha256("fixture-abdullah")});
  assert.equal(await authenticate(new Request("https://fixture.test/?member=musa",{headers:{Authorization:"Bearer fixture-musa"}}),hashes,batch),"musa");
  await rejects(authenticate(new Request("https://fixture.test/?member=abdullah",{headers:{Authorization:"Bearer fixture-musa"}}),hashes,batch),403);
  await rejects(authenticate(new Request("https://fixture.test/",{headers:{Authorization:"Bearer invalid-key"}}),hashes,batch),401);
});
test("proposed keys are hidden until the actual member records an original answer",async()=>{
  const db=database();const before=await getState(db,batch,"musa");
  assert.equal(before.total,1);assert.equal(before.cards[0].gold,undefined);assert.ok(!JSON.stringify(before).includes("PROPOSED-KEY-SENTINEL"));
  await submit(db,batch,"musa",body());
  const after=await getState(db,batch,"musa");assert.equal(after.cards[0].gold?.value,"PROPOSED-KEY-SENTINEL");assert.equal(after.saved,0);
});
test("missing affirmation, forged assignment, stale source and extra reviewer fields are rejected",async()=>{
  const db=database();await rejects(submit(db,batch,"musa",{...body(),confirmed_self:false}),400);
  await rejects(submit(db,batch,"musa",body("fixture-ur")),403);
  await rejects(submit(db,batch,"musa",{...body(),source_sha256:"c".repeat(64)}),409);
  await rejects(submit(db,batch,"musa",{...body(),reviewer:"someone else"}),400);
  assert.equal((await getState(db,batch,"musa")).events.length,0);
});
test("retrying a save is idempotent and cannot replace an original answer",async()=>{
  const db=database(),response=body();await submit(db,batch,"musa",response);await submit(db,batch,"musa",response);
  assert.equal((await getState(db,batch,"musa")).events.length,1);
  await rejects(submit(db,batch,"musa",body()),409);
  await rejects(submit(db,batch,"musa",{...response,data:{is_instruction:false,scope_type:"until_revoked"}}),409);
});
test("acceptance requires an original answer; unsure is a concern rather than acceptance",async()=>{
  const db=database();await rejects(submit(db,batch,"musa",body("fixture-en","review",{decision:"accept",checked:true,language_checks:{}})),409);
  await submit(db,batch,"musa",body("fixture-en","review",{decision:"unsure",reason:"unsure",checked:true,language_checks:{}}));
  const result=await getState(db,batch,"musa");assert.equal(result.accepted,0);assert.equal(result.flagged,1);assert.equal(result.cards[0].gold,undefined);
});
test("language checks cannot be bypassed and later corrections withdraw acceptance without deleting history",async()=>{
  const db=database();await submit(db,batch,"abdullah",body("fixture-ur","answer",{tool:"add_task",approval_needed:false}));
  await rejects(submit(db,batch,"abdullah",body("fixture-ur","review",{decision:"accept",checked:true,language_checks:{}})),400);
  await submit(db,batch,"abdullah",body("fixture-ur","review",{decision:"accept",checked:true,language_checks:{meaning_equivalent:true,negation_correct:true,time_limit_correct:true,value_correct:true,natural_wording:3}}));
  assert.equal((await getState(db,batch,"abdullah")).accepted,1);
  await submit(db,batch,"abdullah",body("fixture-ur","review",{decision:"fix",reason:"translation",checked:true,language_checks:{}}));
  const after=await getState(db,batch,"abdullah");assert.equal(after.accepted,0);assert.equal(after.flagged,1);assert.equal(after.events.length,3);
});
test("a changed source cannot inherit old approvals or disclose an old key",async()=>{
  const db=database();await submit(db,batch,"musa",body());
  const changed:Batch={...batch,cases:batch.cases.map(item=>({...item,source_sha256:"d".repeat(64)}))};
  const result=await getState(db,changed,"musa");assert.equal(result.cards[0].gold,undefined);assert.equal(result.saved,0);
});

test("a revised key preserves an original answer only through an approved same-source hash, never its old acceptance",async()=>{
  const db=database();await submit(db,batch,"musa",body());
  await submit(db,batch,"musa",body("fixture-en","review",{decision:"accept",checked:true,language_checks:{}}));
  const revised:Batch={...batch,cases:batch.cases.map(item=>item.id!=="fixture-en"?item:{...item,
    source_sha256:"e".repeat(64),prior_answer_hashes:[item.source_sha256],gold:{...item.gold,value:"REVISED-KEY"}})};
  const result=await getState(db,revised,"musa");assert.ok(result.cards[0].answer);assert.equal(result.cards[0].answer_from_earlier_key,true);
  assert.equal(result.cards[0].gold?.value,"REVISED-KEY");assert.equal(result.saved,0);assert.equal(result.cards[0].review,null);
  const acceptance={...body("fixture-en","review",{decision:"accept",checked:true,language_checks:{}}),source_sha256:"e".repeat(64)};
  await submit(db,revised,"musa",acceptance);
  assert.equal((await getState(db,revised,"musa")).accepted,1);
  await rejects(submit(db,revised,"musa",{...body(),source_sha256:"e".repeat(64)}),409);
});

test("memory question keys remain hidden; incomplete or invented options cannot be saved",async()=>{
  const db=database();const memory:Batch={...batch,cases:[{...batch.cases[0],component:"memory",
    history:[{id:"turn-0",role:"user",content:"Remember fictional value",timestamp:"2026-12-04T10:00:00+05:00"}],
    probes:[{id:"p-0",question:"What is remembered?",timestamp:"2026-12-04T10:00:00+05:00",options:[{id:"a",text:"Alpha"},{id:"b",text:"Beta"}]}],
    gold:{rules:[],probe_answers:{"p-0":"b"},sentinel:"MEMORY-KEY-SENTINEL"}}]};
  const before=await getState(db,memory,"musa");assert.ok(!JSON.stringify(before).includes("MEMORY-KEY-SENTINEL"));
  await rejects(submit(db,memory,"musa",body("fixture-en","answer",{probe_answers:{}})),400);
  await rejects(submit(db,memory,"musa",body("fixture-en","answer",{probe_answers:{"p-0":"invented"}})),400);
  await submit(db,memory,"musa",body("fixture-en","answer",{probe_answers:{"p-0":"a"}}));
  const after=await getState(db,memory,"musa");assert.equal(after.cards[0].gold?.sentinel,"MEMORY-KEY-SENTINEL");
  assert.deepEqual(after.cards[0].answer?.probe_answers,{"p-0":"a"});assert.equal(after.accepted,0);
});
test("new view provenance stays with the actual response and legacy retry payloads still work",async()=>{
  const db=database(),old=body();await submit(db,batch,"musa",old);await submit(db,batch,"musa",old);
  const verdict={...body("fixture-en","review",{decision:"accept",checked:true,language_checks:{}}),review_context_mode:"full_source"};
  await submit(db,batch,"musa",verdict);await submit(db,batch,"musa",verdict);
  const state=await getState(db,batch,"musa");assert.equal(state.events.length,2);assert.equal(state.cards[0].review?.review_context_mode,"full_source");
  await rejects(submit(db,batch,"musa",{...body(),review_context_mode:"exact_source_excerpts"}),400);
});
