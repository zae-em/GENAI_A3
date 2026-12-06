import { authenticate, ReviewError, type D1Like } from "./review-service.ts";
import type { Batch, JsonObject } from "./review-contracts.ts";

export type FinalCard = { id:string; kind:"protocol"|"memory"|"output"; members:string[]; language:string;
  source_sha256:string; title:string; source_item?:JsonObject; proposed_answers?:Record<string,string>; rules?:unknown[];
  variant_private?:string; probes?:{id:string;options:{id:string;text:string}[]}[]; [key:string]:unknown };
export type FinalBatch = {round_id:string;members:Batch["members"];cards:FinalCard[];scope:string;later_stage:string};
type Event = {event_id:string;member_id:string;case_id:string;phase:string;source_sha256:string;payload_json:string;created_at:string};
function object(value:unknown):JsonObject {
  if(!value || typeof value!=="object" || Array.isArray(value))throw new ReviewError(400,"Choose the required answers.");
  return value as JsonObject;
}
export async function identify(request:Request,hashes:string|undefined,batch:FinalBatch){
  return authenticate(request,hashes,{round_id:batch.round_id,members:batch.members,cases:[],scope:batch.scope});
}
async function events(db:D1Like,batch:FinalBatch,member:string):Promise<Event[]> {
  return (await db.prepare("SELECT * FROM review_events WHERE round_id = ? AND member_id = ? ORDER BY rowid")
    .bind(batch.round_id,member).all<Event>()).results;
}
export async function finalState(db:D1Like,batch:FinalBatch,member:string){
  const saved=await events(db,batch,member);
  const cards=batch.cards.filter(card=>card.members.includes(member)).map(card=>{
    const own=saved.filter(row=>row.case_id===card.id&&row.source_sha256===card.source_sha256);
    const initial=own.find(row=>row.phase==="memory_initial");
    const final=own.find(row=>["memory_verdict","output_rating","protocol"].includes(row.phase));
    const {source_item,proposed_answers,rules,variant_private,...visible}=card;
    return {...visible,...(initial?{proposed_answers,rules}:{}),
      initial:initial?JSON.parse(initial.payload_json):null,
      saved:final?JSON.parse(final.payload_json):null,
      saved_at:final?.created_at??null,status:final?"submitted":initial?"answer_saved":"waiting"};
  });
  return {round_id:batch.round_id,member_id:member,person:batch.members[member],cards,
    submitted:cards.filter(card=>card.status==="submitted").length,total:cards.length,
    scope:batch.scope,later_stage:batch.later_stage};
}
function allowedFields(value:JsonObject,keys:string[]){
  if(Object.keys(value).some(key=>!keys.includes(key)))throw new ReviewError(400,"Unexpected answer field.");
}
export async function saveFinal(db:D1Like,batch:FinalBatch,member:string,input:unknown){
  const body=object(input);
  allowedFields(body,["event_id","case_id","source_sha256","phase","data"]);
  const card=batch.cards.find(card=>card.id===body.case_id&&card.members.includes(member));
  if(!card)throw new ReviewError(403,"This card is not assigned to you.");
  if(body.source_sha256!==card.source_sha256)throw new ReviewError(409,"This card changed. Reload before reviewing.");
  if(typeof body.event_id!=="string"||!/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(body.event_id))
    throw new ReviewError(400,"Reload this card before saving.");
  const data=object(body.data),own=await events(db,batch,member);
  const phase=String(body.phase);
  const first=own.find(row=>row.case_id===card.id&&row.source_sha256===card.source_sha256&&row.phase===phase);
  if(first){
    if(first.event_id===body.event_id&&first.payload_json===JSON.stringify(data))return;
    throw new ReviewError(409,"This answer is already saved. Reload to see its submitted state.");
  }
  if(card.kind==="protocol"&&phase==="protocol"){
    allowedFields(data,["plan","own_work"]);
    if(!["original_plan","unsure"].includes(String(data.plan))||data.own_work!==true)
      throw new ReviewError(400,"Choose your own protocol decision.");
  } else if(card.kind==="output"&&phase==="output_rating"){
    allowedFields(data,["correctness","groundedness","clarity","own_work"]);
    if(data.own_work!==true||["correctness","groundedness","clarity"].some(key=>![0,1,2].includes(Number(data[key]))||data[key]===null||data[key]===""||typeof data[key]!=="number"))
      throw new ReviewError(400,"Rate every criterion yourself.");
  } else if(card.kind==="memory"&&phase==="memory_initial"){
    allowedFields(data,["answers","can_read_language","own_work"]);
    const answers=object(data.answers),probes=card.probes??[];
    if(data.own_work!==true||typeof data.can_read_language!=="boolean"||Object.keys(answers).length!==probes.length||
       probes.some(probe=>!probe.options.some(option=>option.id===answers[probe.id])))
      throw new ReviewError(400,"Answer every question from its source facts and state whether you read this language.");
  } else if(card.kind==="memory"&&phase==="memory_verdict"){
    allowedFields(data,["decision","reason","language_match","wording","own_work"]);
    const initial=own.find(row=>row.case_id===card.id&&row.source_sha256===card.source_sha256&&row.phase==="memory_initial");
    if(!initial||data.own_work!==true||!["accept","flag"].includes(String(data.decision)))
      throw new ReviewError(400,"Save your own answers before checking the proposed key.");
    if(data.decision==="accept"){
      if(JSON.parse(initial.payload_json).can_read_language!==true||data.language_match!=="all_match"||![2,3].includes(Number(data.wording)))
        throw new ReviewError(400,"Acceptance requires a real reader's meaning, negation, time/value and wording checks.");
    }else if(!["answer","time","language","rule","unsure"].includes(String(data.reason)))
      throw new ReviewError(400,"Choose the issue you found.");
  } else throw new ReviewError(400,"This save step does not match the card.");
  await db.prepare("INSERT INTO review_events (event_id, round_id, member_id, case_id, source_sha256, phase, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING")
    .bind(body.event_id,batch.round_id,member,card.id,card.source_sha256,phase,JSON.stringify(data),new Date().toISOString()).run();
  const found=await db.prepare("SELECT * FROM review_events WHERE event_id = ?").bind(body.event_id).first() as Event & {round_id:string} | null;
  if(!found || found.round_id!==batch.round_id || found.member_id!==member ||
     found.case_id!==card.id || found.source_sha256!==card.source_sha256 ||
     found.phase!==phase || found.payload_json!==JSON.stringify(data))
    throw new ReviewError(409,"Save was not confirmed. Reload and try again.");
}
