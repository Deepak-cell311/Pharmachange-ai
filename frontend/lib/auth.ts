import type { NextAuthOptions } from "next-auth";
import Google from "next-auth/providers/google";
import Credentials from "next-auth/providers/credentials";
import { randomUUID } from "node:crypto";
import { accountRequest } from "@/lib/account-service";
export const demoEnabled = process.env.DEMO_MODE === "true";
export const publicDemo = process.env.PUBLIC_DEMO_MODE === "true";
export const googleEnabled = !!(process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET);
// Limit anonymous demo workspace creation per running instance. Full production
// deployment requires shared, per-client rate limiting and retention controls.
let guestWindowStart=0, guestCount=0;
function allowGuest(){const now=Date.now();if(now-guestWindowStart>=600000){guestWindowStart=now;guestCount=0;}if(guestCount>=40)return false;guestCount++;return true;}
const providers: NextAuthOptions["providers"] = [];
providers.push(Credentials({
 id:"account",name:"Email and password",credentials:{email:{label:"Email",type:"email"},password:{label:"Password",type:"password"}},
 async authorize(credentials){ if(!credentials?.email||!credentials.password||credentials.email.length>254||credentials.password.length>128)return null; const result=await accountRequest("login",{email:credentials.email,password:credentials.password}); return result.account??null; }
}));
if (googleEnabled) providers.push(Google({clientId:process.env.GOOGLE_CLIENT_ID!,clientSecret:process.env.GOOGLE_CLIENT_SECRET!}));
if (demoEnabled) providers.push(Credentials({
 id:"demo",name:"Local demo",credentials:{code:{label:"Demo",type:"text"}},
 async authorize(credentials){ if(credentials?.code !== "demo" || (publicDemo && !allowGuest())) return null; const id=publicDemo ? "guest-"+randomUUID() : "local-demo"; return {id,email:id+"@example.invalid",name:publicDemo?"Guest demo workspace":"Demo workspace"}; }
}));
export const authOptions:NextAuthOptions = {
 providers, secret:process.env.NEXTAUTH_SECRET, session:{strategy:"jwt",maxAge:8*60*60},
 pages:{signIn:"/"},
 callbacks:{
   async signIn({account,profile}) { return account?.provider !== "google" || (profile as {email_verified?:boolean})?.email_verified === true; },
   async jwt({token,user,account}) { if(user && account) token.sub=account.provider+":"+account.providerAccountId; return token; },
   async session({session,token}) { if(session.user && token.sub) session.user.id=token.sub; return session; }
 }
};
