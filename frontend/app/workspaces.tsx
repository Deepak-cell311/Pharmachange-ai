"use client";
import {FormEvent,useCallback,useEffect,useRef,useState} from "react";
import Dashboard from "./dashboard";
import {JoinTeam,ManageTeam} from "./team";

import {workspaceApi,type Organization,type Catalog} from "@/lib/workspaces";
export default function Workspaces({user}:{user:string}){
 const [catalog,setCatalog]=useState<Catalog|undefined>(),[active,setActive]=useState<Organization|undefined>();
 const [name,setName]=useState(""),[creating,setCreating]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const refreshSequence=useRef(0);
 const refresh=useCallback(async()=>{
  const sequence=++refreshSequence.current;
  const result=await workspaceApi<Catalog>("organizations");
  if(sequence===refreshSequence.current){
   setCatalog(result);
   setActive(current=>current?result.organizations.find(o=>o.id===current.id):undefined);
  }
  return result;
 },[]);
 useEffect(()=>{
  const revalidate=()=>{if(document.visibilityState==="visible")refresh().catch(e=>setError(e.message))};
  revalidate();
  window.addEventListener("focus",revalidate);document.addEventListener("visibilitychange",revalidate);
  return ()=>{window.removeEventListener("focus",revalidate);document.removeEventListener("visibilitychange",revalidate)}
 },[refresh]);
 async function create(e:FormEvent){
  e.preventDefault();setBusy(true);setError("");
  try{
   const org=await workspaceApi<Organization>("organizations",{name});
   setCatalog(prev=>({eligible:true,organizations:[...(prev?.organizations??[]),org]}));
   setActive(org);setName("");setCreating(false);
   await refresh();
  }catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 return <>
 {catalog?.eligible&&<section className="tenant-bar" aria-label="Workspace selection">
  <label>Working in
   <select aria-label="Select workspace" value={active?.id??"personal"} onChange={e=>{setActive(catalog.organizations.find(o=>String(o.id)===e.target.value));setError("");refresh().catch(e=>setError(e.message))}}>
    <option value="personal">Personal workspace</option>
    {catalog.organizations.map(o=><option key={o.id} value={o.id}>{o.name} ({o.role})</option>)}
   </select>
  </label>
  <button className="button secondary" onClick={()=>setCreating(v=>!v)}>{creating?"Cancel":"+ Create organization"}</button>
  {creating&&<form onSubmit={create}><label>Organization name<input autoFocus required minLength={2} maxLength={120} value={name} onChange={e=>setName(e.target.value)} placeholder="Fictional organization"/></label><button className="button" disabled={busy}>{busy?"Creating…":"Create"}</button></form>}
  <small>Personal and organization records stay separate. Use fictional data only.</small>
 </section>}
 {catalog?.eligible&&!active&&<JoinTeam onJoined={async org=>{const result=await refresh();setActive(result.organizations.find(o=>o.id===org.id))}}/>}
 {active?.role==="admin"&&<ManageTeam key={"team-"+active.id} organization={active}/>}
 {error&&<div role="alert" className="tenant-error alert">{error}</div>}
 <Dashboard key={"dashboard-"+(active?.id??"personal")+"-"+(active?.role??"admin")} user={user} organization={active} />
 </>;
}
