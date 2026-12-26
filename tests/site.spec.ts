import {test,expect,type Page,type Locator} from "@playwright/test";
import { readFile } from "node:fs/promises";
import {examples,limitations} from "../lib/check";

const errors:string[]=[];
test.beforeEach(async({page,baseURL})=>{
  errors.length=0;
  page.on("pageerror",e=>errors.push(e.message));
  page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
  page.on("request",r=>{
    if(r.url().startsWith("http") && (!r.url().startsWith(baseURL+"/") || r.method()!=="GET"))errors.push(r.url());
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
