// Isolated fictional fixture responses only. Never submits a real student's review.
import test from "node:test";
import assert from "node:assert/strict";
import {DatabaseSync} from "node:sqlite";
import {readFileSync,readdirSync} from "node:fs";
import {finalState,saveFinal,type FinalBatch} from "../lib/final-review.ts";
import {ReviewError,type D1Like} from "../lib/review-service.ts";

const batch:FinalBatch={round_id:"a4-final-closeout-02",members:{a:{name:"Fixture A",short_name:"A"},b:{name:"Fixture B",short_name:"B"}},
  scope:"Fictional fixtures",later_stage:"No actual human work",cards:[
    {id:"memory",kind:"memory",members:["a"],language:"ur",title:"Fixture",source_sha256:"1".repeat(64),
      source_item:{gold:"HIDDEN-SOURCE-KEY"},rules:["HIDDEN-RULE"],proposed_answers:{q:"no"},
      probes:[{id:"q",options:[{id:"yes",text:"Yes"},{id:"no",text:"No"}]}]},
    {id:"output",kind:"output",members:["a","b"],language:"en",title:"Fixture output",source_sha256:"2".repeat(64),
      output:{body:"Authored fixture"},variant_private:"HIDDEN-MODEL-CONDITION"},
    {id:"protocol",kind:"protocol",members:["a","b"],language:"en",title:"Fixture protocol",source_sha256:"3".repeat(64)},
  ]};
function database():D1Like {
  const sqlite=new DatabaseSync(":memory:");
  for(const name of readdirSync(new URL("../drizzle/",import.meta.url)).filter(n=>n.endsWith(".sql")))
    sqlite.exec(readFileSync(new URL(`../drizzle/${name}`,import.meta.url),"utf8"));
  return {prepare(sql:string){const statement=sqlite.prepare(sql);return {bind(...raw:unknown[]){const v=raw as(string|number|null)[];return {
    async all<T>(){return {results:statement.all(...v) as T[]};},async first<T>(){return (statement.get(...v)??null) as T|null;},async run(){return statement.run(...v);}
  };}};}};
}
function body(id:string,phase:string,data:Record<string,unknown>){return {event_id:crypto.randomUUID(),case_id:id,phase,data,
  source_sha256:batch.cards.find(c=>c.id===id)!.source_sha256};}
const rejects=(p:Promise<unknown>,status:number)=>assert.rejects(p,e=>e instanceof ReviewError&&e.status===status);
test("memory keys and model conditions stay hidden until an own original answer exists",async()=>{
  const db=database(),before=await finalState(db,batch,"a");
  assert.ok(!JSON.stringify(before).includes("HIDDEN-"));
  await saveFinal(db,batch,"a",body("memory","memory_initial",{answers:{q:"yes"},can_read_language:true,own_work:true}));
  const after=await finalState(db,batch,"a");assert.equal(after.cards[0].proposed_answers?.q,"no");
  assert.equal(after.cards[0].initial.answers.q,"yes");assert.ok(!JSON.stringify(after).includes("HIDDEN-SOURCE-KEY"));
});
test("ownership, exact source and genuine language reading are required",async()=>{
  const db=database();
  await rejects(saveFinal(db,batch,"b",body("memory","memory_initial",{answers:{q:"no"},can_read_language:true,own_work:true})),403);
  await rejects(saveFinal(db,batch,"a",{...body("memory","memory_initial",{}),source_sha256:"wrong"}),409);
  await saveFinal(db,batch,"a",body("memory","memory_initial",{answers:{q:"no"},can_read_language:false,own_work:true}));
  await rejects(saveFinal(db,batch,"a",body("memory","memory_verdict",{decision:"accept",reason:"",language_match:"all_match",wording:3,own_work:true})),400);
});
test("two reviewers rate the same output independently and cannot overwrite original ratings",async()=>{
  const db=database(),a=body("output","output_rating",{correctness:2,groundedness:1,clarity:2,own_work:true});
  await saveFinal(db,batch,"a",a);await saveFinal(db,batch,"a",a);
  await saveFinal(db,batch,"b",body("output","output_rating",{correctness:0,groundedness:0,clarity:1,own_work:true}));
  const first=await finalState(db,batch,"a"),second=await finalState(db,batch,"b");
  assert.equal(first.cards.find(c=>c.id==="output")!.saved.correctness,2);
  assert.equal(second.cards.find(c=>c.id==="output")!.saved.correctness,0);
  await rejects(saveFinal(db,batch,"a",body("output","output_rating",{correctness:0,groundedness:0,clarity:0,own_work:true})),409);
});
test("incomplete or injected ratings are rejected; protocol uncertainty remains uncertainty",async()=>{
  const db=database();
  await rejects(saveFinal(db,batch,"a",body("output","output_rating",{correctness:null,groundedness:2,clarity:2,own_work:true})),400);
  await rejects(saveFinal(db,batch,"a",body("protocol","protocol",{plan:"small_pilot",own_work:true,reviewer:"b"})),400);
  await saveFinal(db,batch,"a",body("protocol","protocol",{plan:"unsure",own_work:true}));
  assert.equal((await finalState(db,batch,"a")).cards.find(c=>c.id==="protocol")!.saved.plan,"unsure");
});
test("reused event ID across members does not acknowledge an unsaved rating",async()=>{
  const db=database();
  const first=body("output","output_rating",{correctness:1,groundedness:1,clarity:1,own_work:true});
  await saveFinal(db,batch,"a",first);
  await rejects(saveFinal(db,batch,"b",first),409);
  const other=await finalState(db,batch,"b");
  assert.equal(other.cards.find(card=>card.id==="output")?.status,"waiting");
});
