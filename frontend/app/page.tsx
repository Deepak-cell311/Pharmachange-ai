import {getServerSession} from "next-auth";
import {authOptions,demoEnabled,googleEnabled,publicDemo} from "@/lib/auth";
import Login from "./login";
import Workspaces from "./workspaces";
export const dynamic="force-dynamic";
export default async function Page(){
 const session=await getServerSession(authOptions);
 return session?.user ? <Workspaces user={session.user.name||session.user.email||"Customer"} /> : <Login demo={demoEnabled} google={googleEnabled} publicDemo={publicDemo}/>;
}
