import { NextResponse } from "next/server";
export const dynamic = "force-dynamic";
export async function GET(){
 try {
  const response=await fetch((process.env.BACKEND_URL||"http://127.0.0.1:8000")+"/health",{cache:"no-store",signal:AbortSignal.timeout(8000)});
  const health=await response.json();
  if(!response.ok||!health.database||!health.cache||!health.model)throw Error("Not ready");
  return NextResponse.json({status:"ok",database:true,cache:true,model:health.model,schema_version:health.schema_version},{headers:{"Cache-Control":"no-store"}});
 }catch{return NextResponse.json({status:"not ready"},{status:503,headers:{"Cache-Control":"no-store"}})}
}
