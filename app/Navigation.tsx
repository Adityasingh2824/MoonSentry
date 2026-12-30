"use client";

import { useEffect, useRef, useState } from "react";
import {Brand} from "./Brand";
import s from "./Navigation.module.css";

function switchTheme() {
  const html=document.documentElement;
  const dark=getComputedStyle(html).colorScheme==="dark";
  html.dataset.theme=dark ? "light":"dark";
  try { localStorage.setItem("moonsentry-theme",html.dataset.theme); } catch {}
}

export function Navigation() {
  const [open,setOpen]=useState(false);
  const trigger=useRef<HTMLButtonElement>(null);
  const menu=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    if(!open) return;
    const dismiss=(event:Event)=>{
      if(!menu.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape=(event:KeyboardEvent)=>{
      if(event.key==="Escape"){setOpen(false);trigger.current?.focus();}
    };
    document.addEventListener("keydown",escape);
    document.addEventListener("pointerdown",dismiss);
    document.addEventListener("focusin",dismiss);
    return ()=>{
      document.removeEventListener("keydown",escape);
      document.removeEventListener("pointerdown",dismiss);
      document.removeEventListener("focusin",dismiss);
    };
  },[open]);
  return <header className={s.bar}>
    <a className="skip" href="#examples">Skip to the example controls</a>
    <Brand />
    <nav aria-label="Main" className={s.nav}>
      <a href="#examples">Examples</a>
      <a href="#how-it-works">How it works</a>
      <button onClick={switchTheme} className={s.theme} aria-label="Theme" title="Switch light and dark themes">
        <svg width="18" height="18" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8.3" stroke="currentColor" strokeWidth="1.5" fill="none"/><path fill="currentColor" d="M10 2a8 8 0 0 0 0 16Z"/></svg>
        <span>Theme</span>
      </button>
      <div ref={menu} className={s.menu}>
        <button ref={trigger} aria-expanded={open} aria-controls="index" className={s.toggle} onClick={()=>setOpen(!open)}>
          Menu
          <svg width="18" height="18" aria-hidden="true"><path d={open?"M3 3L15 15M3 15L15 3":"M1 6H17M1 12H17"} stroke="currentColor" strokeWidth="1.5"/></svg>
        </button>
        <div id="index" hidden={!open} className={s.index} onClick={()=>setOpen(false)}>
          <a href="#top">Overview</a>
          <a href="#inspect">Agent permissions replay</a>
          <a href="#examples">Safety examples</a>
          <a href="#how-it-works">How it works</a>
          <a href="#pressure">AI manipulation</a>
          <a href="#brief">Create a test brief</a>
        </div>
      </div>
    </nav>
  </header>;
}
