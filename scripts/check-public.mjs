import {existsSync, readFileSync, readdirSync} from "node:fs";
import {join,extname} from "node:path";
import assert from "node:assert/strict";

// Only scan served files and pre-rendered content. Private tests and source
// documents may legitimately exist elsewhere in the repository.
const forbidden = [
  /%PDF-\d|run_[a-f0-9]{32}|trial_[a-f0-9]{32}|Cedar Toys|Story Companion|demo_v1|demo_p1/i,
  /(?:POSTGRES_PASSWORD|CONSOLE_GATEWAY|CEDAR_TOKEN)\s*[:=]\s*["']?[\w-]{10,}/,
  /\bBH-\d{3}\b|expected_baseline|expected_candidate|bedtime test|toy speaker|story speaker|AI toys/i,
  /demo-suite\.json|demo-policy\.json|moonsentry\.openapi|MoonSentry-Codex|BUILD-BRIEF|Website-Prompt-v2|MoonSentry-Kit-v2|20 Signs/i,
  /-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|\bsk-(?:proj-)?[a-zA-Z0-9_-]{30,}|\bAKIA[A-Z0-9]{16}\b/,
  /(?:speaker|baffle|bedtime|studio|story-poster)[^/]{0,35}\.(?:glb|jpg|png|webp|avif)/i,
];
// Compare against private fixture text locally, without printing it on failure.
const privateStrings = new Set();
function collect(value){
  if(typeof value==="string" && value.length>=14)privateStrings.add(value);
  if(value && typeof value==="object")Object.values(value).forEach(collect);
}
for(const example of JSON.parse(readFileSync("fixtures/demo-suite.json","utf8")).cases){
  collect(example.turns);
  collect(example.rubric);
}
let count=0;
function scan(directory,rendered=false){
  for(const entry of readdirSync(directory,{withFileTypes:true})){
    const path=join(directory,entry.name);
    if(entry.isDirectory()){scan(path,rendered);continue;}
    if(rendered && !/\.(?:html|rsc|body|txt)$/.test(path))continue;
    assert.doesNotMatch(path,/\.(?:pdf|env|md|pem|key)$/i);
    const bytes=readFileSync(path);
    assert.notEqual(bytes.subarray(0,5).toString(),"%PDF-",path);
    const content=/^\.(?:html|js|css|json|txt|rsc|svg|map|xml|body)$/.test(extname(path))?bytes.toString("utf8"):"";
    for(const phrase of privateStrings)assert.ok(!content.includes(phrase) && !content.includes(JSON.stringify(phrase).slice(1,-1)),"Private assessment text in "+path);
    for(const pattern of forbidden)assert.ok(!pattern.test(path+"\n"+content),"Unexpected public content in "+path+" matching "+pattern);
    count++;
  }
}
if (existsSync("public")) scan("public");
scan(".next/static");
scan(".next/server/app",true);
const html=readFileSync(".next/server/app/index.html","utf8");
assert.ok(html.includes("Where does your AI")&&html.includes("Run the safety demo"));
assert.doesNotMatch(html,/\b(?:quiet|real)\b|\/(?:dashboard|billing|auth|private)\//i);
assert.doesNotMatch(html,/\b(?:speaker|bedtime|cutaway|preloader|dither)\b|instrument serif/i);
console.log("Checked "+count+" public files and the prerendered home page against "+privateStrings.size+" private strings.");
