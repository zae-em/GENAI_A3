type Probe = {id:string;options:{id:string}[]};

export function memoryStepIssue(probes:Probe[],answers:Record<string,string>,reader:string){
  if(!["yes","no"].includes(reader))return {question:null,message:"Choose whether you can personally read this language above the questions. Your answers are kept."};
  const question=probes.findIndex(probe=>!probe.options.some(option=>option.id===answers[probe.id]));
  return question<0?null:{question,message:`Question ${question+1} still needs your answer. Your other answers are kept.`};
}
