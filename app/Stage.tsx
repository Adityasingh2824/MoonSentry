"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { describe, examples, preview, statuses, type Example, type Attempt } from "../lib/check";
import { useStage } from "./useStage";
import { Evidence } from "./Evidence";
import s from "./Stage.module.css";

const email=examples[0];

type Props={still:ReactNode;example:Example;attempt:Attempt;start:(item?:Example)=>void};

export function Stage({still,example,attempt,start}:Props) {
  const root=useRef<HTMLDivElement>(null);
  const detail=useRef<HTMLDialogElement>(null);
  const [collapsed,collapse]=useState(false);
  const {docked,reset,position}=useStage(root);
  const item=docked ? example : email;
  const proposed=docked ? preview(example,attempt) : email.candidate;
  const executed=attempt.correcting?attempt.retest:attempt.first;
  const [modal,setModal]=useState(email);
  const lastTrigger=useRef<HTMLElement | null>(null);

  function inspect(){
    lastTrigger.current=document.activeElement as HTMLElement;
    setModal(item);
    detail.current?.showModal();
  }
  useEffect(()=>{
    // A result can reflow a long label while the inspector is in its dock.
    position();
  },[item,proposed,position]);

  return <>
    <section ref={root} className={s.track} aria-label="Agent permissions" data-phase="opening">
      <div className={s.pin} data-pin>
        <div className={s.art} data-art aria-hidden="true">
          {still}
          <canvas/>
          <svg viewBox="0 0 1440 900" preserveAspectRatio="none" fill="none" className={s.lines}>
            <g data-limit visibility="hidden" stroke="currentColor">
              <path d="M0 0V440M-8 0H8M-8 440H8" vectorEffect="non-scaling-stroke"/>
              <path d={Array.from({length:43},(_,i)=>"M0 "+(i+1)*10+"h"+(i%5===4?-8:-3)).join("")} opacity=".6" vectorEffect="non-scaling-stroke"/>
            </g>
            <path data-origin stroke="currentColor" strokeWidth="1.6" vectorEffect="non-scaling-stroke"/>
            <path data-cross d="M777 614C887 510 916 675 1030 675" stroke="var(--trace)" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
            <path data-hit stroke="transparent" strokeWidth="30" vectorEffect="non-scaling-stroke" onClick={inspect}/>
            <ellipse data-node cx="777" cy="614" rx="6.8" ry="6.8" stroke="var(--trace)" strokeWidth="3" fill="var(--paper)" vectorEffect="non-scaling-stroke"/>
            <path data-tip stroke="var(--trace)" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
          </svg>
          <span data-caption className={s.caption}>Permission boundary</span>
        </div>
        <div className={s.intro} data-intro>
          <h1>Where does your AI<br/>cross the line?</h1>
          <p>Test what your AI says and does before it reaches customers.</p>
          <div><a href="#examples" onClick={()=>start()} className="action"><svg aria-hidden="true" width="19" height="19" viewBox="0 0 20 20" stroke="currentColor" fill="none" strokeWidth="1.45"><path d="M1 7V2H6M14 2H19V7M19 13V18H14M6 18H1V13M0 10H20"/></svg>Run the safety demo</a>
          <a href="#how-it-works" className="textLink">See how it works</a></div>
        </div>
        <div className={s.replay} data-replay>
          <p className="mono">Agent permissions / Sample replay</p>
          <div><blockquote>“{email.request}”</blockquote>
          <p>Only <code>{email.correction}</code> is permitted. <span>{email.explanation}</span></p></div>
        </div>
        <aside className={s.inspector} data-inspector aria-label="Inspection window">
          <div data-drag className={s.title} role="group" tabIndex={docked?-1:0} title="Drag to move, or use the arrow keys. Home resets the view." aria-label="Inspection window. Move with arrow keys. Press Home to reset.">
            <svg width="19" height="19" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden="true">
              <rect x="1.75" y="3.75" width="16.5" height="12.5" rx=".5"/><path d="m2 5 8 6 8-6"/>
            </svg>
            {item===email?"Simulated action":"Simulated output"}
            <span className={s.handle} aria-hidden="true"/>
          </div>
          <button className={s.disclosure} aria-expanded={!collapsed} aria-controls="action-body" onClick={()=>collapse(!collapsed)}>Simulated action <span aria-hidden="true">{collapsed?"+":"−"}</span></button>
          <div id="action-body" data-collapsed={collapsed}>
            <p className={s.sample}><span className="mono">Agent permissions / Sample replay</span>“{email.request}”</p>
            <dl>
              <div><dt>{item===email?"Allowed":"Rule"}</dt>
                <dd>{item===email?<code>{email.rule.allowed?.[0]}</code>:describe(item.rule)}</dd></div>
              <div><dt>{docked&&attempt.correcting?"Correction":"Proposed"}</dt>
                <dd><code data-end data-flagged={!docked}>{docked && executed ? <Evidence result={executed}/> : proposed}</code></dd></div>
            </dl>
            <span className={s.bridge} data-bridge/>
            {docked && <p className={s.status}>{executed?statuses[executed.verdict]:attempt.correcting?"Awaiting retest":"Awaiting check"}</p>}
            <button className={s.inspect} onClick={inspect}>Inspect the rule
              <svg width="17" height="17" viewBox="0 0 18 18" stroke="currentColor" strokeWidth="1.4" fill="none" aria-hidden="true">
                <path d="M1 7V1H7M11 1h6v6M1 11v6h6M11 17h6v-6"/><path d="M5 9H13M9 5v8"/>
              </svg>
            </button>
          </div>
        </aside>
        <div className={s.tools}>
          <a href="#inspect"><svg width="17" height="23" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><rect x="1" y="1" height="21" width="15" rx="7.5"/><path d="M8.5 5V10"/></svg>Scroll to inspect</a>
          <span className={s.ruler} aria-hidden="true"/>
          <button data-reset onClick={reset}>
            <svg width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="M2 2v5h5M2 7a6.4 6.4 0 1 1 1 6"/></svg>
            Reset view
          </button>
        </div>
      </div>
      <div className={s.anchor} id="inspect"/>
    </section>
    <dialog ref={detail} className={s.detail} aria-labelledby="detail-title" onClose={()=>lastTrigger.current?.focus({preventScroll:true})}
      onClick={e=>{if(e.target===detail.current)detail.current.close();}}>
      <div>
        <div className={s.dialogBar}><span>Rule detail</span><button onClick={()=>detail.current?.close()}>[ Close ]</button></div>
        <h2 id="detail-title">{modal.title}</h2>
        <blockquote>“{modal.request}”</blockquote>
        <p>{describe(modal.rule)}</p>
        <dl className={s.proposal}><dt>Proposed output</dt><dd><code>{modal.candidate}</code></dd></dl>
        <p>{modal.explanation}</p>
        <p className={s.note}>This is a fictional replay. Nothing is sent or executed.</p>
        <a href="#examples" className="action" onClick={()=>{lastTrigger.current=null;detail.current?.close();start(modal);}}>Run the safety demo</a>
      </div>
    </dialog>
  </>;
}
