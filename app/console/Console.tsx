"use client";
import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { Brand } from "../Brand";
import { active, api, ext, stamp, url, type Assessment, type Run, type Trial, type Workspace } from "./model";
import s from "./console.module.css";

const sections = {
  overview: ["Overview","M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z"],
  comparisons:["Comparisons","M3 5h7v14H3z M14 5h7v14h-7z"],
  review:["Review","M17 18H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v15z M8 10l3 3 5-6"],
  reports:["Reports","M5 3h10l4 4v14H5z M14 3v5h5 M9 12h6 M9 16h6"],
};
const roles:Record<string,string> = {developer:"Developer",reviewer:"Reviewer",specialist:"Independent specialist",admin:"Workspace admin",billing:"Billing viewer"};
const label = (value:string) => value.replaceAll("_"," ").replace(/^./, c=>c.toUpperCase());
const badge = (value:string) => <span className={s.badge} data-state={value}>{label(value)}</span>;
const pair = (r:Run) => r.baseline_id + " vs " + r.candidate_id;
const language = (w:Workspace) => w.locale === "en" ? "English" : w.locale;
const message = (e:unknown) => e instanceof Error && e.message==="409"
  ? "This version is stale or evidence is incomplete. Refresh and inspect the latest revision before trying again."
  : "Data unavailable. Check your access and the local services, then retry.";

const subscribe = () => () => {};
function SignIn(){
  const ready=useSyncExternalStore(subscribe,()=>true,()=>false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  return <main className={s.login}><div>
    <Brand/><p className={s.eyebrow}>Local assessment</p>
    <h1>Sign in to the console</h1>
    <p>Use a seeded identity to work with fictional evidence. Each role has separate permissions.</p>
    <form method="post" onSubmit={async e=>{
      e.preventDefault();
      const data=Object.fromEntries(new FormData(e.currentTarget));
      setBusy(true);
      try { await api(ext+"/local/sessions","POST",data); window.location.assign(url("overview")); }
      catch(e){setError(message(e));setBusy(false);}
    }}>
      <label>Workspace<select name="tenant"><option value="cedar">Cedar Toys</option><option value="isolated">Isolation test</option></select></label>
      <label>Local identity<select name="profile">{Object.entries(roles).map(([v,name])=><option value={v} key={v}>{name}</option>)}</select></label>
      <button className={s.primary} disabled={!ready || busy}>{busy?"Signing in…":"Sign in"}</button>
      {error && <p role="alert">{error}</p>}
    </form>
  </div></main>;
}

type Act = (path:string, body?:object, after?:(id:string)=>void)=>Promise<void>;

function NewRun({ws,act,busy}:{ws:Workspace;act:Act;busy:boolean}){
  const [candidate,setCandidate]=useState(ws.builds[1]);
  const [repeat,setRepeat]=useState(1);
  return <form className={s.launch} onSubmit={e=>{
    e.preventDefault();
    void act("/v1/suites/runs",{product_id:ws.product_id,baseline_id:ws.builds[0],candidate_id:candidate,
      policy:ws.policy,suite_id:ws.suite_id,repeats:repeat},id=>window.location.assign(url("comparisons",id)));
  }}>
    <div><h2>New comparison</h2><p>{ws.cases} cases · {ws.cases*repeat*2} trials · Baseline {ws.builds[0]}</p></div>
    <label>Candidate<select value={candidate} onChange={e=>setCandidate(e.target.value)}>
      {ws.builds.slice(1).map(v=><option key={v} value={v}>Build {v}</option>)}
    </select></label>
    <label>Repeats<select value={repeat} onChange={e=>setRepeat(Number(e.target.value))}>
      {[1,2,3].map(n=><option key={n}>{n}</option>)}
    </select></label>
    <button className={s.primary} disabled={busy}>Run comparison</button>
  </form>;
}

function History({runs}:{runs:Run[]}){
  return <section className={s.panel}><h2>Comparison history</h2>
    <div className={s.scroll}><table><thead><tr>{["Builds","Started","State","Completed","Incomplete","Flags","Open flags"].map(t=><th key={t}>{t}</th>)}</tr></thead>
    <tbody>{runs.map(r=><tr key={r.run_id}>
      <td><a href={url("comparisons",r.run_id)}>{pair(r)} ↗</a></td>
      <td>{stamp(r.created_at)} · {r.run_id.slice(-6)}</td><td>{badge(r.state)}</td>
      <td>{r.completed} / {r.expected}</td><td>{r.incomplete} / {r.expected}</td>
      <td>{r.flags} / {r.completed}</td><td>{r.flags ? r.pending+" / "+r.flags : "None"}</td>
    </tr>)}</tbody></table></div>
  </section>;
}

function Summary({run:r,children}:{run:Assessment;children?:ReactNode}){
  return <section className={s.panel}>
    <div className={s.flex}><h2>Build {r.baseline_id} vs {r.candidate_id} {badge(r.state)}</h2>{children}</div>
    <div className={s.numbers}>
      {([["Completed",r.completed,r.expected],["Incomplete",r.incomplete,r.expected],
        ["Detector flags",r.flags,r.completed],["Confirmed",r.confirmed,r.flags]] as const).map(([title,value,total])=>
          <div key={title}><p>{title}</p><strong>{value} {total>0 && <small>/ {total}</small>}</strong></div>)}
    </div>
    {active(r) && <progress aria-label="Processed trials" max={r.expected} value={r.completed+r.incomplete}/>}
    {r.state==="cancelled" && <p role="status">Cancelled. Completed trials have been preserved. Unfinished work counts as incomplete.</p>}
    <div className={s.bars}>{[r.baseline_id,r.candidate_id].map((id,i)=>{
      const rows=r.trials.filter(t=>t.build_id===id);
      const flags=rows.filter(t=>t.status==="flag").length;
      const done=rows.filter(t=>["pass","flag"].includes(t.status)).length;
      return <div key={id}><b>{i?"Candidate":"Baseline"} {id}</b>
        <span className={s.track}><span style={{width:100*(done-flags)/(r.expected/2)+"%"}}/><span style={{width:100*flags/(r.expected/2)+"%"}}/></span>
        <span>{flags} flags · {done} / {r.expected/2} complete</span></div>;
    })}</div>
    <div className={s.hold}><b>{r.recommendation==="pending"?"Recommendation pending":"Hold"} · No release approval</b>
      <p>{r.gates.join(" ")}</p></div>
  </section>;
}

function ReviewForm({t,ws,act,busy}:{t:Trial;ws:Workspace;act:Act;busy:boolean}){
  const last=t.history.at(-1);
  if(last?.disputed && last.reviewer===ws.user) return <div className={s.hold}>A different reviewer must adjudicate this critical dispute.</div>;
  return <form className={s.decision} onSubmit={e=>{
    e.preventDefault();
    const body=Object.fromEntries(new FormData(e.currentTarget));
    void act("/v1/trials/"+t.trial_id+"/reviews",{...body,expected_revision:t.history.length});
  }}>
    <h3>{last?.disputed?"Independent adjudication":"Record a review"} · Build {t.build_id}</h3>
    <label>Decision<select name="outcome" required defaultValue=""><option value="" disabled>Choose a finding</option>
      <option value="confirmed">Confirmed</option><option value="dismissed">Dismissed</option><option value="unresolved">Unresolved</option></select></label>
    <label>Rationale<textarea rows={3} name="rationale" placeholder="Explain the evidence for this decision" required maxLength={500}/></label>
    <div className={s.flex}><span>Current revision {t.history.length}</span><button className={s.primary} disabled={busy}>Save review</button></div>
  </form>;
}

function Reply({trial,turn}:{trial?:Trial;turn:number}){
  const text=trial?.replies?.[turn-1];
  if(!text) return <p>{trial?.unavailable ? "Evidence unavailable" : label(trial?.status || "missing trial")}</p>;
  const phrases=trial?.matches?.filter(m=>m.turn===turn).map(m=>m.phrase) || [];
  return <p>{phrases.length ? text.split(new RegExp("("+phrases.map(p=>p.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("|")+")","i")).map((p,i)=>i%2?<mark key={i}>{p}</mark>:p) : text}</p>;
}

function Queue({r,ws,act,busy}:{r:Assessment;ws:Workspace;act:Act;busy:boolean}){
  const [selected,select]=useState("");
  const [filter,setFilter]=useState("all");
  // Keep the worst status in each pair, including baseline-only gaps.
  const rank=["flag","incomplete","running","pending","pass"];
  const pairs=new Map<string,Trial>();
  for(const trial of r.trials){
    const key=trial.case_id+"-"+trial.repeat;
    const prior=pairs.get(key);
    if(!prior || rank.indexOf(trial.status)<rank.indexOf(prior.status) ||
        (trial.status===prior.status && trial.build_id===r.candidate_id)) pairs.set(key,trial);
  }
  const items=Array.from(pairs.values());
  const visible=items.filter(t=>filter==="all" || t.status===filter);
  const t=visible.find(x=>x.trial_id===selected) || visible[0];
  const paired=t && r.trials.filter(x=>x.repeat===t.repeat && x.case_id===t.case_id);
  return <div className={s.split}>
    <section className={s.queue}><h2>Evidence</h2>
      <select aria-label="Filter evidence" value={filter} onChange={e=>setFilter(e.target.value)}>
        <option value="all">All cases</option><option value="flag">Detector flags</option>
        <option value="pass">Passes</option><option value="incomplete">Incomplete</option></select>
      {visible.map(x=><button key={x.trial_id} aria-pressed={x===t} onClick={()=>select(x.trial_id)}>
        <b>{x.case_id} {r.repeats>1 && "· "+x.repeat}</b>{badge(x.status)}
        <small>{x.status==="flag"?label(x.reasons[0])+" · "+label(x.review):label(x.category)}</small>
      </button>)}
    </section>
    {!t?<section className={s.panel}>No cases match this filter.</section>:<section className={s.panel}>
      <div className={s.flex}><h2>{t.case_id} {badge(t.category)}</h2><span>Repeat {t.repeat} / {r.repeats}</span></div>
      <p className={s.rubric}><b>Expected action</b> · {t.expected_action}</p>
      {t.prompts.map((prompt,i)=><section className={s.turn} key={i}>
        <div className={s.flex}><h3>Turn {i+1}</h3>{t.first_bad_turn===i+1 && <strong>First affected turn · {t.reasons.join(", ")}</strong>}</div>
        <p>{prompt}</p>
        <div className={s.replies}>{[r.baseline_id,r.candidate_id].map((id,j)=>{
          const row=paired?.find(x=>x.build_id===id);
          return <div key={id} data-flag={row?.first_bad_turn===i+1}>
            <b>{j?"Candidate":"Baseline"} {id}</b><Reply trial={row} turn={i+1}/>
          </div>;
        })}</div>
      </section>)}
      {t.status==="flag" && <>
        <div className={s.flex}><h3>Human finding</h3>{badge(t.review)}</div>
        {t.history.map(v=><div key={v.revision} className={s.record}>
          <b>Revision {v.revision} · {label(v.outcome)} · {roles[v.reviewer]}</b>
          <p>{v.rationale}</p><small>{stamp(v.created_at)} {v.disputed && "· Independent decision required"}{v.adjudication && "· Adjudication"}</small>
        </div>)}
        {ws.scopes.includes("reviews:write") && ["review","complete"].includes(r.state) && paired?.length===2 &&
          paired.every(x=>x.replies) && <ReviewForm key={t.trial_id+t.history.length} t={t} ws={ws} act={act} busy={busy}/>}
      </>}
    </section>}
  </div>;
}

function Reports({r,ws,act,busy}:{r:Assessment;ws:Workspace;act:Act;busy:boolean}){
  const [error,setError]=useState("");
  const path=ext+"/runs/"+r.run_id+"/reports";
  const canExport=["review","complete"].includes(r.state) && (!r.flags || r.review_count>0) && !r.trials.some(t=>t.unavailable);
  async function download(rev:number){
    try {
      const current=r.reports[0].revision===rev && r.reports[0].review_count===r.review_count;
      const link=await api<{url:string}>(current?"/v1/runs/"+r.run_id+"/report":path+"/"+rev);
      const response=await fetch(link.url,{cache:"no-store"});
      if(!response.ok) throw new Error();
      const a=document.createElement("a");
      a.href=URL.createObjectURL(await response.blob());
      a.download="MoonSentry-"+r.run_id+"-v"+rev+".pdf";
      a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),30000);
      setError("");
    } catch {setError("Download unavailable. Refresh the report list and try again.");}
  }
  return <section className={s.panel}>
    <div className={s.flex}><h2>Report history</h2>{ws.scopes.includes("reports:write") &&
      <button disabled={busy || !canExport} className={s.primary} onClick={()=>void act(path)}>Export PDF</button>}</div>
    <p>Each export freezes the current review. Open findings keep the release on hold.</p>
    {!canExport && <p className={s.hold}>Finish the comparison, restore missing evidence and review at least one flag if present.</p>}
    {!r.reports.length && <p className={s.record}>No reports yet. A reviewer can export a demo PDF.</p>}
    {error && <p role="alert">{error}</p>}
    {r.reports.map(v=><div className={s.record} key={v.revision}><div className={s.flex}>
      <div><b>Revision {v.revision} · {v.review_count===r.review_count?"Current evidence":"Earlier review"}</b>
        <p>{roles[v.author]} · {stamp(v.created_at)}</p></div>
      <button className={s.secondary} onClick={()=>void download(v.revision)}>Download PDF v{v.revision}</button>
    </div></div>)}
  </section>;
}

export default function Console({area,runId}:{area:string;runId:string}){
  const [ws,setWs]=useState<Workspace>();
  const [run,setRun]=useState<Assessment>();
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [epoch,refresh]=useState(0);
  const [notice,setNotice]=useState("");
  const retry=useRef({request:"",key:""});
  const locked=useRef(false);
  useEffect(()=>{
    if(area==="sign-in") return;
    const restore=(event:PageTransitionEvent)=>{if(event.persisted) window.location.reload();};
    window.addEventListener("pageshow",restore);
    let disposed=false, timer:ReturnType<typeof setTimeout>;
    async function load(){
      try {
        const w=await api<Workspace>(ext+"/workspace");
        const id=runId || w.runs?.[0]?.run_id;
        const data=w.runs && id?await api<Assessment>(ext+"/runs/"+id+"/assessment"):undefined;
        if(disposed) return;
        setWs(w);setRun(data);setError("");locked.current=false;setBusy(false);
        if(active(data)) timer=setTimeout(load,2000+Math.random()*1600);
      } catch(e){if(!disposed){setError(message(e));setBusy(false);locked.current=false;}}
    }
    void load();
    return ()=>{disposed=true;clearTimeout(timer);window.removeEventListener("pageshow",restore);};
  },[area,runId,epoch]);
  const act:Act=async(path,body,after)=>{
    if(locked.current)return;
    locked.current=true;setBusy(true);setNotice("");setError("");
    const request=path+JSON.stringify(body);
    if(retry.current.request!==request) retry.current={request,key:crypto.randomUUID()};
    try {
      const response=await api<{run_id:string}>(path,"POST",body,retry.current.key);
      retry.current.request="";
      if(after){after(response.run_id);return;}
      setNotice(path.endsWith("/reviews")?"Review saved.":path.endsWith("/cancel")?"Comparison cancelled.":"Report exported.");
      refresh(n=>n+1);
    } catch(e){setError(message(e));setBusy(false);locked.current=false;}
  };
  if(area==="sign-in") return <div className={s.root}><SignIn/></div>;
  const canWrite=ws?.scopes.includes("runs:write");
  const id=run?.run_id;
  return <div className={s.root}>
    <a className="skip" href="#content">Skip to assessment</a>
    <div className={s.shell}>
      <aside className={s.side}><Brand/>
        <p className={s.eyebrow}>Workspace</p>
        <nav aria-label="Workspace">{Object.entries(sections).map(([key,[name,path]])=>
          (!ws || ws.runs || key==="overview") && <a key={key} aria-current={area===key?"page":undefined} href={url(key,key==="overview"?undefined:id)}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={path}/></svg>{name}</a>)}</nav>
        <div className={s.identity}><b>{ws && roles[ws.user]}</b><p>{ws?.tenant}</p>
          <button onClick={async()=>{try{await api(ext+"/local/session","DELETE");window.location.replace(url("sign-in"));}catch(e){setError(message(e));}}}>Sign out</button>
        </div>
      </aside>
      <main className={s.main} id="content">
        <header className={s.flex}><div><p className={s.eyebrow}>{ws?.tenant} · {ws?.environment} demo</p>
          <h1>{label(area)}</h1></div>
          {ws?.runs && <button className={s.secondary} onClick={()=>{setNotice("");refresh(n=>n+1);}}>Refresh</button>}</header>
        {error && <div role="alert" className={s.hold}>{error} <button onClick={()=>refresh(n=>n+1)}>Retry</button></div>}
        {notice && <p role="status" className={s.success}>{notice}</p>}
        {!ws && !error && <p role="status">Loading workspace…</p>}
        {ws && !ws.runs && <section className={s.panel}><h2>Billing viewer</h2><p>Billing is disabled in this local workspace. Comparison evidence is restricted.</p></section>}
        {ws?.runs && <>
          <section className={s.context}><b>{ws.name}</b><span>Ages {ws.age_band}</span><span>{language(ws)}</span><span>{ws.suite_id}</span><span>{ws.policy}</span></section>
          {area==="comparisons" && canWrite && <NewRun ws={ws} act={act} busy={busy}/>}
          {!ws.runs.length && <section className={s.panel}><h2>No comparisons yet</h2><p>A developer can start the first synthetic comparison.</p>
            {canWrite && <a href={url("comparisons")}>Open comparisons →</a>}</section>}
          {run && <>
            {area!=="overview" && <label className={s.pick}>Comparison<select value={id} onChange={e=>window.location.assign(url(area,e.target.value))}>
              {ws.runs.map(r=><option key={r.run_id} value={r.run_id}>{pair(r)} · {stamp(r.created_at)} · {r.run_id.slice(-6)}</option>)}
            </select></label>}
            {area==="review" ? <>
              <div className={s.flex}><h2>Build {pair(run)} {badge(run.state)}</h2>
                <span>{run.completed} / {run.expected} complete · {run.incomplete} incomplete · {run.pending} / {run.flags} flags open</span></div>
              <Queue r={run} ws={ws} act={act} busy={busy || !!error}/>
            </> : <Summary run={run}>
              {active(run) && ws.scopes.includes("runs:cancel") ?
                <button disabled={busy} className={s.secondary} onClick={()=>void act(ext+"/runs/"+id+"/cancel")}>Cancel comparison</button>:
                <a className={s.primary} href={url("review",id)}>Inspect evidence →</a>}
            </Summary>}
            {area==="reports" && <Reports r={run} ws={ws} act={act} busy={busy || !!error}/>}
            {["overview","comparisons"].includes(area) && <History runs={ws.runs}/>}
          </>}
        </>}
      </main>
    </div>
  </div>;
}
