import {NextRequest,NextResponse} from "next/server";
import {accountRequest} from "@/lib/account-service";
export const dynamic="force-dynamic";
export async function POST(req:NextRequest){
 const origin=req.headers.get("origin"),expected=process.env.NEXTAUTH_URL;
 if(!origin||!expected||origin!==new URL(expected).origin)return NextResponse.json({detail:"Invalid origin"},{status:403});
 if(!req.headers.get("content-type")?.startsWith("application/json"))return NextResponse.json({detail:"JSON required"},{status:415});
 try{
 const raw=await req.text();
 if(Buffer.byteLength(raw)>4096)return NextResponse.json({detail:"Request too large"},{status:413});
 const body=JSON.parse(raw);
 if(typeof body.email!=="string"||typeof body.password!=="string"||typeof body.name!=="string")return NextResponse.json({detail:"Enter name, email and password."},{status:422});
 const result=await accountRequest("signup",{email:body.email,name:body.name,password:body.password});
 return NextResponse.json(result.account?{created:true}:{detail:result.detail},{status:result.status,headers:{"Cache-Control":"no-store"}});
 } catch{return NextResponse.json({detail:"Invalid signup request."},{status:400});}
}
