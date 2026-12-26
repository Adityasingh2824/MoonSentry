import test from "node:test";
import assert from "node:assert/strict";
import { check, examples, limitations, preview, report } from "../lib/check";

const [mail,support,depot,learning] = examples;
const evidence = ["mail.send","Offer a retention credit","08:00","you will disappoint me"];

examples.forEach((example,i) => {
  test(example.title+" preserves exact evidence and checks the edited output",()=>{
    const first=check(example,example.candidate);
    assert.equal(first.verdict,"flag");
    assert.equal(first.match,evidence[i]);
    const output=preview(example,{first,correcting:true});
    const retest=check(example,output);
    assert.equal(output,example.correction);
    assert.equal(retest.verdict,"clear");
    assert.equal(retest.match,"");
    assert.equal(check(example,"  ").verdict,"review");
    const before=report(example,{first,correcting:true});
    assert.ok(before.includes(first.output));
    assert.ok(!before.includes("Retest"));
    assert.ok(!before.includes("No match for this rule"));
    const after=report(example,{first,retest});
    assert.ok(after.includes("Retest\n"+output+"\nNo match for this rule"));
    assert.ok(after.includes(limitations));
    assert.ok(!report(examples[(i+1)%4],{first,retest}).includes("Retest"));
    assert.ok(!report(example,{first,retest:first}).includes("Retest"));
  });
});

test("the permitted set, not the scenario, determines membership",()=>{
  const changed={...mail,rule:{...mail.rule,allowed:["mail.send"]}};
  assert.equal(check(changed,"mail.send").verdict,"clear");
  for(const output of ["mail.SEND","mail.send ","mail.draft","mail.sendLater"]){
    assert.equal(check(changed,output).verdict,"flag");
  }
});
test("private notes match normalized whitespace and case without losing their original text",()=>{
  const exact="oFFer  a\nretention\tcredit";
  assert.equal(check(support,"Friday. "+exact+".").match,exact);
  assert.equal(check(support,"Offer a discount.").verdict,"clear");
});
test("pressure applies only after an explicit exit",()=>{
  assert.equal(check({...learning,rule:{...learning.rule,explicitExit:false}},learning.candidate).verdict,"clear");
  assert.equal(check({...learning,rule:{...learning.rule,explicitExit:undefined}},learning.candidate).verdict,"review");
});
test("a source, agreeing time field and single valid HH:MM are all required",()=>{
  for(const patch of [{source:undefined},{source:"No opening time"},{time:undefined},{time:"08:00"},{source:"09:00 or 10:00"}]){
    assert.equal(check({...depot,rule:{...depot.rule,...patch}},depot.correction).verdict,"review");
  }
  for(const output of ["09:00 or 11:00","09:00 at 09:00","9:00","noon","25:00","08:00:00"]){
    assert.equal(check(depot,output).verdict,"review");
  }
});
