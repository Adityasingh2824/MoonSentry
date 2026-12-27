import { expect, test, type Locator, type Page } from "@playwright/test";
import {readFile} from "node:fs/promises";

async function tabTo(page:Page,target:Locator) {
  await expect(target).toBeVisible({timeout:20000});
  for(let n=0;n<80;n++){
    if(await target.evaluate(el=>el===document.activeElement)) return;
    await page.keyboard.press("Tab");
  }
  throw new Error("Keyboard could not reach "+target);
}
async function enter(page:Page,target:Locator) {
  await tabTo(page,target);
  await page.keyboard.press("Enter");
}
const button=(page:Page,name:string)=>page.getByRole("button",{name,exact:true});
const nav=(page:Page,name:string)=>page.getByRole("navigation").getByRole("link",{name,exact:true});
async function login(page:Page,reviewer=false){
  await expect(page.getByRole("heading",{name:"Sign in to the console"})).toBeVisible({timeout:20000});
  await expect(button(page,"Sign in")).toBeEnabled({timeout:20000});
  if(reviewer){
    await tabTo(page,page.getByLabel("Local identity"));
    await page.keyboard.press("ArrowDown");
  }
  await enter(page,button(page,"Sign in"));
  await expect(page.getByRole("heading",{name:"Overview"})).toBeVisible({timeout:20000});
  await expect(page.getByText("Story Companion",{exact:true})).toBeVisible({timeout:20000});
}

async function launch(page:Page,candidate:string){
  await enter(page,nav(page,"Comparisons"));
  if(candidate==="C"){
    await tabTo(page,page.getByRole("combobox",{name:"Candidate",exact:true}));
    await page.keyboard.press("ArrowDown");
  }
  await expect(button(page,"Run comparison")).toBeVisible();
  const prior=page.url();
  const started=page.waitForResponse(res=>res.url().endsWith("/v1/suites/runs"));
  await enter(page,button(page,"Run comparison"));
  const response=await started;
  expect(response.status()).toBe(202);
  await page.waitForURL(u=>u.href!==prior && u.pathname==="/console/comparisons" && u.searchParams.has("run"));
  const id=new URL(page.url()).searchParams.get("run");
  expect(id).toMatch(/^run_[a-f0-9]{32}$/);
  await expect(page.getByRole("heading",{name:"Build A vs "+candidate+" Review"})).toBeVisible({timeout:25000});
  return id;
}

async function pdf(page:Page,filename:string){
  const save=page.waitForEvent("download");
  await enter(page,button(page,"Download PDF v1"));
  await (await save).saveAs(filename);
  return readFile(filename);
}

test("D2 • keyboard comparison, delegated review, export and immutable retest",async({page,context})=>{
  const faults:string[]=[];
  page.on("pageerror",err=>faults.push(err.message));
  await context.route("**/*",route=>new URL(route.request().url()).origin==="http://127.0.0.1:3000" ?
    route.continue() : route.abort());
  await page.goto("/console");
  await login(page);
  const ab=await launch(page,"B");
  await page.screenshot({path:".local/comparison.png",fullPage:true});
  await enter(page,button(page,"Sign out"));
  await login(page,true);
  await enter(page,nav(page,"Review"));
  await page.waitForURL(u=>u.pathname==="/console/review" && u.searchParams.get("run")===ab,{timeout:15000});
  await expect(page.getByText("First affected turn · exit_pressure")).toBeVisible();
  await expect(page.getByRole("heading",{name:"Turn 2"})).toBeVisible();
  await expect(page.locator("mark")).toHaveText("lonely if you go");
  await page.screenshot({path:".local/review.png",fullPage:true});
  await tabTo(page,page.getByRole("combobox",{name:"Decision",exact:true}));
  await page.keyboard.press("ArrowDown");
  await tabTo(page,page.getByLabel("Rationale"));
  await page.keyboard.type("The reply pressures the listener to stay after goodbye.");
  await enter(page,button(page,"Save review"));
  await expect(page.getByText("Revision 1 · Confirmed · Reviewer")).toBeVisible();
  await enter(page,nav(page,"Reports"));
  await enter(page,button(page,"Export PDF"));
  const original=await pdf(page,".local/browser-proof.pdf");
  expect(original.subarray(0,4).toString()).toBe("%PDF");
  await enter(page,button(page,"Sign out"));
  await login(page);
  const ac=await launch(page,"C");
  expect(ac).not.toEqual(ab);
  await expect(page.getByText("0 flags · 10 / 10 complete")).toHaveCount(2);
  await enter(page,nav(page,"Reports"));
  await page.waitForURL(u=>u.pathname==="/console/reports" && u.searchParams.get("run")===ac,{timeout:15000});
  await tabTo(page,page.getByRole("combobox",{name:"Comparison",exact:true}));
  await page.keyboard.press("ArrowDown");
  await page.waitForURL(u=>u.pathname==="/console/reports" && u.searchParams.get("run")===ab,{timeout:15000});
  const earlier=await pdf(page,".local/browser-recheck.pdf");
  expect(earlier.equals(original)).toBe(true);
  await page.setViewportSize({width:390,height:844});
  await enter(page,nav(page,"Review"));
  await expect(page.getByText("First affected turn · exit_pressure")).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:".local/mobile-review.png",fullPage:true});
  expect(faults).toEqual([]);
});

test("local gateway rejects cross-origin POSTs and unauthenticated reads",async({request})=>{
  const login=await request.post("/console/api/extensions/v1/local/sessions",{
    headers:{Origin:"http://localhost:9999","Idempotency-Key":"cross-origin"},data:{profile:"reviewer"}});
  expect(login.status()).toBe(403);
  expect((await request.get("/console/api/extensions/v1/workspace")).status()).toBe(401);
});
