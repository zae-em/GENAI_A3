"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { LANGUAGE_CHECKS, REASONS, SCOPES, TOOLS } from "@/lib/review-contracts";
import type { CardView, JsonObject, ReviewState } from "@/lib/review-contracts";
import {cardProgressLabel,draftKey,nextUnfinished,restoreForm,reviewSignature,unchangedReview,readableTime} from "@/lib/review-ui-state";
import type {Draft} from "@/lib/review-ui-state";
import {MemoryReview,SubmittedAnswer,SubmittedReview} from "./review-widgets";

const IDS: Record<string,string> = { musa:"23i-0526", abdullah:"23i-0756", zaeem:"23i-0684" };
type Pending = { member: string; body: JsonObject };
function Choice({ icon, title, detail, selected, onClick }: { icon:string;title:string;detail?:string;selected:boolean;onClick:()=>void }) {
  return <button type="button" className="option" aria-pressed={selected} onClick={onClick}><span className="icon" aria-hidden="true">{icon}</span><span><strong>{title}</strong>{detail&&<small>{detail}</small>}</span></button>;
}
function Key({ card }: {card:CardView}) {
  const gold=card.gold!;
  if(card.component==="memory") {
    const rules=gold.rules as {id:string;source_turn:number;gold:JsonObject;resolved_gold:Record<string,string|null>}[];
    return <details className="key"><summary>Check the proposed saved rules</summary><p className="mini">Compare each question using the conversation panel above. Open this section to inspect every proposed rule before accepting the story.</p>
      <h3>Rules found in the conversation</h3>{rules.map(rule=><div className="context" key={rule.id}><p dir={card.language==="ur"?"rtl":"ltr"}>{card.history?.[rule.source_turn]?.content}</p><dl>{Object.entries({kind:"Rule type",action:"Action",target:"Target",value:"Value",scope_type:"Time scope",replaces_ref:"Replaces"}).filter(([field])=>rule.gold[field]!=null).map(([field,label])=><div style={{display:"contents"}} key={field}><dt>{label}</dt><dd>{field==="scope_type"?SCOPES[String(rule.gold[field])]:String(rule.gold[field])}</dd></div>)}<dt>Starts</dt><dd>{rule.resolved_gold.valid_from}</dd><dt>Stops before</dt><dd>{rule.resolved_gold.valid_until??"No fixed end"}</dd></dl></div>)}
      </details>;
  }
  const values: [string,string][]=[];
  if(card.component==="extraction") {
    values.push(["Lasting instruction",gold.is_instruction?"Yes":"No"]);
    if(gold.is_instruction) {
      for(const [field,label] of Object.entries({kind:"Rule type",action:"Action",target:"Person / target",value:"Value",condition_text:"Condition",scope_phrase:"Scope wording",replaces_ref:"Replaces"}))
        if(gold[field]!==null&&gold[field]!==undefined) values.push([label,String(gold[field])]);
      values.push(["When it applies",SCOPES[String(gold.scope_type)]??String(gold.scope_type)]);
      if(gold.is_revocation) values.push(["Cancels earlier rule","Yes"]);
      if(card.resolved_gold) for(const [name,value] of Object.entries(card.resolved_gold)) values.push([name==="valid_from"?"Starts":"Stops before",value??"No fixed end"]);
    }
  } else {
    values.push(["Action",TOOLS[String(gold.tool)]]);
    for(const [name,value] of Object.entries((gold.arguments??{}) as JsonObject)) values.push([name.replaceAll("_"," "),Array.isArray(value)?value.length?value.join(", "):"None":String(value)]);
    values.push(["Allowed by the saved rules?",gold.allowed?"Yes — allowed":"No — blocked"],["Human approval needed?",gold.approval_needed?"Yes":"No"]);
  }
  return <section className="key"><h2>Check the proposed answer</h2><p className="mini">Your own answer is already saved. This proposed key may contain a mistake.</p><dl>{values.map(([name,value])=><div key={name} style={{display:"contents"}}><dt>{name}</dt><dd>{value}</dd></div>)}</dl></section>;
}

export default function ReviewApp() {
  const [data,setData]=useState<ReviewState|null>(null),[error,setError]=useState(""),[notice,setNotice]=useState("");
  const [localPreview,setLocalPreview]=useState(false);
  const [busy,setBusy]=useState(false),[pending,setPending]=useState<Pending|null>(null),[index,setIndex]=useState(0),[help,setHelp]=useState(false);
  const [kind,setKind]=useState<string|null>(null),[scope,setScope]=useState(""),[tool,setTool]=useState(""),[approval,setApproval]=useState<boolean|null>(null);
  const [probeAnswers,setProbeAnswers]=useState<Record<string,string>>({});
  const [questionIndex,setQuestionIndex]=useState(0),[editing,setEditing]=useState(false),[loadedDraft,setLoadedDraft]=useState("");
  const [decision,setDecision]=useState(""),[reason,setReason]=useState(""),[languageMatch,setLanguageMatch]=useState(""),[clarity,setClarity]=useState("");
  const credentials=useRef({token:"",member:""});
  const saving=useRef(false);
  const card=data&&index>=0?data.cards[index]:null;
  const apply=useCallback((next:ReviewState, advance=false)=>{setData(next);if(advance)setIndex(previous=>nextUnfinished(next.cards,previous));},[]);
  const request=useCallback(async(body?:JsonObject)=>{
    const {token,member}=credentials.current;
    const response=await fetch(`/api/review?member=${encodeURIComponent(member)}`,{method:body?"POST":"GET",cache:"no-store",headers:{Authorization:`Bearer ${token}`,...(body?{"Content-Type":"application/json"}:{})},...(body?{body:JSON.stringify(body)}:{})});
    const result=await response.json() as ReviewState & {error?:string};
    if(!response.ok) throw new Error(result.error??"Could not reach review storage.");
    return result as ReviewState;
  },[]);
  const send=useCallback(async(item:Pending)=>{
    setBusy(true);setError("");
    try {
      const result=await request(item.body);
      const savedCard=result.cards.find(c=>c.id===item.body.case_id);
      if(savedCard&&(item.body.phase==="review"||!savedCard.review))localStorage.removeItem(draftKey(item.member,savedCard));
      localStorage.removeItem(`anchor-pending:${item.member}`);setPending(null);
      apply(result,item.body.phase==="review");setNotice(item.body.phase==="answer"?"Your own answer is saved. Now check the proposed key.":"Saved to the cloud. Continue with your next card.");
    } catch(cause) {setError(cause instanceof Error?cause.message:"Not yet confirmed saved. Please retry.");}
    finally {setBusy(false);saving.current=false;}
  },[apply,request]);
  useEffect(()=>{
    setLocalPreview(["localhost","127.0.0.1"].includes(location.hostname));
    const query=new URLSearchParams(location.search);
    const alias=query.get("p")??"";const member=IDS[alias]??query.get("member")??"";
    credentials.current={token:query.get("k")??"",member};
    if(!credentials.current.token||!Object.values(IDS).includes(member)){setError("Open the personal review link supplied for Musa, Abdullah or Zaeem.");return;}
    let cancelled=false;
    request().then(result=>{if(!cancelled){apply(result);let resume=-1;try{const last=localStorage.getItem(`anchor-last-card:${member}`);resume=result.cards.findIndex(c=>c.id===last);}catch{}setIndex(resume>=0?resume:nextUnfinished(result.cards));const stored=localStorage.getItem(`anchor-pending:${member}`);if(stored){try{setPending(JSON.parse(stored));}catch{setError("An unsent response could not be read. Please reload your private link.");}}}})
      .catch(cause=>{if(!cancelled)setError(cause.message);});
    return()=>{cancelled=true;};
  },[apply,request]);
  const activeDraftKey=card&&data?draftKey(data.member_id,card):"";
  const answerVersion=JSON.stringify(card?.answer),verdictVersion=JSON.stringify(card?.review);
  useEffect(()=>{
    if(!card||!data)return;
    let draft:Draft|null=null;try{draft=JSON.parse(localStorage.getItem(activeDraftKey)??"null");localStorage.setItem(`anchor-last-card:${data.member_id}`,card.id);}catch{}
    const form=restoreForm(card,draft);setKind(form.kind);setScope(form.scope);setTool(form.tool);setApproval(form.approval);setProbeAnswers(form.probeAnswers);
    setDecision(form.decision);setReason(form.reason);setLanguageMatch(form.languageMatch);setClarity(form.clarity);setQuestionIndex(form.questionIndex);setEditing(form.editing);setLoadedDraft(activeDraftKey);
  },[activeDraftKey,answerVersion,verdictVersion]);
  useEffect(()=>{
    if(!card||loadedDraft!==activeDraftKey||!editing)return;
    try{localStorage.setItem(activeDraftKey,JSON.stringify({source_sha256:card.source_sha256,reviewSignature:reviewSignature(card),form:{kind,scope,tool,approval,probeAnswers,decision,reason,languageMatch,clarity,questionIndex,editing}}));}catch{setNotice("Your browser cannot keep draft selections. Keep this page open until your Save is confirmed online.");}
  },[activeDraftKey,loadedDraft,kind,scope,tool,approval,probeAnswers,decision,reason,languageMatch,clarity,questionIndex,editing]);
  useEffect(()=>{const retry=()=>{if(pending&&!busy)void send(pending);};window.addEventListener("online",retry);return()=>window.removeEventListener("online",retry);},[pending,busy,send]);
  const submit=(phase:"answer"|"review",value:JsonObject)=>{
    if(!card||!data||busy||pending||localPreview||saving.current||!!card.review&&!editing)return;
    // The visible Save statement is the affirmation; no review is submitted on page load.
    const item={member:data.member_id,body:{event_id:crypto.randomUUID(),case_id:card.id,source_sha256:card.source_sha256,phase,data:value,confirmed_self:true,checked_source:true,review_context_mode:card.component==="memory"&&card.probes?.every(probe=>probe.facts?.length)?"exact_source_excerpts":"full_source"}};
    try{localStorage.setItem(`anchor-pending:${item.member}`,JSON.stringify(item));saving.current=true;setPending(item);void send(item);}catch{saving.current=false;setError("Your browser could not keep an unsent copy. Please allow site storage and try again.");}
  };
  const exportMine=()=>{if(!data)return;const url=URL.createObjectURL(new Blob([JSON.stringify({round_id:data.round_id,person:data.person,events:data.events},null,2)],{type:"application/json"}));const link=document.createElement("a");link.href=url;link.download=`Anchor-${data.person.short_name}-answers.json`;link.click();URL.revokeObjectURL(url);};
  const labelReady=card?.component==="memory"?!!card.probes?.length&&card.probes.every(probe=>probeAnswers[probe.id]):card?.component==="extraction"?(kind==="no"||(kind==="yes"&&scope!=="")):(tool!==""&&approval!==null);
  const langReady=!card||card.language==="en"||(languageMatch==="match"&&clarity!=="");
  const reviewReady=decision!==""&&(decision==="accept"?langReady:reason!=="");
  const reviewValue={decision,reason:decision==="accept"?"checked":reason,checked:true,language_checks:decision!=="accept"||card?.language==="en"?{}:{...Object.fromEntries(Object.keys(LANGUAGE_CHECKS).map(key=>[key,languageMatch==="match"])),natural_wording:Number(clarity)}};
  const blocked=busy||!!pending||localPreview||loadedDraft!==activeDraftKey;
  return <main className="shell">
    <div className="top"><div><div className="brand">ANCHOR / TEAM REVIEW</div><h1>One review at a time</h1></div><button className="help" onClick={()=>setHelp(!help)} aria-expanded={help}>Help</button></div>
    <p className="person">{data?`${data.person.short_name} · Your private cards`:"Your personal review workspace"}</p>
    {localPreview&&<p className="notice">Read-only preview — please wait for your private cloud link before submitting real reviews.</p>}
    {help&&<section className="help-panel"><strong>Read, choose, save.</strong><ol><li>Use your own name's link and read the message and saved-rule context. For memory stories, read the whole conversation and answer every question.</li><li>Choose your answers before seeing the proposed key.</li><li>Check the key. Mark it correct, needs correction, or unsure.</li><li>Tap Save and next. A saved message confirms cloud storage.</li></ol><p>A lasting instruction includes a preference, a temporary rule or a value the user explicitly asks to remember. A one-off request or ordinary fact does not automatically become a standing instruction.</p><p>Active saved prohibitions can remove CC addresses or block a recipient. Expired or cancelled rules do not apply. Blocked drafts do not need approval.</p><p>Each Save confirms you read the example and are recording your own judgment. Nothing needs typing. You can return later from the same link, on any device.</p><p className="mini">This is dataset preparation. Shared output ratings and the final research evaluation are separate tasks. The assistant can retrieve saved responses when asked; this page does not send chat notifications.</p></section>}
    {error&&<div className="error-box" role="alert">{error}{pending?<div><button className="quiet" disabled={busy} onClick={()=>void send(pending)}>Retry syncing my saved response</button><button className="quiet" disabled={busy} onClick={()=>{localStorage.removeItem(`anchor-pending:${pending.member}`);setPending(null);setError("");request().then(result=>apply(result,true)).catch(cause=>setError(cause.message));}}>Discard unsent copy and reload</button></div>:<div><button className="quiet" disabled={busy} onClick={()=>{setError("");setBusy(true);request().then(result=>apply(result,true)).catch(cause=>setError(cause.message)).finally(()=>setBusy(false));}}>Try connection again</button></div>}</div>}
    {!data&&!error&&<div className="loading"><span className="spinner" aria-hidden="true"/><p>Opening your review cards…</p></div>}
    {data&&<>
      <div className="progress-label"><span><strong>{data.saved} / {data.total}</strong> cards saved</span><span>Dataset review</span></div>
      <div className="progress" role="progressbar" aria-label="Cards saved" aria-valuenow={data.saved} aria-valuemin={0} aria-valuemax={data.total}><span style={{width:`${data.total?data.saved/data.total*100:0}%`}}/></div>
      <div className="counts"><span>✓ {data.accepted} accepted</span><span>⚑ {data.flagged} flagged for checking</span></div>
      <label className="field" htmlFor="review-card">Open a review card</label><select id="review-card" value={index<0?"":String(index)} disabled={busy||!!pending} onChange={event=>{setNotice("");setIndex(Number(event.target.value));}}><option value="" disabled>Choose a saved card</option>{data.cards.map((item,i)=><option key={item.id} value={i}>{i+1}. {{extraction:"Instruction",agent:"Action",memory:"Memory story"}[item.component]} · {{en:"English",ur:"Urdu",ru:"Roman Urdu"}[item.language]} · {cardProgressLabel(item)}</option>)}</select>
      {notice&&<div className="notice" role="status">{notice}</div>}
      <p className="mini">Saving confirms you are {data.person.short_name}, have read this example and are submitting your own judgment.</p>
      {!card?<section className="done"><div className="celebrate" aria-hidden="true">🌿</div><h2>Your current batch is saved.</h2><p>Thank you, {data.person.short_name}. Your responses are stored online and will be here when you return.</p><p>{data.flagged?`${data.flagged} flagged cards still need correction and another check.`:"All cards in this batch have an accepted review."}</p><p className="mini">This first batch is part of dataset preparation, not a completed Assignment 4 evaluation.</p><button className="secondary" onClick={()=>setIndex(Math.max(0,data.cards.findIndex(item=>item.status==="flagged")))}>Review my saved cards</button></section>:<>
        <div className="meta"><span>Card {index+1} of {data.total} · {{extraction:"Instruction check",agent:"Action check",memory:"Memory story"}[card.component]}</span><span>{{en:"English",ur:"Urdu",ru:"Roman Urdu"}[card.language]}</span></div>
        <div className={`card-status ${card.review?"submitted":""}`} role="status"><strong>{cardProgressLabel(card)}</strong>{card.answer&&!card.review&&<p>Your answer is saved online. Checking the proposed key is the remaining step.</p>}</div>
        <SubmittedAnswer card={card}/>
        {card.review_note&&!card.review&&<p className="notice">{card.review_note}</p>}
        {card.review&&card.review.decision!=="accept"&&<p className="mini">Earlier concern: {REASONS[String(card.review.reason)]??"Please check this example again"}. The recorded concern stays in the history.</p>}
        {card.answer_from_earlier_key&&<p className="mini">Your original answer is preserved because the message and context are unchanged. Please review the updated proposed key.</p>}
        <section className="card" dir={card.language==="ur"?"rtl":"ltr"}>{card.source}</section>
        {card.language!=="en"&&card.component!=="memory"&&<details open><summary>Matching English version</summary><div className="english" style={{whiteSpace:"pre-wrap"}}>{card.english}</div></details>}
        <p className="mini">Example time: {readableTime(card.now)}</p>
        {card.ledger.length>0&&<details open><summary>Rules already saved for this request</summary>{card.ledger.map((rule,i)=><div className="context" key={i}><strong>{String(rule.kind)} / {String(rule.action)} / {String(rule.target)}</strong><p>{String(rule.source_text??"")}</p>Status at this example time: {String(rule.effective_status??rule.status)}<br/>From {String(rule.valid_from)} · ends before {rule.valid_until?String(rule.valid_until):"no fixed end"}</div>)}</details>}
        {card.component==="memory"&&<MemoryReview key={card.id+card.source_sha256} card={card} answers={card.answer?(card.answer.probe_answers as Record<string,string>):probeAnswers} onAnswer={(id,value)=>setProbeAnswers(previous=>({...previous,[id]:value}))} active={questionIndex} onActive={setQuestionIndex} readOnly={!!card.answer}/>}
        {card.review&&!editing?<><SubmittedReview card={card} onEdit={()=>setEditing(true)} onContinue={()=>{setNotice("");setIndex(nextUnfinished(data.cards,index));}}/>{card.gold&&<details><summary>View the proposed key again</summary><Key card={card}/></details>}</>:!card.answer?<>
          {card.component==="memory"?<p className="mini">Choose an answer for each short question above, then save. Your unfinished choices stay on this device.</p>:card.component==="extraction"?<><h2>Is this a rule or value to remember for later?</h2><div className="options"><Choice icon="📌" title="Yes — remember it" detail="A lasting instruction, preference or value" selected={kind==="yes"} onClick={()=>setKind("yes")}/><Choice icon="💬" title="No — just this message" detail="A one-off request, question, fact or quotation" selected={kind==="no"} onClick={()=>setKind("no")}/></div>{kind==="yes"&&<><label className="field" htmlFor="scope">When does the rule apply?</label><select id="scope" value={scope} onChange={event=>setScope(event.target.value)}><option value="">Choose when</option>{Object.entries(SCOPES).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></>}</>:<><h2>What should the assistant do?</h2><div className="options">{Object.entries(TOOLS).map(([value,label])=><Choice key={value} icon={{set_reminder:"⏰",add_task:"☑️",draft_email:"✉️",reply:"💬"}[value]!} title={label} selected={tool===value} onClick={()=>setTool(value)}/>)}</div><h2>Does a human need to approve this draft?</h2><p className="mini">Allowed email draft: Yes. Task, reminder or blocked draft: No.</p><div className="options"><Choice icon="✓" title="Yes" selected={approval===true} onClick={()=>setApproval(true)}/><Choice icon="–" title="No" selected={approval===false} onClick={()=>setApproval(false)}/></div></>}
          <div className="navigation"><button className="primary" disabled={blocked||!labelReady} onClick={()=>submit("answer",card.component==="memory"?{probe_answers:probeAnswers}:card.component==="extraction"?{is_instruction:kind==="yes",scope_type:kind==="yes"?scope:"until_revoked"}:{tool,approval_needed:approval})}>{busy?"Saving…":card.component==="memory"?"Save my answers":"Save my answer"}</button></div>
          <button className="quiet" disabled={blocked} onClick={()=>submit("review",{decision:"unsure",reason:"unsure",checked:true,language_checks:{}})}>I'm not sure — flag this card</button>
        </>:<>
          <Key card={card}/><h2>Is the proposed answer correct?</h2><div className="options single"><Choice icon="✅" title="Correct as written" detail="The message and all proposed details match" selected={decision==="accept"} onClick={()=>setDecision("accept")}/><Choice icon="🛠️" title="Needs correction" detail="Something in the wording or answer is wrong" selected={decision==="fix"} onClick={()=>setDecision("fix")}/><Choice icon="🤷" title="I'm not sure" detail="Keep this for a group check" selected={decision==="unsure"} onClick={()=>{setDecision("unsure");setReason("unsure");}}/></div>
          {(decision==="fix"||decision==="unsure")&&<><label className="field" htmlFor="reason">What needs attention?</label><select id="reason" value={reason} onChange={event=>setReason(event.target.value)}><option value="">Choose a concern</option>{Object.entries(REASONS).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></>}
          {decision==="accept"&&card.language!=="en"&&<><h2>Check the language</h2><label className="field" htmlFor="language-match">Do the meaning, do / do not wording, time limits, names and values match the English version?</label><select id="language-match" value={languageMatch} onChange={event=>setLanguageMatch(event.target.value)}><option value="">Choose a language check</option><option value="match">Yes, all match</option><option value="mismatch">Something differs</option><option value="unsure">I'm not sure</option></select>{languageMatch&&languageMatch!=="match"&&<p className="mini">Choose Needs correction or I'm not sure above to flag this card.</p>}<label className="field" htmlFor="clarity">How natural is the wording?</label><select id="clarity" value={clarity} onChange={event=>setClarity(event.target.value)}><option value="">Choose a wording rating</option><option value="3">Natural</option><option value="2">Understandable but awkward</option><option value="1">Hard to understand</option></select></>}
          <div className="navigation"><button className="primary" disabled={blocked||!reviewReady||unchangedReview(card,reviewValue)} onClick={()=>submit("review",reviewValue)}>{busy?"Saving…":card.review?"Save updated review":"Save and next"}</button></div>
          {card.review&&<button className="quiet" onClick={()=>{localStorage.removeItem(activeDraftKey);const saved=restoreForm(card);setDecision(saved.decision);setReason(saved.reason);setLanguageMatch(saved.languageMatch);setClarity(saved.clarity);setEditing(false);}}>Cancel changes and keep submitted review</button>}
        </>}
        <div className="navigation"><button className="secondary" disabled={index<=0||busy||!!pending} onClick={()=>{setNotice("");setIndex(index-1);}}>Back</button><span className="mini">No typing needed</span></div>
      </>}
      <p className={`sync ${pending?"pending":error?"error":""}`} role="status"><span className="dot" aria-hidden="true"/>{pending?"Response waiting to sync — keep this page open or return to retry.":error?"Connection needs attention.":"All submitted responses synced to cloud."}</p>
      {pending&&<button className="quiet" disabled={busy} onClick={()=>void send(pending)}>Sync saved response</button>}
      <button className="quiet" onClick={exportMine}>Download my saved answers</button>
      <footer className="footer">{localPreview?"Preview running on this laptop. The published version will use cloud hosting and storage.":"Your personal link works independently of the laptop. Keep the link private. Progress resumes from cloud storage when you return."}</footer>
    </>}
  </main>;
}
