// Editable presentation source. Requires the bundled @oai/artifact-tool runtime.
import fs from 'node:fs/promises';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';

const args = process.argv.slice(2);
function option(name) { const i=args.indexOf(name); return i<0 ? undefined : args[i+1]; }
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const modules=option('--modules');
const skill=option('--skill');
const runtimePython=option('--python');
const final=args.includes('--final');
const analysisSource=args.includes('--expanded')?'results/a4_expanded':'results/a4';
const outputStem=option('--output-stem')??(args.includes('--expanded')?'Anchor_Investor_Pitch_Expanded':'Anchor_Investor_Pitch');
if(!/^[A-Za-z0-9_-]+$/.test(outputStem)) throw new Error('Use a plain filename for --output-stem');
if(!modules || !skill || !runtimePython) throw new Error('Supply --modules, --skill and --python from the configured artifact runtime');
process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES=modules;
const {Presentation,PresentationFile,registerPdfFontFace}=await import(pathToFileURL(path.join(modules,'@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const fontDir=option('--font-dir')??'C:/Windows/Fonts';
for (const [file,weight,style] of [['arial.ttf',400,'normal'],['arialbd.ttf',700,'normal'],['ariali.ttf',400,'italic'],['arialbi.ttf',700,'italic']]) {
 registerPdfFontFace({family:'Arial',weight,style,source:new Uint8Array(await fs.readFile(path.join(fontDir,file)))});
}
const analysis=JSON.parse(await fs.readFile(path.join(root,analysisSource,'analysis.json'),'utf8'));
const human=JSON.parse(await fs.readFile(path.join(root,'results/a4_closeout/human_evaluation.json'),'utf8'));
const costs=JSON.parse(await fs.readFile(path.join(root,'results/a4/cost_plan.json'),'utf8'));
if(final && analysis.status!=='complete_limited_comparison') throw new Error('Final deck requires complete observations');
const tmp=path.join(root,'tmp/a4-pitch'); const out=path.join(root,'submission/a4');
await fs.mkdir(tmp,{recursive:true}); await fs.mkdir(out,{recursive:true});
const deck=Presentation.create({slideSize:{width:1280,height:720}});
const ink='#173E35',muted='#49665E',paper='#F7FAF7',teal='#167A63',gold='#B67B36';
function text(slide,content,x,y,w,h,size='22pt',bold=false,color=ink) {
 const shape=slide.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 shape.text=[{run:content,style:{typeface:'Arial',fontSize:size,bold,color}}];
 shape.text.style={verticalAlignment:'top',wrap:'word',insets:0};
 return shape;
}
function page(title,notes,seconds=0) {
 const slide=deck.slides.add(); slide.background.fill=paper;
 text(slide,title,72,52,1136,76,'32pt',true);
 slide.speakerNotes.text=`Suggested speaking time: ${seconds} seconds.\n${notes}`;
 text(slide,`${deck.slides.items.length}`,1160,669,40,24,'12pt',false,muted);
 return slide;
}
function paras(slide,values,{x=72,y=175,w=1080,size='23pt',gap=96}={}) {
 values.forEach((value,i)=>text(slide,value,x,y+i*gap,w,gap-12,size,false,ink));
}
function table(slide,values,{left=72,top=170,width=1136,height=400,size='19pt',header=true}={}) {
 const native=slide.tables.add({rows:values.length,columns:values[0].length,left,top,width,height,values});
 native.styleOptions={headerRow:false,bandedRows:false};
 native.borders.assign({fill:'#D5E2DA',width:1,style:'solid'});
 for(let r=0;r<values.length;r++) for(let c=0;c<values[0].length;c++) {
   const cell=native.getCell(r,c);
   cell.fill=header&&r===0 ? ink : paper;
   cell.value=[{run:String(values[r][c]),style:{typeface:'Arial',fontSize:size,bold:header&&r===0,color:header&&r===0?'#FFFFFF':ink}}];
 }
 return native;
}
const durations=[15,35,35,40,40,35,25,45,30,0];
{
 const s=deck.slides.add(); s.background.fill=ink;
 text(s,'Anchor',72,175,1100,130,'64pt',true,'#FFFFFF');
 text(s,'Your instructions, remembered.',76,335,1100,76,'30pt',false,'#D8E9DF');
 text(s,'Multilingual coordination assistant · R&D Product',76,565,1100,44,'18pt',false,'#D8E9DF');
 s.speakerNotes.text=`Suggested speaking time: ${durations[0]} seconds. Anchor keeps confirmed instructions visible and checks actions in code. This pitch describes a limited evaluated product, not a validated long-memory claim.`;
}
{
 const s=page('Rules have a lifetime','Fictional example, not a user study. Explain that recalling the manager is insufficient: negation, duration and revocation must survive. No customer or revenue statistics are claimed.',durations[1]);
 text(s,'“Do not CC the manager today.”',72,185,1120,130,'40pt',true);
 paras(s,['A useful assistant preserves the negation and its time limit.','Tomorrow, the same restriction must stop applying.','A correction must replace the old rule, and the person must see what was saved.'],{y:370,size:'23pt',gap:83});
}
{
 const s=page('Language proposes; people and code decide','Source: docs/A4_ARCHITECTURE.md; app/memory, app/agent and app/api. The user confirms a rule. Python calculates dates, selects active rows and guards proposed actions. Email approval stores a draft and sends nothing.',durations[2]);
 table(s,[['Step','Responsible component'],['Understand the message','Local model: structured interpretation'],['Confirm the remembered rule','Person: inspect source and validity'],['Check an action','Python: schema, time and active rules'],['Approve an email draft','Person + approval-time rule recheck']],{height:420,size:'21pt'});
}
{
 const s=page('A visible workflow','Use the live app to show a confirmed rule, guarded draft, saved task and reminder. Also show an ambiguous time or forwarded command. A prior model routing error prompted an explicit Action request option; the frozen prompts were not tuned. Screenshot is an actual local UI, not a mockup.',durations[3]);
 const screenshot=path.join(root,'submission/a4/assets/product.jpg');
 try { const bytes=new Uint8Array(await fs.readFile(screenshot)); s.images.add({blob:bytes,contentType:'image/jpeg',alt:'Actual local Anchor application',fit:'contain',position:{left:650,top:163,width:558,height:445}}); }
 catch(error) { if(final) throw new Error('Final deck needs the actual verified product screenshot'); text(s,'Local product preview\nhttp://127.0.0.1:8502',665,250,520,150,'24pt'); }
 paras(s,['Read the saved source and expiry.','Request an action explicitly.','Review recipients before approval.','Inspect the actual call log.'],{x:72,y:185,w:520,gap:105,size:'22pt'});
}
{
 const s=page('Measured component evidence',`Source: ${analysisSource}/analysis.json and scripts/analyze_a4.py. Bars are exact accuracy on accepted short cases. A0 omits ledger context and A1 includes it; both retain the same guard. These data do not establish retention after conversation compaction. Split SD is case variation, not repeated generation seeds.`,durations[4]);
 const main=analysis.summaries.filter(r=>r.language==='all');
 // A chart workbook stores Excel numbers. Keep full scores in the CSV and
 // round only this display snapshot so repeating fractions remain portable.
 const values=['E0','E2','A0','A1'].map(v=>Number((main.find(r=>r.variant===v)?.primary_micro??0).toFixed(6)));
 s.speakerNotes.text+='\nChart workbook values are rounded to six decimal places. Full precision remains in the cited analysis CSV.';
 s.charts.add('bar',{position:{left:72,top:175,width:725,height:380},categories:['Extractor E0','Extractor E2','Agent A0','Agent A1'],
  series:[{name:'Exact accuracy',values,fill:teal}],barOptions:{direction:'column',grouping:'clustered'},hasLegend:false,
  xAxis:{textStyle:{typeface:'Arial',fontSize:'17pt',fill:ink},majorGridlines:null},
  yAxis:{min:0,max:1,numberFormatCode:'0%',textStyle:{typeface:'Arial',fontSize:'16pt',fill:muted},majorGridlines:{fill:'#D5E2DA',width:1}},
  dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.0%',textStyle:{typeface:'Arial',fontSize:'17pt',fill:ink,bold:true}},chartFill:paper,plotAreaFill:paper});
 const extraction=main.find(r=>r.component==='extraction'&&r.variant==='E2');
 const agent=main.find(r=>r.component==='agent'&&r.variant==='A1');
 text(s,`${extraction?.n??0} extraction cases\n${agent?.n??0} agent cases\n\n${args.includes('--expanded')?'Actual accepted checks by all three members':'Actual accepted checks by Zaeem and Musa'}`,845,185,345,275,'23pt',true);
 text(s,final?`Limited accepted subset. Two reviewers rated ${human.outputs} actual drafts; held-out memory study unfinished.`:'BUILD PREVIEW: inference is still running; these bars are incomplete.',72,595,1136,62,'18pt',false,gold);
}
{
 const s=page('First users and business model','Market and adoption statements are hypotheses, not measured demand or sales. A paid offer depends on validated usefulness and support/inference costs. No TAM or paying-customer number is invented.',durations[5]);
 paras(s,['First users: small teams coordinating work in English and Urdu.','Initial offer: an inspectable workspace for recurring rules, drafts and reminders.','Adoption hypothesis: supervised team pilots, then direct team subscriptions.','Pricing remains unvalidated. There is no claimed paid traction or revenue.'],{y:175,gap:110,size:'24pt'});
}
{
 const s=page('Alternatives and tradeoffs','This compares workflow categories, not an unverified feature audit of named commercial products. Sources for Anchor behavior are the repository, accepted-case results and product runbook.',durations[6]);
 table(s,[['Alternative','Strength','Tradeoff'],['Manual notes and task lists','Person controls the record','Person must apply expiry and conflicts'],['Model-only conversation','Flexible language interaction','Rule state and proposals need checking'],['Anchor ledger and guard','Visible confirmation and code checks','Restricted tools; CPU latency; incomplete memory evidence']],{height:420,size:'20pt'});
}
{
 const s=page('Running costs and the pilot request',`Source: results/a4/cost_plan.json, scripts/capture_a4_environment.py and https://www.runpod.io/pricing (checked at the recorded timestamp). Quantities are planning assumptions; no account, purchase, funding award or GPU benchmark is claimed. Excludes ${costs.excludes.join(', ')}.`,durations[7]);
 text(s,`US$${costs.funding_request}`,72,170,620,100,'52pt',true);
 text(s,'Proposed compute and storage pilot',76,287,1070,55,'25pt');
 const a=costs.assumptions;
 paras(s,[`${a.months*a.gpu_hours_per_month} A40 GPU hours plus storage allowances over ${a.months} months.`,
  `GPU US$${costs.gpu_budget} · network storage US$${costs.network_budget} · disk allowance US$${costs.container_budget}.`,
  'Current local metered model API fee: US$0. Equipment, electricity and internet costs are unmeasured.',
  'A planning request only. Paid resources require explicit approval.'],{y:375,gap:68,size:'20pt'});
}
{
 const s=page('Team and evidence gates','The registered group follows Assignment 3. The final analysis uses Zaeem and Musa under the latest owner instruction; Abdullah\'s authentic records are preserved as history. Implementation and writing were Codex-assisted; contribution percentages and student-authored commits are not invented. The remaining research evidence and public deployment requirements must be disclosed.',durations[8]);
 paras(s,['Muhammad Zaeem · 23i-0684','Muhammad Abdullah Masood · 23i-0756','Muhammad Musa Khan · 23i-0526'],{y:170,gap:60,size:'23pt'});
 text(s,`Final data cohort: Zaeem and Musa. Both rated ${human.outputs} drafts. Correctness agreement: ${(100*human.agreement.correctness.agreement).toFixed(1)}%; kappa ${human.agreement.correctness.kappa.toFixed(2)}.`,72,395,1136,88,'20pt');
 text(s,'Remaining: held-out memory research, assessment access and genuine member code review/viva.',72,515,1136,100,'23pt',true);
 s.speakerNotes.text+=`\nSource: results/a4_closeout/human_evaluation.json. Exact correctness/groundedness/clarity agreement is ${Object.values(human.agreement).map(x=>(100*x.agreement).toFixed(1)+'%').join(', ')}. Concentrated ratings give zero chance-corrected kappa; this small selected sample does not establish general reliability. Actual events are preserved.`;
}
{
 const s=page('Lean Canvas · updated appendix','Hypotheses are explicitly distinguished from implemented features and measured evidence. This appendix is not an additional human review form.',0);
 table(s,[
 ['PROBLEM\nRecurring rules lose scope.\nCorrections can conflict.\nUsers cannot inspect memory.','SOLUTION\nConfirmed visible ledger.\nCode-based expiry and guard.\nDraft approval and reminders.','UNIQUE VALUE\nInspect what was saved\nand how it affects an action.'],
 ['CUSTOMERS\nSmall bilingual teams.\nPilot demand is unvalidated.','CHANNELS\nSupervised pilots and\ndirect team outreach\n(proposed, not performed).','REVENUE\nWorkspace subscription\nhypothesis. Price and\nwillingness to pay untested.'],
 ['COSTS\nLocal inference equipment;\noptional compute/storage.\nSupport cost unmeasured.','KEY METRICS\nExact task success, field F1,\nlatency and failure rates.\nMemory evidence incomplete.','ADVANTAGE\nExplicit rule state and\nreproducible local evidence.\nNo proven market moat.']
 ],{top:155,height:485,size:'17pt',header:false});
}
const expectedSeconds=durations.reduce((a,b)=>a+b,0);
await fs.writeFile(path.join(tmp,'content-inspection.ndjson'),(await deck.inspect({kind:'slide,textbox,shape,table,chart,notes',maxChars:100000})).ndjson);
for(const [i,s] of deck.slides.items.entries()) {
 const blob=await deck.export({slide:s,format:'png',scale:1});
 await fs.writeFile(path.join(tmp,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));
}
const candidate=path.join(tmp,'candidate.pptx');
await(await PresentationFile.exportPptx(deck)).save(candidate);
if(final) {
 const {finalizePresentation}=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
 await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:path.join(out,`${outputStem}.pptx`),
  explicitTotalSlideCount:10,pythonExecutable:runtimePython,
  integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-heading-fit',
   '--require-native-table-slide','3','--require-native-table-slide','7','--require-native-table-slide','10'],
  requiredNativeTableOwnerSlides:[3,7,10],requiredNativeChartOwnerSlides:[5],materializeLiteralChartWorkbooks:true,
  fontPolicy:{basis:'design',families:['Arial']},verifyArtifactToolImport:true,receiptPath:path.join(tmp,`${outputStem}.validation.json`)});
 const pdf=spawnSync(runtimePython,[path.join(root,'scripts/export_a4_pitch_pdf.py'),
  '--input-dir',tmp,'--output',path.join(out,`${outputStem}.pdf`)],{encoding:'utf8'});
 if(pdf.status!==0) throw new Error(`PDF snapshot export failed: ${pdf.stdout}\n${pdf.stderr}`);
}
await fs.writeFile(path.join(root,'results/a4/pitch_build.json'),JSON.stringify({slide_count:deck.slides.items.length,
 planned_speaking_seconds:expectedSeconds,analysis_status:analysis.status,analysis_source:analysisSource,freeze_sha256:analysis.freeze_sha256,final,delivery_route:'Local PPTX fallback: Spaces presentation creation/connect tools were unavailable',
 file:`${outputStem}.pptx`,pdf_file:`${outputStem}.pdf`,
 validation_receipt:`tmp/a4-pitch/${outputStem}.validation.json`,
 screenshot_is_actual_ui:true,canvas_slide:10,source:'scripts/build_a4_pitch.mjs',
 pdf_format:'Raster snapshots of first-party rendered slides; editable native objects remain in PPTX',
 pdf_fallback_reason:'Bundled vector exporter required an unavailable browser Worker when embedding the screenshot'},null,2)+'\n');
console.log(JSON.stringify({slides:deck.slides.items.length,planned_speaking_seconds:expectedSeconds,final,preview_directory:tmp}));
