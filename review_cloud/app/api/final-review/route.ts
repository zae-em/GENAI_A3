import {env} from "cloudflare:workers";
import batchJson from "../../data/final-review-batch.json";
import {finalState,identify,saveFinal,type FinalBatch} from "@/lib/final-review";
import {ReviewError} from "@/lib/review-service";

const batch=batchJson as unknown as FinalBatch;
export const dynamic="force-dynamic";
async function handle(request:Request,save:boolean){
  try {
    if(!env.DB)throw new ReviewError(503,"Cloud storage is unavailable.");
    const member=await identify(request,env.REVIEW_TOKEN_HASHES,batch);
    if(save){
      const text=await request.text();
      if(text.length>16000)throw new ReviewError(413,"Response is too large.");
      let body:unknown;try{body=JSON.parse(text);}catch{throw new ReviewError(400,"Unreadable response.");}
      await saveFinal(env.DB,batch,member,body);
    }
    return Response.json(await finalState(env.DB,batch,member),{headers:{"Cache-Control":"private, no-store","Vary":"Authorization","Referrer-Policy":"no-referrer"}});
  }catch(error){
    return Response.json({error:error instanceof ReviewError?error.message:"Save is not confirmed. Retry when the connection returns."},
      {status:error instanceof ReviewError?error.status:503,headers:{"Cache-Control":"no-store"}});
  }
}
export const GET=(request:Request)=>handle(request,false);
export const POST=(request:Request)=>handle(request,true);
