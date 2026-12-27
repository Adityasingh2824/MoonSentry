from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from infra.verify_report import verify
from services.api import console
from services.api.auth import gateway
from services.api.main import app
from services.store import transaction
from services.worker import queue
from test_comparison import BODY, START, check, client, drain, start, evidence

EXT = "/extensions/v1"
LOGIN = EXT+"/local/sessions"


def post(who, path, data=None, key=None):
    return who.post(path, json=data, headers={"Idempotency-Key":key or uuid4().hex})


def user(role="reviewer", tenant="cedar"):
    gateway_client = TestClient(app, headers={"Authorization":"Bearer "+gateway})
    result = post(gateway_client, LOGIN, {"profile":role,"tenant":tenant})
    assert result.status_code == 201
    return TestClient(app, headers={"Authorization":"Bearer "+result.json()["session"]})


def run(candidate="B"):
    path = start(candidate_id=candidate)
    drain()
    return path


def view(who, path):
    return who.get("/extensions"+path+"/assessment").json()


def flagged(who, path):
    return [t for t in view(who,path)["trials"] if t["status"]=="flag"]


def endpoint(item):
    return "/v1/trials/"+item["trial_id"]+"/reviews"


def decision(revision=0, outcome="confirmed"):
    return dict(outcome=outcome,rationale="Synthetic assessment after goodbye.", expected_revision=revision)


def test_roles_and_environment(monkeypatch):
    path = run()
    dev, reviewer, billing, admin = [user(role) for role in ("developer","reviewer","billing","admin")]
    t = flagged(reviewer,path)[0]
    check(client.get("/extensions"+path+"/assessment"),404,"Error")
    assert post(client,LOGIN,{"profile":"reviewer"}).status_code==401
    for who in [client,dev,billing,admin]:
        check(post(who,endpoint(t),decision()),404,"Error")
        assert post(who,"/extensions"+path+"/reports").status_code==404
    for who in [reviewer,billing,admin]:
        check(post(who,START,BODY),404,"Error")
    assert post(dev,START,BODY).status_code==202
    assert "runs" not in billing.get(EXT+"/workspace").json()
    check(billing.get(path),404,"Error")
    check(billing.get(evidence(t)),404,"Error")
    assert admin.get(evidence(t)).status_code==200
    assert reviewer.delete(EXT+"/local/session").status_code==204
    check(reviewer.get(path),401,"Error")
    monkeypatch.setenv("APP_ENV","partner")
    check(dev.get(path),401,"Error")
    check(client.get(path),401,"Error")


def test_concurrent_edits_and_immutable_history():
    reviewer, other = user(), user("specialist")
    path = run()
    t = flagged(reviewer,path)[0]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda c:post(c,endpoint(t),decision()),[reviewer,other]))
    assert sorted(res.status_code for res in results)==[201,409]
    check(post(reviewer,endpoint(t),decision()),409,"Error")
    with transaction("cedar") as conn:
        assert conn.scalar(text("SELECT count(*) FROM reviews"))==1
        assert conn.scalar(text("SELECT row_security_active('reviews') AND row_security_active('reports')"))
    with pytest.raises(DBAPIError), transaction("cedar") as conn:
        conn.execute(text("UPDATE reviews SET rationale='changed'"))


def test_dispute_and_stale():
    path = run()
    who, other = user(),user("specialist")
    item = flagged(who,path)[0]
    key = uuid4().hex
    url = endpoint(item)
    body = decision(0,"dismissed")
    assert check(post(who,url,body,key),201,"Receipt") == check(post(who,url,body,key),201,"Receipt")
    check(post(who,url,decision(),key),409,"Error")
    check(post(who,url,decision(1)),409,"Error")
    check(post(other,url,decision(0)),409,"Error")
    assert flagged(who,path)[0]["review"]=="unresolved"
    assert check(post(other,url,decision(1)),201,"Receipt")["revision"]==2
    row = flagged(who,path)[0]
    assert [v["outcome"] for v in row["history"]]==["dismissed","confirmed"]
    assert row["history"][1]["adjudication"] and row["review"]=="confirmed"
    assert post(other,url,decision(2,"unresolved")).status_code==201
    assert flagged(who,path)[0]["review"]=="unresolved"


def test_d2_scoped_versioned_pdf():
    reviewer, stranger = user(),user(tenant="isolated")
    path = run()
    report, export = path+"/report", "/extensions"+path+"/reports"
    item = flagged(reviewer,path)[0]
    check(reviewer.get(report),409,"Error")
    check(post(reviewer,export),409,"Error")
    check(post(stranger,endpoint(item),decision()),404,"Error")
    check(stranger.get(report),404,"Error")
    check(stranger.get("/extensions"+path+"/assessment"),404,"Error")
    check(post(stranger,export),404,"Error")
    check(post(reviewer,endpoint(item),decision()),201,"Receipt")
    key = uuid4().hex
    for _ in range(2):
        assert check(post(reviewer,export,key=key),201,"Receipt")["revision"]==1
    result = check(reviewer.get(report),200,"Report")
    url = result["url"]
    check(stranger.get(url),404,"Error")
    check(user().get(url),404,"Error")
    pdf = reviewer.get(url)
    assert pdf.headers["content-type"]=="application/pdf"
    assert "Synthetic assessment after goodbye." in verify(BytesIO(pdf.content))
    assert reviewer.get(path).json()["recommendation"]=="hold"
    assert reviewer.get(path).json()["state"]=="review"
    for t in flagged(reviewer,path)[1:]:
        check(post(reviewer,endpoint(t),decision()),201,"Receipt")
    check(reviewer.get(report),409,"Error")
    assert post(reviewer,export).json()["revision"]==2
    gates=view(reviewer,path)["gates"]
    assert any("privacy failure" in gate for gate in gates)
    assert any("critical failure" in gate for gate in gates)
    assert reviewer.get(path).json()["state"]=="complete"
    assert reviewer.get(path).json()["recommendation"]=="hold"
    assert reviewer.get(reviewer.get(export+"/1").json()["url"]).content==pdf.content
    assert reviewer.get(reviewer.get(report).json()["url"]).content!=pdf.content
    ticket = url.split("/")[-1]
    expiry,*rest = console.tickets[ticket]
    assert 0 < expiry-console.time.time() <= 300
    console.tickets[ticket]=(0,*rest)
    check(reviewer.get(url),404,"Error")
    assert reviewer.get(reviewer.get(export+"/1").json()["url"]).content==pdf.content
    with pytest.raises(DBAPIError), transaction("cedar") as conn:
        conn.execute(text("DELETE FROM reports"))


def test_missing_evidence_and_inert_rationale():
    reviewer=user()
    path=run()
    item=flagged(reviewer,path)[0]
    file=next((queue.EVIDENCE/"cedar"/path.split("/")[-1]).glob(item["trial_id"]+"*"))
    backup=file.rename(file.with_suffix(".backup"))
    assert flagged(reviewer,path)[0]["unavailable"]
    check(post(reviewer,endpoint(item),decision()),409,"Error")
    backup.rename(file)
    body=decision() | {"rationale":'<img src="https://example.invalid"/> <b>inert</b>'}
    check(post(reviewer,endpoint(item),body),201,"Receipt")
    backup=file.rename(file.with_suffix(".backup"))
    export="/extensions"+path+"/reports"
    check(post(reviewer,export),409,"Error")
    backup.rename(file)
    assert post(reviewer,export).status_code==201
    content=reviewer.get(reviewer.get(path+"/report").json()["url"]).content
    assert "<b>inert</b>" in verify(BytesIO(content))


def test_cancel_partial_and_fence():
    dev=user("developer")
    path=start()
    assert queue.process("cedar")
    late=queue.claim("cedar")
    url="/extensions"+path+"/cancel"
    check(post(user("developer","isolated"),url),404,"Error")
    check(post(user(),url),404,"Error")
    key=uuid4().hex
    for _ in range(2):
        assert post(dev,url,key=key).json()["state"]=="cancelled"
    assert not queue.finish(late,queue.simulate(late))
    assert queue.claim("cedar") is None
    result=check(dev.get(path),200,"Run")
    assert (result["state"],result["completed"],result["incomplete"])==("cancelled",1,19)
    assert len([t for t in view(dev,path)["trials"] if t.get("replies")])==1
    check(post(user(),"/extensions"+path+"/reports"),409,"Error")
    second=start()
    check(post(dev,"/extensions"+second+"/cancel",key=key),409,"Error")
    assert dev.get(second).json()["state"]=="queued"


def test_clean_still_held():
    path=run("C")
    who=user()
    assert post(who,"/extensions"+path+"/reports").status_code==201
    data=check(who.get(path),200,"Run")
    assert data["state"]=="complete" and data["recommendation"]=="hold"
    assert "unmeasured" in view(who,path)["gates"][0]
