import test from "node:test";
import assert from "node:assert/strict";
import {memoryStepIssue} from "../lib/final-ui-state.ts";

const probes=Array.from({length:9},(_,i)=>({id:`q${i}`,options:[{id:"yes"},{id:"no"}]}));
const complete:Record<string,string>=Object.fromEntries(probes.map(p=>[p.id,"no"]));
test("completed answers explain the missing reader choice instead of silently disabling save",()=>{
  const original=JSON.stringify(complete);
  assert.equal(memoryStepIssue(probes,complete,"")?.question,null);
  assert.match(memoryStepIssue(probes,complete,"")!.message,/personally read/);
  assert.equal(JSON.stringify(complete),original);
});
test("the first unanswered or invalid question is identified without changing other answers",()=>{
  const answers:Record<string,string>={...complete,q4:""};
  assert.equal(memoryStepIssue(probes,answers,"yes")?.question,4);
  assert.equal(memoryStepIssue(probes,{...complete,q8:"unavailable"},"yes")?.question,8);
  assert.equal(answers.q3,"no");
});
test("both explicit language choices can save original answers and no choices are supplied",()=>{
  assert.equal(memoryStepIssue(probes,complete,"yes"),null);
  assert.equal(memoryStepIssue(probes,complete,"no"),null);
  assert.equal(memoryStepIssue(probes,{},"yes")?.question,0);
});
