import { getServerSession } from "next-auth";
import { NextRequest, NextResponse } from "next/server";
import { createHmac } from "node:crypto";
import { authOptions } from "@/lib/auth";
export const dynamic = "force-dynamic";
const allowedRead = new Set(["me","changes","audit","billing","model","organizations","team","team/identity"]);
const allowedWrite = new Set(["changes","organizations","billing/demo-upgrade","team/invite","team/accept","team/member","team/revoke-invite"]);
async function proxy(req:NextRequest, context:{params:Promise<{path:string[]}>}){
 const session=await getServerSession(authOptions);
 if(!session?.user?.id || !session.user.email) return NextResponse.json({detail:"Sign in required"},{status:401});
 const path=(await context.params).path.join("/");
 const ok=req.method==="GET"?allowedRead.has(path):allowedWrite.has(path)||/^changes\/\d+\/review$/.test(path);
 if(!ok)return NextResponse.json({detail:"Not found"},{status:404});
 if(req.method==="POST") {
   const origin=req.headers.get("origin"), expected=process.env.NEXTAUTH_URL;
   if(!origin||!expected||origin!==new URL(expected).origin)return NextResponse.json({detail:"Invalid origin"},{status:403});
   if(!req.headers.get("content-type")?.startsWith("application/json")) return NextResponse.json({detail:"JSON required"},{status:415});
 }
 const organization=req.nextUrl.searchParams.get("organization");
 if(organization!==null && (!/^\d{1,10}$/.test(organization)||Number(organization)<1||Number(organization)>2147483647)) return NextResponse.json({detail:"Invalid organization"},{status:400});
 const secret=process.env.SERVICE_SECRET;
 if(!secret||secret.length<32) return NextResponse.json({detail:"Server configuration incomplete"},{status:503});
 const payload=Buffer.from(JSON.stringify({sub:session.user.id,email:session.user.email,name:session.user.name,organization:organization===null?undefined:Number(organization),exp:Math.floor(Date.now()/1000)+60})).toString("base64url");
 const signature=createHmac("sha256",secret).update(payload).digest("hex");
 try {
   const body=req.method==="POST"?await req.text():undefined;
   if(body && Buffer.byteLength(body)>25000)return NextResponse.json({detail:"Request too large"},{status:413});
   const response=await fetch((process.env.BACKEND_URL||"http://localhost:8000")+"/v1/"+path,{method:req.method,headers:{"Content-Type":"application/json","X-Identity":payload+"."+signature},body,cache:"no-store",signal:AbortSignal.timeout(15000)});
   return NextResponse.json(await response.json(),{status:response.status,headers:{"Cache-Control":"no-store"}});
 } catch {return NextResponse.json({detail:"Service unavailable. Please retry."},{status:503});}
}
export {proxy as GET,proxy as POST};
