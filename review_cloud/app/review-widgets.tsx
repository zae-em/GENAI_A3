"use client";
import {useEffect,useRef,useState} from "react";
import {SCOPES,TOOLS,REASONS} from "@/lib/review-contracts";
import type {CardView,JsonObject} from "@/lib/review-contracts";
import {cardProgressLabel,questionText,transcriptRows,readableTime,relativeQuestionDay} from "@/lib/review-ui-state";

export function SubmittedAnswer({card}:{card:CardView}){
  if(!card.answer)return null;
  const answer=card.answer;
  return <details className="saved-answer" open={card.component!=="memory"}><summary>Your submitted answer</summary>
    {card.component==="extraction"?<p>{answer.is_instruction?`Lasting instruction · ${SCOPES[String(answer.scope_type)]}`:"A one-off message"}</p>:
     card.component==="agent"?<p>{TOOLS[String(answer.tool)]} · Draft approval: {answer.approval_needed?"Yes":"No"}</p>:
     <dl>{card.probes?.map((probe,i)=><div key={probe.id}><dt>{i+1}. {questionText(probe)} · {probe.timestamp}</dt><dd>{probe.options.find(o=>o.id===(answer.probe_answers as JsonObject)[probe.id])?.text}</dd></div>)}</dl>}
  </details>;
}
export function SubmittedReview({card,onEdit,onContinue}:{card:CardView;onEdit:()=>void;onContinue:()=>void}){
  const checks=(card.review?.language_checks??{}) as JsonObject;
  return <section className="submitted-review" aria-label="Already submitted review"><strong>{cardProgressLabel(card)}</strong>
    <p>This card is already saved online. Returning to it does not submit it again.</p>
    {card.review?.decision!=="accept"&&<p>Concern: {REASONS[String(card.review?.reason)]??"Needs another check"}</p>}
    {typeof checks.natural_wording==="number"&&<p>Saved wording rating: {{1:"Hard to understand",2:"Understandable but awkward",3:"Natural"}[checks.natural_wording as 1|2|3]}</p>}
    <div className="navigation"><button className="primary" type="button" onClick={onContinue}>Continue to unfinished cards</button></div>
    <button className="quiet" type="button" onClick={onEdit}>Change my saved review</button>
  </section>;
}
type MemoryProps={card:CardView;answers:Record<string,string>;onAnswer:(id:string,value:string)=>void;active:number;onActive:(index:number)=>void;readOnly:boolean};
export function MemoryReview(props:MemoryProps){
  return props.card.probes?.every(probe=>probe.facts?.length)?<EasyMemoryReview {...props}/>:<FullMemoryReview {...props}/>;
}
function EasyMemoryReview({card,answers,onAnswer,active,onActive,readOnly}:MemoryProps){
  const panel=useRef<HTMLElement|null>(null);
  useEffect(()=>{panel.current?.scrollIntoView({block:"start"});},[active]);
  const probes=card.probes??[],probe=probes[active]??probes[0];
  if(!probe)return null;
  const facts=probe.facts??[],proposed=card.gold?.probe_answers as Record<string,string>|undefined;
  const english=questionText({...probe,question:probe.english_question??probe.question});
  const answerLabel=(id:string|undefined)=>probe.options.find(option=>option.id===id)?.english_text??probe.options.find(option=>option.id===id)?.text??"Not answered";
  return <section className="easy-memory" ref={panel} aria-label="Short facts and a simple question">
    <div className="question-heading"><h2>Quick question {active+1} of {probes.length}</h2><span>{probes.filter(p=>answers[p.id]).length} / {probes.length} {readOnly?"saved":"chosen"}</span></div>
    <p className="mini">Read the short facts here. You do not need to memorise the long story.</p>
    <div className="short-facts">{facts.map(fact=><blockquote key={fact.id}><p>{fact.english}</p>{card.language!=="en"&&<p className="original-wording" dir={card.language==="ur"?"rtl":"ltr"}>{fact.content}</p>}<small>Message given: {readableTime(fact.timestamp)}</small></blockquote>)}</div>
    <p className="simple-time"><strong>{relativeQuestionDay(probe.timestamp,facts[facts.length-1].timestamp)}</strong><span>{readableTime(probe.timestamp)}</span></p>
    <h3 className="easy-question">{english}</h3>{card.language!=="en"&&<p className="original-wording" dir={card.language==="ur"?"rtl":"ltr"}>{questionText(probe)}</p>}
    {readOnly?<div className="answer-comparison"><p>Your answer: <strong>{answerLabel(answers[probe.id])}</strong></p>{proposed&&<p>Proposed answer: <strong>{answerLabel(proposed[probe.id])}</strong></p>}</div>:
      <div className="options easy-choices">{probe.options.map(option=><button className="option" type="button" key={option.id} aria-pressed={answers[probe.id]===option.id} onClick={()=>{onAnswer(probe.id,option.id);if(active<probes.length-1)onActive(active+1);}}><span><strong>{option.english_text??option.text}</strong>{option.english_text&&option.text!==option.english_text&&<small>{option.text}</small>}</span></button>)}</div>}
    <p className="mini">{readOnly?"Compare the proposed answer with the short facts above.":"Tap an answer to open the next question. Your choices stay editable until you save."}</p>
    <div className="question-buttons"><button className="secondary" type="button" disabled={active<=0} onClick={()=>onActive(active-1)}>Previous</button><button className="secondary" type="button" disabled={active>=probes.length-1} onClick={()=>onActive(active+1)}>Next</button></div>
    <nav className="question-shortcuts" aria-label="Jump to a memory question">{probes.map((p,i)=><button type="button" key={p.id} aria-current={active===i?"step":undefined} aria-label={`Question ${i+1}${answers[p.id]?", answered":""}`} onClick={()=>onActive(i)}>{i+1}{answers[p.id]?" · done":""}</button>)}</nav>
    <details className="full-story"><summary>Full conversation, if you need more context</summary>{transcriptRows(card.history??[]).map(turn=><details className="repeat-turn" key={turn.id}><summary>{turn.position}. {turn.role} · {readableTime(turn.timestamp)}{turn.repeatedFrom!==null?" · repeated text":""}</summary><p dir={card.language==="ur"?"rtl":"ltr"}>{turn.content}</p></details>)}</details>
  </section>;
}
function FullMemoryReview({card,answers,onAnswer,active,onActive,readOnly}:MemoryProps){
  const [expanded,setExpanded]=useState(false),[english,setEnglish]=useState(false);
  const questionPanel=useRef<HTMLElement|null>(null);
  const workspace=useRef<HTMLElement|null>(null);
  useEffect(()=>{questionPanel.current?.scrollTo({top:0});workspace.current?.scrollIntoView({block:"start"});},[active]);
  const rows=transcriptRows(card.history??[]),probes=card.probes??[],probe=probes[active]??probes[0];
  const completed=probes.filter(p=>answers[p.id]).length;
  const proposed=card.gold?.probe_answers as Record<string,string>|undefined;
  const repetitions=rows.filter(row=>row.repeatedFrom!==null).length;
  const repeatedQuestion=probe&&probes.filter(p=>questionText(p)===questionText(probe)).length>1;
  return <section ref={workspace} className="memory-workspace" aria-label="Memory conversation and questions">
    <section className="memory-context" aria-label="Conversation beside questions"><div className="reader-toolbar"><strong>Conversation</strong>
      <button type="button" className="quiet" aria-pressed={expanded} onClick={()=>setExpanded(!expanded)}>{expanded?"Fold repeated text":"Expand all repeated text"}</button>
      {card.language!=="en"&&<button type="button" className="quiet" aria-pressed={english} onClick={()=>setEnglish(!english)}>{english?"Show original language":"Show matching English"}</button>}
    </div><p className="mini">All turns remain available. {repetitions} repeated messages are folded; their order and times remain visible.</p>
    <div className="conversation-scroll" tabIndex={0} aria-label="Scrollable full conversation">
      {english?<div className="english" style={{whiteSpace:"pre-wrap"}}>{card.english}</div>:rows.map(turn=>turn.repeatedFrom!==null&&!expanded?
        <details className="repeat-turn" key={turn.id}><summary>{turn.position}. {turn.role==="user"?"User":"Assistant"} · {turn.timestamp} · same text as turn {turn.repeatedFrom}</summary><p dir={card.language==="ur"?"rtl":"ltr"}>{turn.content}</p></details>:
        <article className="conversation-turn" key={turn.id}><strong>{turn.position}. {turn.role==="user"?"User":"Assistant"}</strong><time>{turn.timestamp}</time><p dir={card.language==="ur"?"rtl":"ltr"}>{turn.content}</p></article>)}
    </div></section>
    {probe&&<section ref={questionPanel} className="memory-question" aria-label="Current memory question"><div className="question-heading"><h2>Question {active+1} of {probes.length}</h2><span>{completed} / {probes.length} {readOnly?"saved":"chosen"}</span></div>
      <p className="question-time">Answer for this time: <strong>{probe.timestamp}</strong></p>
      <label className="field" htmlFor={probe.id} dir={card.language==="ur"?"rtl":"ltr"}>{questionText(probe)}</label>
      {repeatedQuestion&&<p className="mini">Some questions use the same words at a different time. Check the time shown for this question.</p>}
      {readOnly?<div className="answer-comparison"><p>Your saved answer: <strong>{probe.options.find(o=>o.id===answers[probe.id])?.text??"No answer"}</strong></p>{proposed&&<p>Proposed answer: <strong>{probe.options.find(o=>o.id===proposed[probe.id])?.text??proposed[probe.id]}</strong></p>}</div>:
      <select id={probe.id} value={answers[probe.id]??""} onChange={e=>onAnswer(probe.id,e.target.value)}><option value="">Choose your answer</option>{probe.options.map(option=><option key={option.id} value={option.id}>{option.text}</option>)}</select>}
      <div className="question-buttons"><button className="secondary" type="button" disabled={active<=0} onClick={()=>onActive(active-1)}>Previous question</button><button className="secondary" type="button" disabled={active>=probes.length-1} onClick={()=>onActive(active+1)}>Next question</button></div>
      <nav className="question-shortcuts" aria-label="Jump to a memory question">{probes.map((p,i)=><button type="button" key={p.id} aria-current={i===active?"step":undefined} aria-label={`Question ${i+1}${answers[p.id]?", answered":""}`} onClick={()=>onActive(i)}>{i+1}{answers[p.id]?readOnly?" · saved":" · chosen":""}</button>)}</nav>
    </section>}
  </section>;
}
