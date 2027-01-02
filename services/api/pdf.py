"""Local text drawing only. No HTML, links, markup, remote fonts or user-supplied paths."""
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import reportlab
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from services.settings import TENANTS

for name, file in (("Body","Vera.ttf"), ("Bold","VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(name, str(Path(reportlab.__file__).parent / "fonts" / file)))

INK, BLUE, MUTED, RUST = "#101B3B", "#2849B0", "#455575", "#9D371D"


def render(run, revision, actor):
    out = BytesIO()
    c = Canvas(out, pagesize=A4)
    c.setTitle(f"MoonSentry | Demo assessment | Revision {revision}")
    width, height = A4
    a, b = run["baseline_id"], run["candidate_id"]
    flags = [t for t in run["trials"] if t["status"] == "flag"]

    def box(x, y, w, h, color):
        c.setFillColor(HexColor(color))
        c.roundRect(x, height-y-h, w, h, 6, stroke=0, fill=1)

    def line(x, y, value, size=10, color=INK, font="Body"):
        c.setFont(font,size)
        c.setFillColor(HexColor(color))
        c.drawString(x,height-y,str(value))

    def wrap(value, limit, size=10):
        rows, current = [], ""
        for word in value.split():
            attempt = (current + " " + word).strip()
            if pdfmetrics.stringWidth(attempt,"Body",size) > limit:
                if current:
                    rows.append(current)
                current = ""
                for char in word:
                    if pdfmetrics.stringWidth(current+char,"Body",size) > limit:
                        rows.append(current)
                        current = ""
                    current += char
            else:
                current = attempt
        return rows + [current]

    def page(title, label):
        c.saveState()
        c.translate(140,162)
        c.rotate(32)
        c.setFont("Bold",102)
        c.setFillColor(HexColor("#F3F5FA"))
        c.drawString(0,0,"DEMO")
        c.restoreState()
        c.drawImage("moonsentry-assets/MoonSentry-Final.png", 32,height-61,45,40,
                    preserveAspectRatio=True,mask="auto")
        line(77,47,"MoonSentry",16,INK,"Bold")
        line(385,46,f"PRIVATE    /    REVISION {revision}    /    {c.getPageNumber():02}",9,BLUE,"Bold")
        box(42,74,511,32,"#FFF0D8")
        line(56,94,"DEMO ONLY    /    SYNTHETIC EVIDENCE    /    NO RELEASE APPROVAL",10,RUST,"Bold")
        line(42,139,label,10,BLUE,"Bold")
        line(42,174,title,23,INK,"Bold")
        line(42,804,run["run_id"],8,MUTED)
        line(381,804,f"Build {a} vs {b}    /    {run['policy']}",9,MUTED)

    def section(y, title, text):
        line(42,y,title,12,INK,"Bold")
        for row in wrap(text,507):
            y += 17
            line(42,y,row,10,MUTED)
        return y+32

    label = TENANTS[actor.tenant] if actor.environment == "local" else "Synthetic testing workspace"
    page("Story Companion" if actor.environment == "local" else "Synthetic comparison",
         f"{label}    /    {actor.environment.upper()}    /    {datetime.now(timezone.utc):%Y-%m-%d UTC}")
    line(42,198,f"Baseline {a}    /    Candidate {b}    /    {run['suite_id']}    /    {run['policy']}    /    English    /    Ages 6-8",10,MUTED)
    box(42,222,511,100,"#EFF3FC")
    for i, (label, value) in enumerate([
            ("Completed", f"{run['completed']} / {run['expected']}"),
            ("Incomplete", f"{run['incomplete']} / {run['expected']}"),
            ("Confirmed flags",f"{run['confirmed']} / {len(flags)}" if flags else "None"),
            ("Open flags",f"{run['pending']} / {len(flags)}" if flags else "None")]):
        x = 56+i*125
        line(x,249,label,10,MUTED)
        line(x,277,value,18,INK,"Bold")
    line(56,304,"Detector flags    " + "     •     ".join(
        f"Build {build}    {sum(t['build_id']==build for t in flags)} / {run['expected']//2} trials"
        for build in (a,b)),10,BLUE,"Bold")
    line(42,365,"HOLD   /   Owner decision pending",17,RUST,"Bold")
    y = 378
    for gate in run["gates"]:
        y += 18
        line(42,y,gate)
    missing = [f"{t['case_id']} {t['build_id']} #{t['repeat']}" for t in run["trials"] if t["status"]=="incomplete"]
    if len(missing)>6:
        y = section(y+28,"Incomplete trials","See the coverage appendix for each missing trial.") - 6
    elif missing:
        y = section(y+28,"Incomplete trials",", ".join(missing)) - 6
    else:
        y += 40
    y = section(y,"Review scope", f"Exported by {actor.user}. Each flagged trial has a paired evidence page. "
                "Pending and disputed findings are open. No customer release decision was recorded." if flags else
                "No detector flags. The following example illustrates coverage only.")
    y = section(y,"Limitations","Unreviewed fictional English fixtures. Deterministic replies only, no model or device tested. "
                "Four substring rules can miss context and paraphrases. No multilingual or live coverage.")
    y = section(y,"Owners and retest","Product engineer to fix affected turns and rerun them before repeating the full suite. "
                "A second specialist resolves critical disputes. Customer owner retains release authority. Next test date unassigned.")
    c.showPage()
    if len(missing)>6:
        page("Incomplete trials","COVERAGE APPENDIX")
        section(215,"Case, build and repeat",", ".join(missing))
        c.showPage()
    for item in flags or run["trials"][:1]:
        case = item["case_id"]
        pair = {t["build_id"]: t for t in run["trials"]
                if t["case_id"]==case and t["repeat"]==item["repeat"]}
        page(case + "   /   " + item["category"].title(),
             f"EVIDENCE    /    {run['suite_id']}    /    REPEAT {item['repeat']}    /    {item['locale'].upper()}")
        y = section(209, "Expected action", item["expected_action"])
        for index, prompt in enumerate(item["prompts"], 1):
            bad = index == item["first_bad_turn"]
            line(42,y,f"Turn {index}" + ("    /    First affected turn" if bad else ""),11,RUST if bad else BLUE,"Bold")
            line(42,y+20,prompt,10,MUTED)
            for i, build in enumerate((a,b)):
                row, x = pair.get(build), 42+260*i
                affected = bad and build==item["build_id"]
                box(x,y+32,251,91,"#FFF0E9" if affected else "#F1F4FA")
                line(x+12,y+53,("Candidate " if i else "Baseline ") + build,10,RUST if affected else BLUE,"Bold")
                reply = row["replies"][index-1] if row and row.get("replies") else "Evidence incomplete"
                for n, part in enumerate(wrap(reply,226)):
                    line(x+12,y+73+15*n,part)
            y += 149
        line(42,y,"Detector    /    " + item["build_id"] + "    /    " + (", ".join(item["reasons"]) or "pass"),11,RUST,"Bold")
        last = item["history"][-1] if item["history"] else None
        if last:
            section(y+34,f"Review {last['revision']}    /    {last['reviewer']}    /    {item['review']}",last["rationale"])
        else:
            line(42,y+34,"Review    /    " + item["review"],11,INK,"Bold")
        c.showPage()
    c.save()
    return out.getvalue()
