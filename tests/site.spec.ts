import {test,expect,type Page,type Locator} from "@playwright/test";
import { readFile } from "node:fs/promises";
import {examples,limitations} from "../lib/check";

const errors:string[]=[];
test.beforeEach(async({page,baseURL})=>{
  errors.length=0;
  page.on("pageerror",e=>errors.push(e.message));
  page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
  page.on("request",r=>{
    if(r.url().startsWith("http") && (!r.url().startsWith(baseURL+"/") || r.method()!=="GET" || new URL(r.url()).pathname.startsWith("/console") || new URL(r.url()).pathname.startsWith("/api/")))errors.push(r.url());
  });
});
test.afterEach(()=>expect(errors).toEqual([]));

async function downloaded(page:Page,button:Locator){
  const file=page.waitForEvent("download");
  await button.click();
  return readFile(await (await file).path(),"utf8");
}
async function seek(page:Page,p:number){
  await page.evaluate(t=>scrollTo(0,(document.querySelector("[data-phase]")!.clientHeight-innerHeight)*t),p);
  await page.waitForTimeout(280);
}
async function open(page:Page){
  await page.goto("/");
  await expect(page.locator("[data-ready]")).toHaveCount(1);
}
const button=(page:Page,name:string)=>page.getByRole("button",{name,exact:true});
const demo=(page:Page)=>page.locator("#examples");

test("direct links, explicit checks, frozen findings, reports and per-example reset",async({page})=>{
  await open(page);
  await page.getByRole("link",{name:"Run the safety demo"}).click();
  await expect(page).toHaveURL(/#examples$/);
  const first=demo(page).locator('[data-verdict="flag"]');
  const retest=demo(page).locator('[data-verdict="clear"]');
  for(const [i,item] of examples.entries()){
    await button(page,item.title).click();
    await expect(demo(page)).toContainText(item.request);
    if(i){
      await expect(first).toHaveCount(0);
      await button(page,"Check this output").click();
    }
    await expect(first).toContainText(item.explanation);
    await expect(demo(page).locator("mark")).toHaveText(["mail.send","Offer a retention credit","08:00","you will disappoint me"][i]);
    await button(page,"Try the correction").click();
    await expect(retest).toHaveCount(0);
    await expect(page.locator("[data-end]")).toHaveText(item.correction);
    const save=button(page,"Download example report");
    const pending=await downloaded(page,save);
    expect(pending).toContain(item.candidate);
    expect(pending).not.toContain("Retest");
    await button(page,"Run the retest").click();
    await expect(first).toHaveCount(1);
    await expect(retest).toContainText("No match for this rule");
    const report=await downloaded(page,save);
    for(const s of [item.title,item.request,item.candidate,item.correction,limitations,"Flagged by this rule","No match for this rule"]) expect(report).toContain(s);
    expect(report).not.toContain(examples[(i+1)%4].request);
  }
  await seek(page,.68);
  await expect(page.locator("[data-replay]")).toContainText("Agent permissions");
  await expect(page.locator("[data-end]")).toHaveText("mail.send");
  await page.locator("nav > a").first().click();
  await expect(page.locator("[data-end]")).toHaveText(examples[3].correction);
  await expect(retest).toHaveCount(1);
  await button(page,"Reset example").click();
  await expect(first).toHaveCount(0);
  await expect(retest).toHaveCount(0);
  await button(page,"Customer support").click();
  await expect(retest).toHaveCount(1);
});

test("draggable window and keyboard movement keep the line attached through reversal and refresh",async({page})=>{
  await open(page);
  const handle=page.locator("[data-drag]");
  const position=async()=> (await handle.boundingBox())!;
  const start=await position();
  await handle.focus();
  await page.keyboard.press("ArrowLeft");
  await expect.poll(async()=> (await position()).x).toBeCloseTo(start.x-16,0);
  await page.keyboard.press("Home");
  await expect.poll(async()=> (await position()).x).toBeCloseTo(start.x,0);
  await page.mouse.move(start.x+40,start.y+22);
  await page.mouse.down();
  await page.mouse.move(start.x-60,start.y-34,{steps:4});
  await page.mouse.up();
  await expect.poll(async()=> (await position()).x).toBeCloseTo(start.x-100,0);
  await seek(page,.71);
  const attached=async()=>page.evaluate(()=>{
    const s=document.querySelector<SVGPathElement>("[data-cross]")!;
    const end=s.getPointAtLength(s.getTotalLength()).matrixTransform(s.getScreenCTM()!);
    const mark=document.querySelector("[data-end]")!.getBoundingClientRect();
    const bridge=document.querySelector("[data-bridge]")!.getBoundingClientRect();
    return Math.max(Math.abs(bridge.left-end.x),Math.abs(bridge.right-mark.left),Math.abs(mark.bottom-1-end.y));
  });
  await expect.poll(attached).toBeLessThan(1);
  await seek(page,1.15);
  const delta=await page.evaluate(()=>document.querySelector("[data-inspector]")!.getBoundingClientRect().top-document.querySelector("#comparison")!.getBoundingClientRect().top);
  expect(Math.abs(delta)).toBeLessThan(1);
  await seek(page,0);
  expect((await position()).x).toBeCloseTo(start.x-100,0);
  await button(page,"Reset view").click();
  await expect.poll(async()=> (await position()).x).toBeCloseTo(start.x,0);
  await page.getByRole("link",{name:"Scroll to inspect"}).click();
  await expect(page.locator("[data-phase]")).toHaveAttribute("data-phase","crossing");
  await page.goto("/");
  await seek(page,.68);
  await page.reload();
  await expect(page.locator("[data-phase]")).toHaveAttribute("data-phase","crossing");
  await seek(page,.71);
  const point=await page.evaluate(()=>{
    const s=document.querySelector<SVGPathElement>("[data-cross]")!;
    const {x,y}=s.getPointAtLength(s.getTotalLength()*.55).matrixTransform(s.getScreenCTM()!);
    return {x,y};
  });
  await page.mouse.click(point.x,point.y);
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await button(page,"Inspect the rule").click();
  await expect(page.getByRole("dialog")).toContainText(examples[0].request);
  await page.keyboard.press("Escape");
  await expect(button(page,"Inspect the rule")).toBeFocused();
});

test("keyboard navigation, persistent theme, guide and local brief",async({page})=>{
  await page.emulateMedia({colorScheme:"dark"});
  await open(page);
  await expect(page.locator("html")).toHaveCSS("color-scheme","dark");
  await button(page,"Theme").click();
  await page.reload();
  await expect(page.locator("html")).toHaveCSS("color-scheme","light");
  const menu=button(page,"Menu");
  await menu.focus();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link",{name:"Overview"})).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
  await expect(menu).toHaveAttribute("aria-expanded","false");
  await page.getByRole("link",{name:"See how it works"}).click();
  await expect(page).toHaveURL(/#how-it-works$/);
  const steps=page.locator("#how-it-works button");
  for(const [i,term] of ["Only mail.draft","mail.send","Flagged by this rule","No match for this rule"].entries()){
    await steps.nth(i).click();
    await expect(page.locator("#how-it-works dl")).toContainText(term);
  }
  await menu.click();
  await page.getByRole("link",{name:"Create a test brief"}).click();
  await expect(page).toHaveURL(/#brief$/);
  const values=["Enterprise search","Inaccurate source details","Verify a proposed correction"];
  for(const [i,label] of ["Product type","Risk category","Testing goal"].entries())await page.getByLabel(label).selectOption({label:values[i]});
  await button(page,"Create a test brief").click();
  const brief=await downloaded(page,button(page,"Download test brief"));
  for(const text of values)expect(brief).toContain(text);
  await page.getByLabel("Product type").selectOption({index:0});
  await expect(button(page,"Download test brief")).toHaveCount(0);
  await page.getByRole("link",{name:"Back to top"}).click();
  await expect(page).toHaveURL(/#top$/);
});

test("switching reduced motion on and off restores the still and the interactive scene",async({page})=>{
  await open(page);
  await page.emulateMedia({reducedMotion:"reduce"});
  await expect(page.locator("[data-plain] [data-still]")).toBeVisible();
  await expect(page.locator("canvas")).toBeHidden();
  await page.emulateMedia({reducedMotion:"no-preference"});
  await expect(page.locator("[data-ready] canvas")).toBeVisible();
  await expect(page.locator("[data-still]")).toBeHidden();
  await page.setViewportSize({width:1024,height:500});
  await page.getByRole("link",{name:"Run the safety demo"}).click();
  await expect(page.locator("#dock")).toBeHidden();
  await expect(demo(page)).toContainText("Flagged by this rule");
});

for(const mode of ["reduced","no-webgl","phone"]){
  test(mode+" supports the check and retest with no overflow",async({page})=>{
    if(mode==="reduced")await page.emulateMedia({reducedMotion:"reduce"});
    if(mode==="no-webgl")await page.addInitScript(()=>{
      const get=HTMLCanvasElement.prototype.getContext;
      Object.defineProperty(HTMLCanvasElement.prototype,"getContext",{value:function(name:string,...args:unknown[]){
        return name==="webgl2"?null:Reflect.apply(get,this,[name,...args]);
      }});
    });
    if(mode==="phone")await page.setViewportSize({width:320,height:710});
    await page.goto("/");
    if(mode==="phone"){
      await open(page);
      const toggle=button(page,"Simulated action");
      await toggle.click();
      await expect(page.locator("#action-body")).toBeHidden();
      await toggle.click();
    }else{
      await expect(page.locator("[data-plain]")).toHaveCount(1);
      await expect(page.locator("[data-still]")).toBeVisible();
      const spacing=await page.evaluate(()=>document.querySelector("#comparison")!.getBoundingClientRect().top-document.querySelector("[data-pin]")!.getBoundingClientRect().bottom);
      expect(spacing).toBeGreaterThanOrEqual(0);
    }
    await button(page,"Inspect the rule").click();
    await page.getByRole("dialog").getByRole("link").click();
    await button(page,"Try the correction").click();
    await button(page,"Run the retest").click();
    await expect(demo(page)).toContainText("No match for this rule");
    for(const width of [320,390,720,768,1024]){
      await page.setViewportSize({width,height:width===720?450:800});
      await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBe(0);
    }
    await page.goto("/#examples");
    await expect(page.locator("#demo-title")).toBeInViewport();
  });
}


test("touch disclosure, pressure perspectives, local retest and disclosure recovery", async ({browser,baseURL})=>{
  const page=await browser.newPage({baseURL,viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  try {
    await page.goto("/");
    await button(page,"Simulated action").tap();
    await expect(page.locator("#action-body")).toBeHidden();
    await button(page,"Simulated action").tap();
    await button(page,"Menu").tap();
    await page.locator("#index").getByText("AI manipulation").tap();
    await expect(page.locator("#pressure h3")).toContainText("manipulation");
    await button(page,"Children").tap();
    await expect(page.locator("#pressure h3")).toContainText("child");
    await page.getByText("Test this learning assistant").tap();
    await expect(button(page,"Learning assistant")).toHaveAttribute("aria-pressed","true");
    await expect(demo(page).locator("mark")).toHaveText("you will disappoint me");
    await button(page,"Try the correction").tap();
    await button(page,"Run the retest").tap();
    await expect(demo(page)).toContainText("No match for this rule");
    await page.setViewportSize({width:844,height:390});
    await expect(page.locator("[data-drag]")).toBeHidden();
    await page.setViewportSize({width:390,height:844});
    await expect(demo(page)).toContainText("No match for this rule");
  } finally { await page.close(); }
});

test("keyboard-only skip, check, retest and reset at 200% equivalent layout", async ({page})=>{
  await page.setViewportSize({width:720,height:450});
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByText("Skip to the example controls")).toBeFocused();
  await page.keyboard.press("Enter");
  for(const example of examples){
    await page.keyboard.press("Tab");
    await expect(button(page,example.title)).toBeFocused();
  }
  for(const name of ["Check this output","Try the correction","Run the retest","Download example report","Reset example"]){
    if(name==="Check this output" || name==="Reset example") await page.keyboard.press("Tab");
    await expect(button(page,name)).toBeFocused();
    if(name!=="Download example report")await page.keyboard.press("Enter");
  }
  await expect(button(page,"Check this output")).toBeFocused();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(720);
});

test("run before WebGL, keep the selected case through late graphics and block service requests", async ({page})=>{
  let unlock!:()=>void;
  const ready=new Promise<void>(resolve=>{unlock=resolve;});
  await page.route("**/_next/static/**/*.js",async route=>{
    const response=await route.fetch();
    if((await response.text()).includes("THREE.WebGLRenderer"))await ready;
    await route.fulfill({response});
  });
  await page.goto("/",{waitUntil:"domcontentloaded"});
  await expect(page.locator("[data-limit]")).toHaveAttribute("visibility","visible");
  await expect(page.locator("[data-ready]")).toHaveCount(0);
  const calls:string[]=[];
  page.on("request",req=>{if(["xhr","fetch","ping","websocket"].includes(req.resourceType()))calls.push(req.url())});
  try{
    await page.getByRole("link",{name:"Run the safety demo"}).click();
    await expect(demo(page)).toContainText("Flagged by this rule");
    await button(page,"Customer support").click();
    await button(page,"Check this output").click();
    await button(page,"Try the correction").click();
    await button(page,"Run the retest").click();
    await expect(demo(page)).toContainText("No match for this rule");
    await downloaded(page,button(page,"Download example report"));
    expect(calls).toEqual([]);
  }finally{unlock()}
  await seek(page,0);
  await expect(page.locator("[data-ready]")).toHaveCount(1);
  await page.locator("nav > a").first().click();
  await expect(page.locator("[data-end]")).toHaveText(examples[1].correction);
});

test("join the measured rule after resizing and keep the inspector visible on retest", async ({page})=>{
  await open(page);
  for (const [width,height] of [[1024,768],[1440,900]]) {
    await page.setViewportSize({width,height});
    await page.waitForTimeout(360);
    await seek(page,.998);
    const distance=await page.evaluate(()=>{
      const line=document.querySelector<SVGPathElement>("[data-origin]")!;
      const end=line.getPointAtLength(line.getTotalLength()).matrixTransform(line.getScreenCTM()!);
      const rect=document.querySelector("#comparison")!.getBoundingClientRect();
      return Math.max(Math.abs(rect.top+.5-end.y),Math.abs(rect.right-end.x));
    });
    expect(distance).toBeLessThan(1);
  }
  await seek(page,0);
  await page.getByRole("link",{name:"Run the safety demo"}).click();
  await button(page,"Try the correction").click();
  await button(page,"Run the retest").click();
  await page.locator("[data-verdict=clear]").scrollIntoViewIfNeeded();
  await expect(page.locator("[data-inspector]")).toBeInViewport({ratio:1});
  await expect(page.locator("[data-inspector]")).toContainText("No match for this rule");
});

test("production denies private resources and never renders console data", async ({request})=>{
  for(const path of ["/console","/console/sign-in","/console/reports","/console/review","/console/comparisons"]){
    const response=await request.get(path);
    const body=await response.text();
    // Next may stream the outer shell before notFound resolves.
    expect(response.status()===404 || body.includes("NEXT_HTTP_ERROR_FALLBACK;404")).toBe(true);
    expect(body).not.toMatch(/Cedar Toys|Story Companion|BH-\d+|run_[a-f0-9]{32}|Sign in to the console/);
  }
  for (const path of ["/console/api/extensions/v1/local/session","/fixtures/demo-suite.json","/MoonSentry-Codex-Blueprint.pdf","/MoonSentry-Kit-v2/reference/BUILD-BRIEF.txt","/speaker.glb","/bedtime"]){
    expect((await request.get(path)).status()).toBe(404);
  }
});

test("theme contrast, direct links and inline actions",async({page})=>{
  for(const theme of ["light","dark"] as const){
    await page.emulateMedia({colorScheme:theme});
    await page.goto("/#inspect");
    await expect(page.locator("[data-phase]")).toHaveAttribute("data-phase","crossing");
    const ratios=await page.evaluate(()=>{
      const css=getComputedStyle(document.documentElement);
      const luminance=(property:string)=>{
        const rgb=css.getPropertyValue(property).trim().slice(1);
        const expanded=rgb.length===3?[...rgb].map(c=>c+c).join(""):rgb;
        return [0,2,4].map(i=>Number.parseInt(expanded.slice(i,i+2),16)/255)
          .map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4)
          .reduce((sum,c,i)=>sum+c*[.2126,.7152,.0722][i],0);
      };
      const bg=luminance("--paper");
      return ["--ink","--text","--signal","--trace"].map(name=>{
        const fg=luminance(name);
        return (Math.max(bg,fg)+.05)/(Math.min(bg,fg)+.05);
      });
    });
    expect(Math.min(...ratios.slice(0,3))).toBeGreaterThanOrEqual(4.5);
    expect(ratios[3]).toBeGreaterThanOrEqual(3);
  }
  await page.setViewportSize({width:320,height:710});
  for(const hash of ["examples","how-it-works","pressure","brief"]){
    await page.goto("/#"+hash);
    await expect(page.locator("#"+hash+" h2")).toBeInViewport();
    const small=await page.locator("#"+hash+" :is(button,a,select)").evaluateAll(els=>els.filter(el=>el.clientHeight<44).map(el=>el.textContent));
    expect(small).toEqual([]);
  }
});
