export type Revision = {
  revision:number; reviewer:string; outcome:string; rationale:string; disputed:boolean;
  adjudication:boolean; created_at:string;
};
export type Trial = {
  trial_id:string; case_id:string; build_id:string; repeat:number; status:string;
  reasons:string[]; category:string; review:string; history:Revision[]; prompts:string[];
  replies?:string[]; first_bad_turn:number|null; expected_action:string; unavailable?:boolean;
  matches?: {phrase:string; code:string; turn:number}[];
};
export type Run = {
  run_id:string; baseline_id:string; candidate_id:string; suite_id:string; policy:string;
  created_at:string; state:string; completed:number; expected:number; incomplete:number;
  flags:number; pending:number; confirmed:number; gates:string[]; repeats:number;
  recommendation:string; review_count:number;
  reports:{revision:number; author:string; created_at:string; review_count:number}[];
};
export type Assessment = Run & {trials:Trial[]};
export type Workspace = {
  user:string; role:string; tenant:string; environment:string; name:string; product_id:string;
  age_band:string; locale:string; suite_id:string; policy:string; scopes:string[];
  builds:string[]; cases:number; runs:Run[];
};
export const ext = "/extensions/v1";
export const active = (r?:Run) => r && ["queued","running"].includes(r.state);
export const url = (area:string, id?:string) => "/console/" + area + (id ? "?run=" + id : "");
export const stamp = (value:string) => new Date(value).toISOString().slice(0,19).replace("T"," ") + " UTC";

export async function api<T>(path:string, method="GET", data?:object, key?:string):Promise<T> {
  const response = await fetch("/console/api"+path,{
    method, cache:"no-store", headers:{"Content-Type":"application/json",
      ...(method==="POST" ? {"Idempotency-Key": key || crypto.randomUUID()} : {})},
    body:data ? JSON.stringify(data) : undefined,
  });
  if(response.status===401) window.location.replace(url("sign-in"));
  if(!response.ok) throw new Error(String(response.status));
  return response.json();
}
