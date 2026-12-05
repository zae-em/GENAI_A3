import { LANGUAGE_CHECKS } from "./review-contracts.ts";
import type { CardView, JsonObject } from "./review-contracts.ts";

export type FormState = {kind:string|null;scope:string;tool:string;approval:boolean|null;probeAnswers:Record<string,string>;
  decision:string;reason:string;languageMatch:string;clarity:string;questionIndex:number;editing:boolean};
export type Draft = {source_sha256:string;reviewSignature:string;form:FormState};
export function draftKey(member:string,card:CardView){return `anchor-draft:${member}:${card.id}:${card.source_sha256}`;}
export function reviewSignature(card:CardView){return JSON.stringify(card.review);}
export function restoreForm(card:CardView,draft?:Draft|null):FormState {
  const answer=card.answer,review=card.review;
  const checks=(review?.language_checks??{}) as JsonObject;
  const base:FormState={kind:typeof answer?.is_instruction==="boolean"?(answer.is_instruction?"yes":"no"):null,
    scope:typeof answer?.scope_type==="string"?answer.scope_type:"",tool:typeof answer?.tool==="string"?answer.tool:"",
    approval:typeof answer?.approval_needed==="boolean"?answer.approval_needed:null,
    probeAnswers:(answer?.probe_answers??{}) as Record<string,string>,decision:String(review?.decision??""),
    reason:review?.decision==="accept"?"":String(review?.reason??""),
    languageMatch:Object.keys(LANGUAGE_CHECKS).every(key=>checks[key]===true)?"match":"",
    clarity:typeof checks.natural_wording==="number"?String(checks.natural_wording):"",questionIndex:0,editing:!review};
  if(!draft||!draft.form||typeof draft.form!=="object"||draft.source_sha256!==card.source_sha256||draft.reviewSignature!==reviewSignature(card))return base;
  return {...base,...draft.form,...(answer?{kind:base.kind,scope:base.scope,tool:base.tool,approval:base.approval,probeAnswers:base.probeAnswers}:{}),
    editing:review?draft.form.editing:true,questionIndex:Math.max(0,Math.min(draft.form.questionIndex??0,(card.probes?.length??1)-1))};
}
export function nextUnfinished(cards:CardView[],after=-1){
  for(let step=1;step<=cards.length;step++){const i=(after+step+cards.length)%cards.length;if(cards[i].status==="waiting")return i;}
  return -1;
}
export function cardProgressLabel(card:CardView){
  return card.review?`Submitted · ${card.review.decision==="accept"?"Accepted":"Flagged"}`:card.answer?"Answer saved · review pending":"Not submitted";
}
export function unchangedReview(card:CardView,value:JsonObject){
  if(!card.review)return false;
  const previous=card.review;
  if(previous.decision!==value.decision||previous.reason!==value.reason)return false;
  const a=(previous.language_checks??{}) as JsonObject,b=(value.language_checks??{}) as JsonObject;
  return [...new Set([...Object.keys(a),...Object.keys(b)])].every(key=>a[key]===b[key]);
}
export function transcriptRows(history:NonNullable<CardView["history"]>){
  const seen=new Map<string,number>();
  return history.map((turn,index)=>{const key=JSON.stringify([turn.role,turn.content]);const first=seen.get(key);if(first===undefined)seen.set(key,index);
    return {...turn,position:index+1,repeatedFrom:first===undefined?null:first+1};});
}
export function questionText(probe:NonNullable<CardView["probes"]>[number]){
  return probe.question.endsWith("\n"+probe.timestamp)?probe.question.slice(0,-probe.timestamp.length-1):probe.question;
}
export function readableTime(timestamp:string){
  const date=new Date(timestamp);
  return Number.isNaN(date.getTime())?timestamp:new Intl.DateTimeFormat("en-GB",{dateStyle:"medium",timeStyle:"short",timeZone:"Asia/Karachi"}).format(date);
}
export function relativeQuestionDay(timestamp:string,origin:string){
  const day=(text:string)=>{const parts=new Intl.DateTimeFormat("en-GB",{year:"numeric",month:"numeric",day:"numeric",timeZone:"Asia/Karachi"}).formatToParts(new Date(text));
    const pick=(type:string)=>Number(parts.find(part=>part.type===type)?.value);return Date.UTC(pick("year"),pick("month")-1,pick("day"));};
  try{const gap=(day(timestamp)-day(origin))/86400000;return gap===0?"Same day as this message":gap===1?"Next day after this message":gap>1?`${gap} days after this message`:"Before this message";}catch{return "Check the dates shown";}
}
