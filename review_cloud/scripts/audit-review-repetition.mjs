import {readFileSync, writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const batch=JSON.parse(readFileSync(new URL('../app/data/review-batch.json',import.meta.url),'utf8'));
const groups=new Map();
for(const card of batch.cases){
  const input={component:card.component,language:card.language,source:card.source,now:card.now,ledger:card.ledger,history:card.history??[],probes:card.probes??[]};
  const key=createHash('sha256').update(JSON.stringify(input)).digest('hex');
  groups.set(key,[...(groups.get(key)??[]),card.id]);
}
const report={exact_input_duplicates:[...groups.values()].filter(ids=>ids.length>1),memory:batch.cases.filter(c=>c.component==='memory').map(card=>{
  const messages=new Map();
  for(const turn of card.history??[]){const key=turn.role+'\n'+turn.content;messages.set(key,(messages.get(key)??0)+1);}
  return {id:card.id,turns:card.history.length,unique_message_texts:messages.size,repeated_occurrences:card.history.length-messages.size};
}),dataset_changed:false};
writeFileSync(new URL('../../results/review_repetition_audit.json',import.meta.url),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report,null,2));
