import {createHmac} from "node:crypto";
type Account={id:string,email:string,name:string,email_verified:boolean};
export async function accountRequest(action:"signup"|"login", data:{email:string,password:string,name?:string}):Promise<{status:number,account?:Account,detail?:string}>{
 const secret=process.env.SERVICE_SECRET;
 if(!secret||secret.length<32)return {status:503,detail:"Authentication unavailable."};
 const payload=Buffer.from(JSON.stringify({sub:"internal:account-auth",email:"service@example.invalid",exp:Math.floor(Date.now()/1000)+60})).toString("base64url");
 const token=payload+"."+createHmac("sha256",secret).update(payload).digest("hex");
 try{
 const r=await fetch((process.env.BACKEND_URL||"http://127.0.0.1:8000")+"/v1/auth/"+action,{method:"POST",headers:{"Content-Type":"application/json","X-Identity":token},body:JSON.stringify(data),cache:"no-store",signal:AbortSignal.timeout(15000)});
 const response=await r.json();
 if(!r.ok)return {status:r.status,detail:typeof response.detail==="string"?response.detail:"Check your account details."};
 return {status:r.status,account:response};
 }catch{return {status:503,detail:"Authentication unavailable. Try again shortly."};}
}
