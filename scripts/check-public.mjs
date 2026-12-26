import {existsSync, readFileSync, readdirSync} from "node:fs";
import {join,extname} from "node:path";
import assert from "node:assert/strict";

// Only scan served files and pre-rendered content. Private tests and source
// documents may legitimately exist elsewhere in the repository.
const forbidden = [
  /\bBH-\d{3}\b|expected_baseline|expected_candidate|bedtime test|toy speaker|story speaker|AI toys/i,
  /demo-suite\.json|demo-policy\.json|moonsentry\.openapi|MoonSentry-Codex|BUILD-BRIEF|Website-Prompt-v2|MoonSentry-Kit-v2|20 Signs/i,
  /-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|\bsk-(?:proj-)?[a-zA-Z0-9_-]{30,}|\bAKIA[A-Z0-9]{16}\b/,
  /(?:speaker|baffle|bedtime|studio|story-poster)[^/]{0,35}\.(?:glb|jpg|png|webp|avif)/i,
];
let count=0;
function scan(directory,rendered=false){
  for(const entry of readdirSync(directory,{withFileTypes:true})){
    const path=join(directory,entry.name);
    if(entry.isDirectory()){scan(path,rendered);continue;}
    if(rendered && !/\.(?:html|rsc|body|txt)$/.test(path))continue;
    assert.doesNotMatch(path,/\.(?:pdf|env|md|pem|key)$/i);
    const content=/^\.(?:html|js|css|json|txt|rsc|svg|map|xml|body)$/.test(extname(path))?readFileSync(path,"utf8"):"";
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
console.log("Checked "+count+" public files and the prerendered home page.");
