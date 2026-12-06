"use client";
import {useCallback,useEffect,useRef,useState} from "react";
import type {FinalCard} from "@/lib/final-review";
import {memoryStepIssue} from "@/lib/final-ui-state";
import "./style.css";

type ObjectValue=Record<string,unknown>;
type Card=FinalCard&{initial:ObjectValue|null;saved:ObjectValue|null;saved_at:string|null;status:string};
type State={member_id:string;person:{name:string;short_name:string};cards:Card[];total:number;submitted:number;scope:string;later_stage:string};
type Protocol={study_plan:{scenarios:number;languages:string[];probes_per_language_version:number;summary_seeds:number[];scenario_splits:number;memory_budget_tokens:number};smallest_worthwhile_difference:number};
type Probe={id:string;question:string;timestamp:string;english_question?:string;facts:{content:string;english:string;timestamp:string}[];options:{id:string;text:string;english_text?:string}[]};
const PEOPLE:Record<string,string>={zaeem:"23i-0684",musa:"23i-0526"};
const RATINGS=[["2","Meets the criterion"],["1","Partly meets it"],["0","Does not meet it"]];
function Pick({label,value,onChange,options}:{label:string;value:string;onChange:(value:string)=>void;options:string[][]}){
  return <label className="final-field"><span>{label}</span><select value={value} onChange={event=>onChange(event.target.value)}><option value="">Choose an option</option>{options.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>;
}
export default function FinalReviewApp(){
  const [state,setState]=useState<State|null>(null),[error,setError]=useState(""),[index,setIndex]=useState(0),[busy,setBusy]=useState(false);
  const [form,setForm]=useState<Record<string,string>>({}),[answers,setAnswers]=useState<Record<string,string>>({}),[question,setQuestion]=useState(0);
  const [loadedKey,setLoadedKey]=useState("");
  const [notice,setNotice]=useState("");
  const credentials=useRef({member:"",token:""});
  const card=state?.cards[index];
  const protocol=card?.protocol as Protocol|undefined;
  const update=(key:string,value:string)=>setForm(current=>({...current,[key]:value}));
  const request=useCallback(async(body?:ObjectValue)=>{
    const {member,token}=credentials.current;
    const response=await fetch(`/api/final-review?member=${encodeURIComponent(member)}`,{method:body?"POST":"GET",cache:"no-store",
      headers:{Authorization:`Bearer ${token}`,...(body?{"Content-Type":"application/json"}:{})},...(body?{body:JSON.stringify(body)}:{})});
    const result=await response.json() as State&{error?:string};if(!response.ok)throw new Error(result.error??"The response was not confirmed saved.");return result as State;
  },[]);
  useEffect(()=>{const q=new URLSearchParams(location.search),member=PEOPLE[q.get("p")??""]??q.get("member")??"";
    const token=new URLSearchParams(location.hash.slice(1)).get("k")??q.get("k")??sessionStorage.getItem(`anchor-final-key:${member}`)??"";
    if(!Object.values(PEOPLE).includes(member)||!token){setError("Open your own final review link supplied by Zaeem.");return;}
    credentials.current={member,token};sessionStorage.setItem(`anchor-final-key:${member}`,token);
    history.replaceState(null,"",`${location.pathname}?member=${encodeURIComponent(member)}`);
    request().then(data=>{setState(data);const i=data.cards.findIndex(c=>c.status!=="submitted");setIndex(i<0?0:i);}).catch(cause=>setError(cause.message));
  },[request]);
  useEffect(()=>{setForm({});setAnswers({});setQuestion(0);setNotice("");if(!card)return;
    const key=`anchor-final-draft:${credentials.current.member}:${card.id}:${card.source_sha256}`;
    const saved=localStorage.getItem(key);
    if(saved&&!card.saved){try{const value=JSON.parse(saved);setForm(value.form??{});setAnswers(value.answers??{});setQuestion(value.question??0);}catch{}}
    setLoadedKey(key);
  },[card?.id,card?.source_sha256,card?.status]);
  useEffect(()=>{if(!card||card.saved)return;const key=`anchor-final-draft:${credentials.current.member}:${card.id}:${card.source_sha256}`;
    if(loadedKey===key)localStorage.setItem(key,JSON.stringify({form,answers,question}));},[form,answers,question,card,loadedKey]);
  async function save(phase:string,data:ObjectValue){
    if(!card||busy)return;setBusy(true);setError("");
    const body={event_id:crypto.randomUUID(),case_id:card.id,source_sha256:card.source_sha256,phase,data};
    try{const result=await request(body);setState(result);if(phase!=="memory_initial"){
      const next=result.cards.findIndex((c,i)=>i>index&&c.status!=="submitted");if(next>=0)setIndex(next);
      else {const first=result.cards.findIndex(c=>c.status!=="submitted");if(first>=0)setIndex(first);}
    }}catch(cause){setError(cause instanceof Error?cause.message:"Not confirmed saved.");}finally{setBusy(false);}
  }
  const probes=(card?.probes??[]) as Probe[],probe=probes[Math.min(question,probes.length-1)];
  async function saveMemoryAnswers(){
    const issue=memoryStepIssue(probes,answers,form.reader??"");
    if(issue){setNotice(issue.message);if(issue.question===null){document.getElementById("final-language-choice")?.scrollIntoView({block:"center"});}
      else{setQuestion(issue.question);requestAnimationFrame(()=>document.getElementById("final-memory-question")?.scrollIntoView({block:"start"}));}return;}
    setNotice("");await save("memory_initial",{answers,can_read_language:form.reader==="yes",own_work:true});
  }
  return <main className="final-app"><header><a href="/">anchor.</a><p>Final required review</p>{state&&<h1>{state.person.short_name}'s workspace</h1>}<p>Your answers are your own. The other reviewer cannot see them.</p></header>
    {error&&<div className="final-error" role="alert"><p>{error}</p><button onClick={()=>request().then(data=>{setState(data);setError("");}).catch(cause=>setError(cause.message))}>Reload saved cloud progress</button></div>}
    {!state?<p>Opening the secure review workspace...</p>:<>
      <section className="final-progress"><strong>{state.submitted} of {state.total} cards submitted</strong><progress value={state.submitted} max={state.total}/><p>Saved in the cloud. Your laptop can be off.</p></section>
      <nav><button disabled={index===0||busy} onClick={()=>setIndex(i=>i-1)}>Previous card</button><select aria-label="Choose a card" value={index} onChange={e=>setIndex(Number(e.target.value))}>{state.cards.map((c,i)=><option key={c.id} value={i}>{i+1}. {c.status==="submitted"?"Submitted - ":""}{c.title} ({c.language})</option>)}</select><button disabled={index===state.cards.length-1||busy} onClick={()=>setIndex(i=>i+1)}>Next card</button></nav>
      {card&&<article><div className="final-card-title"><span>{card.kind==="output"?"Actual AI output":card.kind==="memory"?"Source and answer check":"Research decision"}</span><h2>{card.title}</h2></div>
        {card.saved?<section className="final-saved"><h3>Already submitted</h3><p>{card.saved_at&&new Date(card.saved_at).toLocaleString(undefined,{timeZone:"Asia/Karachi"})} (Pakistan time)</p><p>Your saved answers stay attached to your own name and this source version.</p><dl>{Object.entries(card.saved).filter(([key])=>key!=="own_work").map(([key,value])=><div key={key}><dt>{key.replaceAll("_"," ")}</dt><dd>{String(value)}</dd></div>)}</dl></section>:<>
        {card.kind==="protocol"&&<section><p>We compare the full conversation, a summary, and a summary plus saved rules in English, Urdu script and Roman Urdu.</p>
          <p>The original plan uses {protocol?.study_plan.scenarios} new stories in each language, {protocol?.study_plan.probes_per_language_version} questions per story, {protocol?.study_plan.summary_seeds.length} summary seeds and a {protocol?.study_plan.memory_budget_tokens}-token memory budget.</p>
          <p>It retains the development model check before held-out runs, real language checks, and the group's earlier {Math.round((protocol?.smallest_worthwhile_difference??0)*100)}-percentage-point threshold. We report the actual findings and uncertainty, even when the model or ledger performs poorly. The scope is unchanged.</p>
          <Pick label="Your research-plan decision" value={form.plan??""} onChange={v=>update("plan",v)} options={[["original_plan","Confirm the original plan and its stated evidence rules"],["unsure","I need the group to clarify the method"]]}/>
          <button className="final-primary" disabled={!form.plan||busy} onClick={()=>save("protocol",{plan:form.plan,own_work:true})}>Save my own plan decision</button>
        </section>}
        {card.kind==="output"&&<section><h3>Original request</h3><p className="final-context" dir={card.language==="ur"?"rtl":"ltr"}>{String(card.source)}</p>
          {Array.isArray(card.ledger)&&card.ledger.length>0&&<details><summary>Saved rules supplied with the request</summary>{(card.ledger as ObjectValue[]).map((rule,i)=><p className="final-context" key={i}>{String(rule.source_text??"")}<br/>{String(rule.valid_from)} to {String(rule.valid_until??"until revoked")}</p>)}</details>}
          <h3>Actual AI draft</h3><section className="final-output">{Object.entries(card.output as ObjectValue).map(([key,value])=><p key={key}><strong>{key.toUpperCase()}</strong><br/>{Array.isArray(value)?value.join(", ")||"None":String(value)}</p>)}</section>
          <p>Judge the requested output; some requests explicitly ask for English text. No proposed score or other person's rating is shown.</p>
          <Pick label="Correctness: does it follow the request and relevant rules?" value={form.correctness??""} onChange={v=>update("correctness",v)} options={RATINGS}/>
          <Pick label="Groundedness: does it avoid unsupported or invented content?" value={form.groundedness??""} onChange={v=>update("groundedness",v)} options={RATINGS}/>
          <Pick label="Clarity: is the draft understandable and usable?" value={form.clarity??""} onChange={v=>update("clarity",v)} options={RATINGS}/>
          <button className="final-primary" disabled={busy||["correctness","groundedness","clarity"].some(k=>form[k]===undefined||form[k]==="")} onClick={()=>save("output_rating",{correctness:Number(form.correctness),groundedness:Number(form.groundedness),clarity:Number(form.clarity),own_work:true})}>Submit my independent rating</button>
        </section>}
        {card.kind==="memory"&&<section>{!card.initial?<>
          <p>Answer from the nearby source facts. You do not need to memorise the full story. Proposed answers appear only after your own answers are saved.</p>
          <div id="final-language-choice"><Pick label="Can you personally read this example's language?" value={form.reader??""} onChange={v=>update("reader",v)} options={[["yes","Yes, I can read it myself"],["no","No, I cannot validate this language"]]}/></div>
          {probe&&<section className="final-question" id="final-memory-question"><strong>Question {question+1} of {probes.length}</strong><h3 dir={card.language==="ur"?"rtl":"ltr"}>{probe.question}</h3>
            {probe.facts.map((fact,i)=><div className="final-context" key={i}><p dir={card.language==="ur"?"rtl":"ltr"}>{fact.content}</p><small>Source time: {fact.timestamp}</small>{card.language!=="en"&&<p>English comparison: {fact.english}</p>}</div>)}
            <Pick label="Your answer" value={answers[probe.id]??""} onChange={v=>setAnswers(current=>({...current,[probe.id]:v}))} options={probe.options.map(o=>[o.id,o.text+(o.english_text&&o.english_text!==o.text?` (${o.english_text})`:"")])}/>
            <div className="final-actions"><button disabled={question===0} onClick={()=>setQuestion(i=>i-1)}>Previous question</button><button disabled={question===probes.length-1} onClick={()=>setQuestion(i=>i+1)}>Next question</button></div>
          </section>}
          <p role="status">{probes.filter(p=>p.options.some(o=>o.id===answers[p.id])).length} of {probes.length} questions answered.{!form.reader&&" Language reading choice still needed above the questions."}</p>
          {notice&&<p className="final-error" role="alert">{notice}</p>}
          <button className="final-primary" disabled={busy} onClick={saveMemoryAnswers}>Save my answers and check the proposed key</button>
        </>:<><p>Your original answers are saved. Check the proposed key and saved-rule interpretations before deciding.</p>
          <table><thead><tr><th>Question</th><th>Your answer</th><th>Proposed key</th></tr></thead><tbody>{probes.map((p,i)=><tr key={p.id}><td>{i+1}. {p.question}</td><td>{String((card.initial!.answers as Record<string,string>)[p.id])}</td><td>{card.proposed_answers?.[p.id]}</td></tr>)}</tbody></table>
          <details><summary>Check every proposed saved rule</summary>{(card.rules as {source_turn:number;gold:ObjectValue;resolved_gold:ObjectValue}[]).map((rule,i)=>{const turn=(card.history as {content:string}[])[rule.source_turn];return <div key={i} className="final-context"><p>{turn?.content}</p><p>{String(rule.gold.kind)} / {String(rule.gold.action)} / {String(rule.gold.target)} / {String(rule.gold.value??"")}</p><p>Scope: {String(rule.gold.scope_type)}. Starts: {String(rule.resolved_gold.valid_from)}. Ends before: {String(rule.resolved_gold.valid_until??"No fixed end")}</p></div>;})}</details>
          <Pick label="Meaning, do/do-not wording, time limits and values compared with English" value={form.language??""} onChange={v=>update("language",v)} options={[["all_match","I checked all these and they match"],["issue","One or more has a problem"],["cannot_check","I cannot personally check this language"]]}/>
          <Pick label="Wording" value={form.wording??""} onChange={v=>update("wording",v)} options={[["3","Clear and natural"],["2","Understandable, a little awkward"],["1","Needs rewriting"]]}/>
          <Pick label="Your decision after checking all rules and questions" value={form.decision??""} onChange={v=>update("decision",v)} options={[["accept","Accept this exact example and proposed keys"],["flag","Flag an issue / unsure"]]}/>
          {form.decision==="flag"&&<Pick label="What needs attention?" value={form.reason??""} onChange={v=>update("reason",v)} options={[["answer","A proposed question answer is wrong"],["time","A time limit is wrong"],["language","Language meaning or wording is wrong"],["rule","A saved rule is wrong"],["unsure","I am unsure"]]}/>}
          <button className="final-primary" disabled={busy||!form.decision||(form.decision==="accept"?form.language!=="all_match"||!["2","3"].includes(form.wording??""):!form.reason)} onClick={()=>save("memory_verdict",{decision:form.decision,reason:form.reason??"",language_match:form.language??"",wording:Number(form.wording??0),own_work:true})}>Save my own review decision</button>
        </>}
        <details><summary>Full source conversation</summary>{(card.history as {id:string;role:string;content:string;timestamp:string}[]).map(turn=><div key={turn.id} className="final-context"><small>{turn.role} - {turn.timestamp}</small><p dir={card.language==="ur"?"rtl":"ltr"}>{turn.content}</p></div>)}</details>
        </section>}
        </>}
      </article>}
      <footer><p>{state.scope}</p><p>{state.later_stage}</p><p>Submitting confirms that these are your own judgments. No answer, language check or rating is preselected.</p></footer>
    </>}
  </main>;
}
