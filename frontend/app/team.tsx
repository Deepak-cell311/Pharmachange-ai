"use client";
import {FormEvent,useCallback,useEffect,useState} from "react";
import {workspaceApi,type Organization} from "@/lib/workspaces";
type Role=Organization["role"];
const roles:Role[]=["requester","reviewer","approver","auditor","admin"];
type Member={recipient:string,role:Role,self:boolean};
type Invite={id:number,recipient:string,role:Role,state:string,expires_at:string};
type Team={members:Member[],invitations:Invite[]};
export function JoinTeam({onJoined}:{onJoined:(org:Organization)=>Promise<void>}){
 const [reference,setReference]=useState(""),[token,setToken]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 useEffect(()=>{workspaceApi<{recipient:string}>("team/identity").then(v=>setReference(v.recipient)).catch(e=>setError(e.message))},[]);
 async function accept(e:FormEvent){e.preventDefault();setBusy(true);setError("");try{
  const org=await workspaceApi<Organization>("team/accept",{token:token.trim()});setToken("");await onJoined(org);
 }catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 return <details className="team-panel"><summary>Join an organization</summary>
 <p>Share your account reference privately with the organization administrator. It identifies your signed-in account, not your email address or password.</p>
 <label>My account reference<input readOnly value={reference} aria-label="My account reference" onFocus={e=>e.target.select()}/></label>
 <form onSubmit={accept}><label>Invitation token<input type="password" autoComplete="off" minLength={43} maxLength={43} required value={token} onChange={e=>setToken(e.target.value)}/></label><button className="button" disabled={busy}>Accept invitation</button></form>
 {error&&<p role="alert">{error}</p>}
 </details>
}
export function ManageTeam({organization}:{organization:Organization}){
 const [team,setTeam]=useState<Team>(),[recipient,setRecipient]=useState(""),[role,setRole]=useState<Role>("requester"),[token,setToken]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 const refresh=useCallback(async()=>setTeam(await workspaceApi<Team>("team",undefined,organization.id)),[organization.id]);
 useEffect(()=>{refresh().catch(e=>setError(e.message))},[refresh]);
 async function perform(action:()=>Promise<void>){setBusy(true);setError("");try{await action();await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 function issue(e:FormEvent){e.preventDefault();setToken("");void perform(async()=>{
  const result=await workspaceApi<{token:string}>("team/invite",{recipient:recipient.trim(),role},organization.id);
  setToken(result.token);setRecipient("");
 })}
 function change(member:Member,next:Role|null){if(next===member.role)return;
  if(!window.confirm(next===null?"Revoke this member's organization access?":"Change this member's role to "+next+"?"))return;
  void perform(async()=>{await workspaceApi("team/member",{recipient:member.recipient,role:next},organization.id)})
 }
 function revoke(id:number){void perform(async()=>{await workspaceApi("team/revoke-invite",{id},organization.id)})}
 return <details className="team-panel"><summary>Manage team members &amp; invitations</summary>
 <p>Invitations expire in 24 hours and work only for the intended signed-in account. No emails are sent. Share tokens privately; they are displayed only once.</p>
 <form onSubmit={issue}><label>Recipient account reference<input required maxLength={255} value={recipient} onChange={e=>setRecipient(e.target.value)} placeholder="account:… or google:…"/></label>
 <label>Assign role<select value={role} onChange={e=>setRole(e.target.value as Role)}>{roles.map(r=><option key={r}>{r}</option>)}</select></label><button className="button" disabled={busy}>Create invitation</button></form>
 {token&&<div className="alert"><label>One-time invitation token<input readOnly value={token} onFocus={e=>e.target.select()}/></label><button className="button secondary" onClick={()=>setToken("")}>Hide token</button></div>}
 {error&&<p role="alert">{error}</p>}
 <h3>Active members</h3>
 {team?.members.map(m=><div key={m.recipient} className="team-row"><span>{m.recipient}{m.self?" (you)":""}</span><select aria-label={"Role for "+m.recipient} value={m.role} disabled={busy||m.self} onChange={e=>change(m,e.target.value as Role)}>{roles.map(r=><option key={r}>{r}</option>)}</select><button className="button secondary" disabled={busy||m.self} onClick={()=>change(m,null)}>Revoke access</button></div>)}
 <h3>Invitation history</h3>
 {team?.invitations.length===0&&<p>No invitations yet.</p>}
 {team?.invitations.map(i=><div key={i.id} className="team-row"><span>{i.recipient} · {i.role} · {i.state} · expires {new Date(i.expires_at).toLocaleString()}</span>{i.state==="pending"&&<button className="button secondary" disabled={busy} onClick={()=>revoke(i.id)}>Revoke invitation</button>}</div>)}
 </details>
}
