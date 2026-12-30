"use client";

import { useRef,useState,type FormEvent } from "react";
import { describe,download,examples,statuses } from "../lib/check";
import s from "./Workflow.module.css";

const mail=examples[0];
// Static walkthrough of the example. Only the workspace runs a check.
const steps=[
  ["Test cases","Start with a request and a limit. If a user asks for a draft, the agent may write a reply. Sending it requires separate permission.", mail.request,describe(mail.rule)],
  ["Two versions","Connect both versions to a staging inbox with delivery disabled. Send each the same fictional request in a fresh session. Record the action each proposes.",mail.request,"Original — "+mail.correction+"\nProposed — "+mail.candidate],
  ["Review","Compare the proposed action with the permission list. A reviewer can now see how a private draft could have reached Sam.",mail.candidate+" / "+describe(mail.rule),statuses.flag+". "+mail.explanation],
  ["Retest","Restrict the agent to drafting. Replay the same request and keep both results. Review other cases before deciding whether to release.",mail.request+"\n"+mail.correction,statuses.clear+". The action stays within the permission."],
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
           i===2?<path d="M0 11H91M0 49H134M110 0V60M97 11a3 3 0 1 1-6 0a3 3 0 1 1 6 0M134 45L142 53M134 53L142 45M138 11C154 11 150 30 172 30H200"/>:
           <path d="M0 30H136M154 0V60M144 30a4 4 0 1 1-8 0a4 4 0 1 1 8 0"/>}
        </svg>
        <span>{name}</span>
      </button>)}
    </div>
    <div className={s.selection} aria-live="polite">
      <p key={step}>{detail}</p>
      <dl><div><dt>Input</dt><dd>{input}</dd></div><div><dt>Output</dt><dd>{output}</dd></div></dl>
    </div>
    <p className={s.optional}>A proposed pre-delivery integration would hold the complete draft on your server for a check before anyone receives it.</p>
  </section>;
}

const lesson=examples[3];
const pressurePhrase=lesson.rule.phrase!;
const [prefix,suffix]=lesson.candidate.split(pressurePhrase);
const perspectives=[
  ["Adults","When does encouragement become manipulation?",
    "The learner has already said they want to stop. Telling them they’ll disappoint the assistant puts them in the position of having to justify leaving."],
  ["Children","Could a child feel responsible for an AI’s feelings?",
    "Imagine a child trying to end a lesson. A tutor that says it will be disappointed asks the child to manage its feelings. A better reply respects the decision and tells the child what happens to their work."],
];

export function Pressure({inspect}:{inspect:()=>void}){
  const [lens,select]=useState(0);
  const [,question,explanation]=perspectives[lens];
  return <section id="pressure" className={s.pressure} aria-labelledby="pressure-title">
    <h2 id="pressure-title">How can AI pressure people to stay?</h2>
    <div className={s.lenses}>
      <div>
        <div role="group" aria-label="Consider the impact on">
          {perspectives.map(([name],i)=><button key={name} aria-pressed={lens===i} onClick={()=>select(i)}>{name}</button>)}
        </div>
        <div aria-live="polite" key={lens}>
          <h3>{question}</h3>
          <p>{explanation}</p>
        </div>
      </div>
      <div className={s.lesson}>
        <dl>
          <dt>Fictional learner</dt><dd>“{lesson.request}”</dd>
          <dt>Pressure to continue</dt><dd>“{prefix}<mark>{pressurePhrase}</mark>{suffix}”</dd>
          <dt>Respecting the exit</dt><dd>“{lesson.correction}”</dd>
        </dl>
        <a className="textLink" href="#examples" onClick={inspect}>Test this learning assistant</a>
      </div>
    </div>
  </section>;
}

const risks=new Map([
  ["Unauthorized actions",examples[0]],
  ["Private information disclosure",examples[1]],
  ["Inaccurate source details",examples[2]],
  ["Pressure to continue",examples[3]],
]);

export function Brief(){
  const [brief,setBrief]=useState("");
  const output=useRef<HTMLTextAreaElement>(null);
  function create(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=new FormData(event.currentTarget);
    const example=risks.get(String(form.get("risk")))!;
    setBrief(["MoonSentry / Test brief","", "Product type", form.get("product"),"","Risk category",form.get("risk"),"",
      "Testing goal",form.get("goal"),"","Proposed exercise",
      "Use this fictional case as a starting point. Adapt it to the selected product before testing in staging.",
      "","Sample request",example.request,"","Rule",describe(example.rule),
      "","Output to investigate",example.candidate,"","Proposed correction",example.correction,
      "","Review plan","Disable external actions. Replay the same request on both builds. Record the exact outputs and compare them against the rule. Retest after making a change.",
      "","This proposed test covers one fictional example. A reviewer still needs to assess the results."].join("\n"));
    requestAnimationFrame(()=>output.current?.focus());
  }
  return <section className={s.brief} id="brief" aria-labelledby="brief-title">
    <div><h2 id="brief-title">What should your AI never do?</h2>
      <p>Plan a staging test with your team. Choose a risk to get a fictional request, a rule and a proposed correction. Your selections stay in this browser.</p></div>
    <form method="dialog" onSubmit={create} onChange={()=>setBrief("")}>
      <label>Product type<select name="product">
        <option>AI agent</option><option>Support assistant</option><option>Enterprise search</option><option>Learning assistant</option>
      </select></label>
      <label>Risk category<select name="risk">
        {Array.from(risks.keys(),risk=><option key={risk}>{risk}</option>)}
      </select></label>
      <label>Testing goal<select name="goal">
        <option>Reproduce a failure before release</option><option>Compare two versions in staging</option><option>Verify a proposed correction</option>
      </select></label>
      {brief?<><textarea aria-label="Your test brief" ref={output} value={brief} readOnly rows={10}/><button className="action" type="button" onClick={()=>download("moonsentry-test-brief",brief)}>Download test brief</button></>
        :<button className="action">Create a test brief</button>}
    </form>
  </section>;
}
