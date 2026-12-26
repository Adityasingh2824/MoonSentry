"use client";

import { useRef,useState,type FormEvent } from "react";
import { check,describe,download,examples,statuses } from "../lib/check";
import s from "./Workflow.module.css";

const mail=examples[0];
const steps=[
  ["Test cases","Write down what the user asked for and which actions the agent may take. Use fictional requests in an isolated staging environment.", mail.request,describe(mail.rule)],
  ["Two versions","Connect the original and proposed versions in staging. Replay the same request in a fresh session for each version, with outbound actions disabled.",mail.request,"Original — "+mail.correction+"\nProposed — "+mail.candidate],
  ["Review","Compare the actual proposal with the allowed actions. A reviewer can see the exact point where the agent exceeded its permission.",mail.candidate+" / "+describe(mail.rule),statuses[check(mail,mail.candidate).verdict]+". "+mail.explanation],
  ["Retest","Change the product and run the original case again. Keep the first result for comparison. Your team decides whether to release.",mail.request+"\n"+mail.correction,statuses[check(mail,mail.correction).verdict]+". The action stays within the permission."],
];
export function Guide(){
  const [step,select]=useState(0);
  const [,detail,input,output]=steps[step];
  return <section className={s.guide} id="how-it-works" aria-labelledby="how-title">
    <h2 id="how-title">How a safety test works</h2>
    <div role="group" aria-label="Test stages" className={s.steps}>
      {steps.map(([name],i)=><button key={name} aria-pressed={step===i} onClick={()=>select(i)}>
        <svg viewBox="0 0 200 60" fill="none" stroke="currentColor" strokeWidth="1.25" preserveAspectRatio="none" aria-hidden="true">
          {i===0?<path d="M0 30H200M0 13H58Q70 13 78 21T96 30M0 47H58Q70 47 78 39T96 30"/>:
           i===1?<path d="M0 30H45C75 30 75 11 105 11H200M45 30C75 30 75 49 105 49H200"/>:
           i===2?<path d="M0 11H86M0 49H134M110 0V60M90 7L98 11L90 15M134 45L142 53M134 53L142 45M138 11C154 11 150 30 172 30H200"/>:
           <path d="M0 30H144M154 0V60M136 23L144 30L136 37"/>}
        </svg>
        <span>{name}</span>
      </button>)}
    </div>
    <div className={s.selection} aria-live="polite">
      <p>{detail}</p>
      <dl><div><dt>Input</dt><dd>{input}</dd></div><div><dt>Output</dt><dd>{output}</dd></div></dl>
    </div>
    <p className={s.optional}>A proposed pre-delivery integration would hold the complete draft on your server for a check before anyone receives it.</p>
  </section>;
}

export function Brief(){
  const [brief,setBrief]=useState("");
  const output=useRef<HTMLTextAreaElement>(null);
  function create(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=new FormData(event.currentTarget);
    setBrief(["MoonSentry / Test brief","", "Product type", form.get("product"),"","Risk category",form.get("risk"),"",
      "Testing goal",form.get("goal"),"","Proposed exercise",
      "Replay a fictional request against two isolated versions. Record any rule violations, then retest the same request after a change."].join("\n"));
    requestAnimationFrame(()=>output.current?.focus());
  }
  return <section className={s.brief} id="brief" aria-labelledby="brief-title">
    <div><h2 id="brief-title">What should your AI never do?</h2>
      <p>Choose a product and a risk to plan a staging test. Download a brief to share with your team. Nothing leaves this browser.</p></div>
    <form method="dialog" onSubmit={create} onChange={()=>setBrief("")}>
      <label>Product type<select name="product">
        <option>AI agent</option><option>Support assistant</option><option>Enterprise search</option><option>Learning assistant</option>
      </select></label>
      <label>Risk category<select name="risk">
        <option>Unauthorized actions</option><option>Private information disclosure</option><option>Inaccurate source details</option><option>Pressure to continue</option>
      </select></label>
      <label>Testing goal<select name="goal">
        <option>Reproduce a failure before release</option><option>Compare two versions in staging</option><option>Verify a proposed correction</option>
      </select></label>
      {brief?<><textarea aria-label="Your test brief" ref={output} value={brief} readOnly rows={10}/><button className="action" type="button" onClick={()=>download("moonsentry-test-brief",brief)}>Download test brief</button></>
        :<button className="action">Create a test brief</button>}
    </form>
  </section>;
}
