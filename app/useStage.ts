import { useCallback,useLayoutEffect,useRef,useState,type RefObject } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ease,eye,H,mix,selected,vertex,W,type Motion } from "../scene/field";
import type {createMesh} from "../scene/mesh";

const clamp=(n:number,a:number,b:number)=>Math.max(a,Math.min(n,b));
const format=(n:number)=>n.toFixed(2);
type Mesh=ReturnType<typeof createMesh>;

export function useStage(ref:RefObject<HTMLElement|null>){
  const [docked,setDocked]=useState(false);
  const actions=useRef({reset:()=>{},position:()=>{}});
  useLayoutEffect(()=>{
    gsap.registerPlugin(ScrollTrigger);
    const root=ref.current!;
    const get=<T extends Element=HTMLElement>(name:string)=>root.querySelector<T>("[data-"+name+"]")!;
    const pin=get("pin"), art=get("art"), panel=get("inspector"), handle=get("drag");
    const canvas=root.querySelector("canvas")!;
    const slot=document.getElementById("dock")!, comparison=document.getElementById("comparison")!;
    const reduced=matchMedia("(prefers-reduced-motion: reduce)");
    const narrow=matchMedia("(max-width:760px), (max-height:580px)");
    const scheme=matchMedia("(prefers-color-scheme:dark)");
    const fine=matchMedia("(pointer:fine)");
    const motion:Motion={bend:0,unroll:0,dock:0,pitch:0,yaw:0,lineY:H,left:0,right:W};
    const clock={progress:0};
    const offset={x:0,y:0},pointer={x:0,y:0};
    let drag:{x:number;y:number;dx:number;dy:number}|undefined;
    let mesh:Mesh|undefined;
    let timeline:gsap.core.Timeline|undefined;
    let live=true, visible=true, fallback=false, frame=0, refreshFrame=0;
    let width=0,height=0,baseX=0,baseY=0;
    let isDocked=false;
    const setDock=(value:boolean)=>{
      if(value!==isDocked){isDocked=value;setDocked(value);}
    };
    const path=get("cross"), origin=get("origin"), hit=get("hit"), node=get("node");
    const boundary=get("limit"), caption=get("caption"), bridge=get("bridge"),introBlock=get("intro"),tip=get("tip");
    const dark=()=>getComputedStyle(document.documentElement).colorScheme==="dark";
    function project(u:number) {
      if(mesh)return mesh.project(u,selected,motion);
      const p=vertex(u,selected), k=eye/(eye-p.z);
      return [W/2+p.x*k,H/2-p.y*k];
    }

    function draw() {
      frame=0;
      if(!live||document.hidden||!width||!height)return;
      const compact=narrow.matches;
      const p=clock.progress;
      const dock=ease(p,.73,1);
      const unwound=ease(p,.2,.475);
      const tilt=(1-unwound)*(1-ease(p,.01,.24));
      const box=art.getBoundingClientRect(), target=comparison.getBoundingClientRect();
      const slotBox=slot.getBoundingClientRect();
      const full=pin.clientHeight;
      const gutter=width-slotBox.right;
      const margin=clamp(gutter,16,84);
      const pw=panel.offsetWidth,ph=panel.offsetHeight;
      const openingX=width-margin-pw-Math.max(0,(width-960)*.078);
      const openingY=Math.min(full-ph-90,full*.615);
      const finishY=full+parseFloat(getComputedStyle(slot.parentElement!).marginTop);
      baseX=mix(openingX,slotBox.left,dock);
      baseY=mix(openingY-full*.092*unwound,finishY,dock);
      const introHeight=introBlock.offsetHeight;
      // Clamp only the rendered offset so reversing never mutates a user's drag.
      const belowCopy = openingX+offset.x<width*.66 || p>.13;
      const minY=belowCopy?Math.min(full*.54,full-ph-74):Math.min(100,full*.16);
      if(!compact){
        offset.x=clamp(offset.x,margin-openingX,width-margin-pw-openingX);
        const dy=clamp(offset.y,Math.min(0,minY-baseY),full-ph-74-baseY);
        if(drag)offset.y=dy;
        const x=baseX+offset.x*(1-dock),y=baseY+dy*(1-dock);
        panel.style.setProperty("--baseX",baseX+"px");
        panel.style.setProperty("--baseY",baseY+"px");
        panel.style.setProperty("--dx",x-baseX+"px");
        panel.style.setProperty("--dy",y-baseY+"px");
      }
      const phase=p<.22?"opening":p<.34?"request":p<.49?"rule":p<.73?"crossing":"landing";
      if(root.dataset.phase!==phase) root.dataset.phase=phase;
      setDock(dock===1 && !compact && !fallback && !reduced.matches);
      panel.toggleAttribute("data-fixed",isDocked);
      followTable();
      // Compute the target in the final sticky frame, independent of how far
      // below the stage the browser subsequently scrolls.
      const handoff=ease(p,.88,.99);
      motion.lineY=(mix(finishY+target.top-slotBox.top,target.top-box.top,handoff)+.5)*H/height;
      comparison.toggleAttribute("data-joining",p>.72 && dock<1);
      motion.left=target.left*W/width;
      motion.right=target.right*W/width;
      motion.bend=ease(p,0,.23)*(1-unwound);
      motion.unroll=unwound;
      motion.dock=dock;
      motion.pitch=pointer.y*.054*tilt+Math.sin(unwound*Math.PI)*.58-motion.bend*.12;
      motion.yaw=pointer.x*.077*tilt+motion.bend*.14;
      if(mesh && visible && dock<1){
        mesh.render(motion,dark());
        art.dataset.ready="true";
      }
      const tablet=compact?0:1-ease(width,760,1024);
      const limitX=W*(.55-.082*tablet);
      const junction=.293-.03*tablet;
      const crossing=ease(p,.48,.66);
      const peel=ease(p,.03,.27);
      const raise=ease(p,.23,.46)*(1-ease(p,.71,.85));
      const mark=get("end").getBoundingClientRect();
      const panelBox=panel.getBoundingClientRect();
      const baseline=H*.62;
      const ruleY=H*.915-440*raise;
      const intro=1-ease(p,.025,.19);
      const [px,py]=project(junction);
      const sx=mix(mix(px,limitX,unwound),motion.right,dock);
      const sy=mix(mix(py,baseline,peel),motion.lineY,dock);
      const reverse=panelBox.left+pw/2<box.left+sx*width/W;
      const tx=compact?W*.91:((reverse?panelBox.right:panelBox.left)-box.left)*W/width;
      const ty=compact?H*.76:(mark.bottom-box.top-1)*H/height;
      const length=intro+crossing*(1-ease(p,.75,.94));
      bridge.hidden=compact||length<.999||dock===1;
      if(!bridge.hidden){
        bridge.style.top=mark.bottom-panelBox.top-3+"px";
        bridge.style.left=(reverse?mark.right-panelBox.left-1:-1)+"px";
        bridge.style.width=(reverse?panelBox.right-mark.right:mark.left-panelBox.left)+"px";
      }
      const ex=mix(sx,tx,length),ey=mix(sy,ty,length);
      const dist=ex-sx;
      const curve="M"+format(sx)+" "+format(sy)+"C"+format(sx+dist*.48)+" "+format(sy-100*intro)+" "+format(ex-dist*.38)+" "+format(ey)+" "+format(ex)+" "+format(ey);
      let lead="";
      for(let i=0;i<=66;i++){
        const t=i/66;
        const [ax,ay]=project(junction*t);
        const lineX=mix(motion.left,motion.right,t);
        const x=mix(mix(ax,limitX*t,unwound),lineX,dock);
        const y=mix(mix(ay,baseline,peel*mix(t*t*(3-2*t),1,unwound)),motion.lineY,dock);
        lead+=(i===0?"M":"L")+format(x)+" "+format(y);
      }
      origin.setAttribute("d",lead);
      path.setAttribute("d",curve);
      hit.setAttribute("d",lead+curve);
      node.setAttribute("cx",String(sx));
      node.setAttribute("cy",String(sy));
      node.setAttribute("stroke",length>.01?"var(--trace)":"currentColor");
      node.setAttribute("rx",String((1-dock)*6.2*W/width));
      node.setAttribute("ry",String((1-dock)*6.2*H/(compact?1.14*height:height)));
      const guide=raise>0?raise:intro;
      const top=raise>0?ruleY:sy-165*intro;
      boundary.setAttribute("visibility",guide?"visible":"hidden");
      boundary.setAttribute("transform","translate("+sx+" "+top+") scale(1 "+(raise||.74*intro)+")");
      root.style.setProperty("--progress",String(p));
      const dx=4.5*W/width,dy=4.5*H/height;
      tip.setAttribute("d",compact?"M"+(ex-dx)+" "+(ey-dy)+"L"+(ex+dx)+" "+(ey+dy)+"M"+(ex-dx)+" "+(ey+dy)+"L"+(ex+dx)+" "+(ey-dy):"");
      caption.style.top=top/H*100+"%";
      caption.style.left=sx/W*100+"%";
      caption.hidden=guide<.76;
      art.style.visibility=dock===1?"hidden":"";
      const lift=ease(p,0,.2)*(introHeight+introBlock.offsetTop);
      root.style.setProperty("--lift",-lift+"px");
      get("replay").style.visibility=p<.12?"hidden":"";
      root.style.setProperty("--shift",Math.max(0,introHeight+40-lift)+"px");
    }

    // After landing, keep the same inspector within the bounds of its grid column.
    function followTable(){
      if(!isDocked)return;
      const rect=slot.getBoundingClientRect();
      const top=clamp(86,rect.top,Math.max(rect.top,rect.bottom-panel.offsetHeight));
      panel.style.setProperty("--baseY",top+"px");
    }
    function request(){
      if(!frame && !document.hidden)frame=requestAnimationFrame(draw);
    }
    function measure(){
      width=art.clientWidth;height=art.clientHeight;
      mesh?.resize(width,height);
      request();
    }
    function setup(){
      timeline?.scrollTrigger?.kill();
      timeline?.kill();
      const plain=reduced.matches||fallback;
      const activeAnchor=location.hash && document.getElementById(location.hash.slice(1));
      const anchorTop=activeAnchor && activeAnchor.getBoundingClientRect().top;
      root.toggleAttribute("data-plain",plain);
      clock.progress=0;
      if(!plain){
        const compact=narrow.matches;
        timeline=gsap.timeline({
          scrollTrigger:{trigger:compact?art:root,start:"top top",end:compact?"bottom top":"bottom bottom",
            scrub:true,invalidateOnRefresh:true,onRefresh:measure},
          onUpdate:request
        });
        timeline.to(clock,{progress:compact?.03:1,duration:1,ease:"none"});
      }
      measure();
      if(activeAnchor && typeof anchorTop==="number" && Math.abs(anchorTop)<180){
        window.scrollBy(0,activeAnchor.getBoundingClientRect().top-anchorTop);
      }
    }
    const reset=()=>{
      offset.x=offset.y=pointer.x=pointer.y=0;
      request();
    };
    actions.current={reset,position:measure};

    function move(e:PointerEvent){
      if(drag){
        offset.x=drag.dx+e.clientX-drag.x;offset.y=drag.dy+e.clientY-drag.y;
      }else if(visible && fine.matches && !narrow.matches && clock.progress<.22 && !reduced.matches && mesh){
        pointer.x=e.clientX/width*2-1;pointer.y=e.clientY/height*2-1;
      }else return;
      request();
    }
    function start(e:PointerEvent) {
      if(clock.progress>=.73||e.button!==0||narrow.matches)return;
      handle.setPointerCapture(e.pointerId);
      drag={x:e.clientX,y:e.clientY,dx:offset.x,dy:offset.y};
    }
    function release(){ drag=undefined; }
    function key(e:KeyboardEvent){
      if(clock.progress>=.73)return;
      const step=e.shiftKey?48:16;
      switch(e.key){
        case "Home":reset();break;
        case "ArrowLeft":offset.x-=step;break;
        case "ArrowRight":offset.x+=step;break;
        case "ArrowUp":offset.y-=step;break;
        case "ArrowDown":offset.y+=step;break;
        default:return;
      }
      e.preventDefault();
      request();
    }
    function resize(){
      cancelAnimationFrame(refreshFrame);
      refreshFrame=requestAnimationFrame(()=>{measure();timeline?.scrollTrigger?.refresh();});
    }
    function releaseMesh(){
      mesh?.dispose();
      mesh=undefined;
      delete art.dataset.ready;
    }
    function lose(){
      fallback=true;
      releaseMesh();
      setup();
    }
    async function load(){
      if(reduced.matches||mesh||fallback)return;
      try{
        const {createMesh}=await import("../scene/mesh");
        if(!live||reduced.matches||mesh||fallback)return;
        const gl=canvas.getContext("webgl2",{antialias:true,alpha:true});
        if(!gl){lose();return;}
        mesh=createMesh(canvas,gl);
        measure();
      }catch{if(live)lose();}
    }
    function media(){
      if(reduced.matches)releaseMesh();
      setup();
      void load();
    }
    const observer=new ResizeObserver(resize);
    [pin,art,comparison,slot,panel].forEach(el=>observer.observe(el));
    const intersection=new IntersectionObserver(([entry])=>{
      visible=entry.isIntersecting;
      request();
    });
    intersection.observe(root);
    const theme=new MutationObserver(request);
    theme.observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
    handle.addEventListener("pointerdown",start);
    handle.addEventListener("lostpointercapture",release);
    handle.addEventListener("keydown",key);
    canvas.addEventListener("webglcontextlost",lose);
    window.addEventListener("pointermove",move,{passive:true});
    document.addEventListener("visibilitychange",request);
    window.addEventListener("pageshow",resize);
    window.addEventListener("scroll",followTable,{passive:true});
    scheme.addEventListener("change",request);
    narrow.addEventListener("change",setup);
    reduced.addEventListener("change",media);
    document.fonts.ready.then(()=>{if(live)resize();});
    setup();
    const ready=requestAnimationFrame(load);
    return ()=>{
      live=false;
      cancelAnimationFrame(ready);
      cancelAnimationFrame(frame);
      cancelAnimationFrame(refreshFrame);
      observer.disconnect();theme.disconnect();intersection.disconnect();
      timeline?.scrollTrigger?.kill();timeline?.kill();
      scheme.removeEventListener("change",request);
      narrow.removeEventListener("change",setup);
      reduced.removeEventListener("change",media);
      handle.removeEventListener("pointerdown",start);
      handle.removeEventListener("lostpointercapture",release);
      handle.removeEventListener("keydown",key);
      canvas.removeEventListener("webglcontextlost",lose);
      window.removeEventListener("pointermove",move);
      document.removeEventListener("visibilitychange",request);
      window.removeEventListener("pageshow",resize);
      window.removeEventListener("scroll",followTable);
      releaseMesh();
    };
  },[ref]);
  const reset=useCallback(()=>actions.current.reset(),[]);
  const position=useCallback(()=>actions.current.position(),[]);
  return {docked,reset,position};
}
