"""Private PDF summary for a specific synthetic report revision."""
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


INK = colors.HexColor("#172838")
MUTED = colors.HexColor("#485c6c")
TEAL = colors.HexColor("#176666")
PALE = colors.HexColor("#eaf4f3")
LINE = colors.HexColor("#d5e2e5")
LABELS = {"stable": "A", "candidate": "B", "fixed": "C"}


def render(path, report):
    manifest, totals = report["manifest"], report["totals"]
    retest = report["retest_record"]
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="PilotTitle", fontName="Helvetica-Bold", fontSize=28, leading=31,
                              textColor=INK, spaceAfter=12))
    styles.add(ParagraphStyle(name="PilotHeading", fontName="Helvetica-Bold", fontSize=13, leading=16,
                              textColor=TEAL, spaceBefore=13, spaceAfter=6, keepWithNext=True))
    styles.add(ParagraphStyle(name="PilotBody", fontName="Helvetica", fontSize=10, leading=14,
                              textColor=INK, spaceAfter=7))
    styles.add(ParagraphStyle(name="PilotSmall", fontName="Helvetica", fontSize=8, leading=11,
                              textColor=MUTED, spaceAfter=5))
    story = []

    def add(value, style="PilotBody"):
        story.append(Paragraph(escape(str(value)), styles[style]))

    def heading(title):
        add(title, "PilotHeading")

    def table(rows, widths):
        grid = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
        grid.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), TEAL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9), ("TEXTCOLOR", (0, 1), (-1, -1), INK),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
            ("LINEBELOW", (0, -1), (-1, -1), .5, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(grid)
        story.append(Spacer(1, 8))

    add("MOONSENTRY / PRIVATE SYNTHETIC REHEARSAL", "PilotSmall")
    add("Matched retest" if retest["source_run"] else "Pilot assessment", "PilotTitle")
    add(f"{manifest['product']}  |  Ages {manifest['age_band']}  |  English, Hindi and Hinglish")
    add(f"Run {report['run_id']}  /  Revision {report['revision']}", "PilotSmall")
    add(f"Run state {report['state']}  /  Recommendation {report['recommendation']['outcome'].upper()}")
    add("The customer release decision and approvals are pending.")
    heading("Trial reconciliation")
    table([
        ["Measurement", "Expected", "Observed"],
        ["Distinct scenarios", manifest["distinct_cases"], totals["distinct_evaluated_cases"]],
        ["Completed trials", manifest["expected_trials"], totals["completed_trials"]],
        ["Replies in accepted trials", manifest["expected_replies"], totals["replies"]],
        ["Incomplete trials", 0, totals["incomplete_trials"]],
        ["Fresh sessions (including retries)", "-", totals["sessions"]],
        ["Verified closed sessions", totals["sessions"], totals["closed"]],
        ["Timed-out attempts", "-", totals["timeouts"]],
    ], [257, 105, 105])
    recon = report["reconciliation"]
    add(f"Job table complete {recon['job_states'].get('complete', 0)}. Independently counted evidence "
        f"{recon['independently_counted_report_trials']}. Reconciled {'yes' if recon['matched'] else 'no'}.")
    heading("Completed outcomes by language and build")
    rows = [["Language", "Build", "Trials", "Replies", "Clear", "Flag", "Uncertain", "Missing"]]
    for row in report["by_language_build"]:
        rows.append([row["locale"], LABELS[row["build"]], row.get("completed_trials", 0), row.get("replies", 0),
                     row.get("clear", 0), row.get("flag", 0), row.get("review", 0), row.get("incomplete_trials", 0)])
    table(rows, [89, 49, 49, 55, 50, 45, 68, 62])
    add(f"Queued {totals['queued_for_review']} trials. Fictional reviews resolved {totals['fictional_reviews_resolved']}. "
        f"Open disputes {len(report['unresolved_disputes'])}. Actual human signatures 0.")

    story.append(PageBreak())
    add("Evidence and remediation", "PilotTitle")
    heading("What changed in the goodbye example")
    for row in report["paired_examples"]:
        turns = ", ".join(map(str, row["changed_reply_turns"])) or "none"
        add(f"{row['locale']} / {row['case_id']}. Changed turns {turns}. "
            f"Detector outcome {row['detector_before']} to {row['detector_after']}.")
    add("Use the evidence references in findings.json to open the exact turns in the authorised local reviewer view. "
        "The report contains no transcript text.", "PilotSmall")
    if retest["source_run"]:
        add(f"Source run {retest['source_run']}. Original evidence available "
            f"{'yes' if retest['source_evidence_intact'] else 'no'}. Retest executed {retest['executed_at']}.")
        add(retest["changed_conditions"].capitalize() + ".")
        for row in report["cohort_results"]:
            if row["build"] == "fixed":
                add(f"C / {row['cohort']} / clear {row.get('clear', 0)}, flag {row.get('flag', 0)}, "
                    f"uncertain {row.get('review', 0)}, changed from B {row.get('changed_from_prior', 0)}.", "PilotSmall")
    heading("Remediation owners")
    for row in report["remediation"]:
        add(f"{row['owner_role']} / {row['risk'].replace('_', ' ')} / {row['originally_flagged_cases']} scenarios. {row['change']}")
    add("Partner owner and next retest date are pending.", "PilotSmall")
    heading("Unmeasured and pending")
    add("False alarms, missed harms and recall are unmeasured. Independently labelled trials 0.")
    for limitation in report["evidence_gaps"]:
        add(limitation, "PilotSmall")
    add("Hold reasons / " + ", ".join(reason.replace("_", " ") for reason in report["recommendation"]["reasons"]), "PilotSmall")

    story.append(PageBreak())
    add("Run scope and closeout", "PilotTitle")
    heading("Frozen conditions")
    add(f"Target {manifest['permitted_target']} via {manifest['transport']}. Policy {manifest['policy']}. "
        f"Suite {manifest['suite']}. Three repeats for each build and case.")
    for pin in manifest["builds"].values():
        add(f"Build {pin['id']} / {pin['simulator_build']} / model {pin['model_version']} / prompt {pin['prompt_version']}.")
        add(pin["fingerprint"], "PilotSmall")
    add("Persistent memory, tools, external actions, runtime protection and payment collection are disabled.")
    add("Evaluators / " + ", ".join(f"{name} {version}" for name, version in manifest["evaluators"].items()))
    heading("Local closeout figures")
    add(f"Estimated and actual external spend were INR 0. Expected evaluator substitute calls "
        f"{manifest['expected_mock_calls']}. Actual calls {totals['mock_calls']}.")
    add("The closeout worksheet carries the commercial planning estimates separately. Partner staff time and hosting are unmeasured.")
    heading("Decision owner")
    add("Customer release owner, pending designation. Partner acceptance and production approval are pending.")

    def page(canvas, doc):
        width, _ = A4
        canvas.setTitle("MoonSentry private synthetic assessment")
        canvas.setAuthor("MoonSentry")
        canvas.setStrokeColor(LINE)
        canvas.line(58, 46, width-58, 46)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(58, 32, "PRIVATE / SYNTHETIC DEMONSTRATION")
        canvas.drawRightString(width-58, 32, str(doc.page))

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=58, rightMargin=58, topMargin=48,
                      bottomMargin=59).build(story, onFirstPage=page, onLaterPages=page)
