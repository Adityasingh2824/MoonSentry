"use client";
import { useState, useRef, type ReactNode } from "react";
import { check, describe, download, examples, limitations, preview, report, statuses, type Attempt, type Check } from "../lib/check";
import { Guide, Pressure } from "./Workflow";
import { Stage } from "./Stage";
import { Evidence } from "./Evidence";
import s from "./Workspace.module.css";

export function Trace({verdict}:{verdict:Check["verdict"]}){
  const crossed=verdict==="flag";
  return <svg className={s.trace} role="img" aria-label={crossed?"The output crosses the rule.":verdict==="review"?"The evidence needs review.":"The output stays within the rule."} viewBox="0 0 300 56" fill="none">
    <path d="M0 28H300" stroke="var(--rule)" strokeDasharray="3 4"/>
    <path d="M175 1V55M169 1H181M169 55H181" stroke="currentColor"/>
    <path d={crossed?"M0 28H175":"M0 28H142"} stroke="currentColor" strokeWidth="2"/>
    {crossed ? <g stroke="var(--trace)" strokeWidth="2"><path d="M175 28H269"/><path d="M269 22l12 12m-12 0 12-12"/></g>
      : <circle r="5" cx="145" cy="28" stroke="currentColor" strokeWidth="2" fill="var(--paper)"/>}
  </svg>;
}

function Result({result}:{result:Check}){
  return <div className={s.verdict} data-verdict={result.verdict}>
    <strong>{statuses[result.verdict]}</strong>
    <p>{result.explanation}</p>
    <Trace verdict={result.verdict}/>
  </div>;
}

export function Workspace({still}:{still:ReactNode}){
  const [index,setIndex]=useState(0);
  const [history,setHistory]=useState<Record<string,Attempt>>({});
  const example=examples[index];
  const attempt=history[example.id]||{};
  const {first,correcting,retest}=attempt;
  const controls=useRef<HTMLElement>(null);
  const update=(value:Attempt)=>setHistory(prev=>({...prev,[example.id]:value}));
  const nextAction=useRef<HTMLButtonElement>(null);
  function advance(value:Attempt){
    update(value);
    requestAnimationFrame(()=>{
      nextAction.current?.focus({preventScroll:true});
      nextAction.current?.scrollIntoView({block:"nearest"});
    });
  }
  const run=()=>advance({first:check(example,example.candidate)});
  function start(item=examples[0]){
    setIndex(examples.indexOf(item));
    setHistory(previous=>previous[item.id]?.first?previous:{
      ...previous,[item.id]:{first:check(item,item.candidate)}
    });
    controls.current?.focus({preventScroll:true});
  }

  return <>
    <Stage example={example} attempt={attempt} still={still} start={start}/>
    <section ref={controls} tabIndex={-1} id="examples" aria-labelledby="demo-title" className={s.examples}>
      <div className={s.demo}>
        <table className={s.rows} id="comparison" aria-labelledby="demo-title">
        <caption>
        <h2 id="demo-title">Safety examples</h2>
        <p>Fictional examples run in your browser.</p>
        <div className={s.tabs} role="group" aria-label="Choose an example">
          {examples.map((item,i)=><button key={item.id} aria-pressed={i===index} onClick={()=>setIndex(i)}>{item.title}</button>)}
        </div>
        </caption>
        <tbody key={example.id}>
          <tr><th scope="row">Request</th><td>“{example.request}”</td></tr>
          <tr><th scope="row">Rule</th><td>{describe(example.rule)}</td></tr>
          <tr><th scope="row">Proposed output</th><td>
            <code>{first ? <Evidence result={first}/> : preview(example,attempt)}</code>
            {!first && <button ref={nextAction} className="action" onClick={run}>Check this output</button>}
          </td></tr>
          {first && <>
            <tr><th scope="row">Finding</th><td><Result result={first}/></td></tr>
            <tr><th scope="row">Retest</th><td>
              {!correcting?<button ref={nextAction} className="action" onClick={()=>advance({first,correcting:true})}>Try the correction</button>
                : <><code>{preview(example,attempt)}</code>
                  {retest?<Result result={retest}/>:
                    <><p className={s.pending}>Correction preview. Run the same rule to check it.</p>
                    <button ref={nextAction} className="action" onClick={()=>advance({first,correcting:true,retest:check(example,preview(example,attempt))})}>Run the retest</button></>}
                </>}
            </td></tr>
          </>}
        </tbody>
        </table>
        <div role="status" className="srOnly">{example.title}. {retest?statuses[retest.verdict]:correcting?"Correction ready for retest.":first?statuses[first.verdict]:"Ready to check."}</div>
        {first && <div className={s.actions}>
          <button ref={retest?nextAction:undefined} className="secondary" onClick={()=>download("moonsentry-"+example.id,report(example,attempt))}>Download example report</button>
          <button className="textLink" onClick={()=>advance({})}>Reset example</button>
        </div>}
        <p className={s.limit}>{limitations}</p>
      </div>
      <div id="dock" aria-hidden="true"/>
    </section>
    <Guide/>
    <Pressure inspect={()=>start(examples[3])}/>
  </>;
}
