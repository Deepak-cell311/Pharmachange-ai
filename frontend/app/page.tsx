import {getServerSession} from "next-auth";
import {authOptions,demoEnabled,googleEnabled} from "@/lib/auth";
import Login from "./login";
import Dashboard from "./dashboard";
export const dynamic="force-dynamic";
export default async function Page(){
 const session=await getServerSession(authOptions);
 return session?.user ? <Dashboard user={session.user.name||session.user.email||"Customer"} /> : <Login demo={demoEnabled} google={googleEnabled}/>;
}
