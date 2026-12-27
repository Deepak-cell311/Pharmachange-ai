export type Organization = {id:number,name:string,role:"admin"|"requester"|"reviewer"|"approver"|"auditor"};
export type Catalog = {eligible:boolean,organizations:Organization[]};

export async function workspaceApi<T>(path:string,body?:unknown,organization?:number):Promise<T>{
 const suffix=organization===undefined?"":"?organization="+encodeURIComponent(organization);
 const r=await fetch("/api/service/"+path+suffix,{method:body===undefined?"GET":"POST",headers:{"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body),cache:"no-store"});
 const data=await r.json();
 if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Request failed. Please check your input.");
 return data;
}
