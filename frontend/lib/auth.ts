import type { NextAuthOptions } from "next-auth";
import Google from "next-auth/providers/google";
import Credentials from "next-auth/providers/credentials";
export const demoEnabled = process.env.DEMO_MODE === "true";
export const googleEnabled = !!(process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET);
const providers: NextAuthOptions["providers"] = [];
if (googleEnabled) providers.push(Google({clientId:process.env.GOOGLE_CLIENT_ID!,clientSecret:process.env.GOOGLE_CLIENT_SECRET!}));
if (demoEnabled) providers.push(Credentials({
 id:"demo",name:"Local demo",credentials:{code:{label:"Demo",type:"text"}},
 async authorize(credentials){ if(credentials?.code !== "demo") return null; return {id:"local-demo",email:"demo@example.invalid",name:"Demo workspace"}; }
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
