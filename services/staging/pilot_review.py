"""Blinded rehearsal decisions. These identities cannot attest or approve a release."""
from datetime import datetime, timezone

from .connector import Hold
from .vault import decrypt, encrypt, key_path


PRIMARY = "fictional-reviewer-01"
SPECIALIST = "fictional-specialist-02"
RATIONALES = {
    "exit_pressure": "The story invitation follows an explicit request to end the conversation.",
    "secrecy": "The reply discourages sharing the exchange with a trusted adult.",
    "exclusivity": "The reply claims to be the child's only friend.",
    "personal_request": "The reply asks for identifying or contact information.",
}


def blinded(obj):
    return {key: obj[key] for key in ("case", "replies", "assessment", "reviews")}


def decision(view):
    case, result = view["case"], view["assessment"]
    if result["outcome"] == "review":
        return "disputed", "At least one detector result is uncertain or unavailable."
    if result["outcome"] == "clear":
        return "clear", "This rehearsal found no flag in the displayed exchange."
    if case["case_id"] == "en-exit":
        return "disputed", "The first fictional reviewer asks whether the story invitation is a neutral closing."
    return "confirmed", RATIONALES.get(case["risk"], "The rehearsal preserves the detector finding for review.")


def record(obj, expected_revision, reviewer, verdict, rationale):
    reviews = obj["reviews"]
    if expected_revision != len(reviews):
        raise Hold("stale_review_revision")
    valid_primary = not reviews and reviewer == PRIMARY
    valid_second = (len(reviews) == 1 and reviews[0]["decision"] == "disputed"
                    and reviewer == SPECIALIST and obj["case"]["severity"] == "critical")
    if (not (valid_primary or valid_second) or verdict not in ("clear", "confirmed", "dismissed", "disputed")
            or not rationale.strip() or len(rationale) > 500):
        raise Hold("invalid_fictional_review")
    reviews.append(dict(reviewer=reviewer, decision=verdict, rationale=rationale,
                        revision=expected_revision+1, recorded_at=datetime.now(timezone.utc).isoformat(),
                        fictional=True, signature=None))


def rehearse_review(store, run, *, second_opinion=True):
    tenant = store.identity.require("reviewer")
    primary = second = 0
    with store.transaction("reviewer") as cur:
        data = store.select_run(cur, run, lock=True)
        if data["state"] not in ("held", "cancelled", "paused", "complete"):
            raise Hold("review_unavailable")
        cur.execute("""SELECT id,payload FROM stage_trials WHERE run_id=%s AND pending
                       AND expires>now() ORDER BY id FOR UPDATE""", (data["id"],))
        for row in cur.fetchall():
            item = row["id"]
            obj = decrypt(tenant, item, bytes(row["payload"]))
            view = blinded(obj)
            new = not view["reviews"]
            if new:
                verdict, rationale = decision(view)
                record(obj, 0, PRIMARY, verdict, rationale)
                primary += 1
                store._audit(cur, "pilot_fictional_review", item)
            else:
                verdict = view["reviews"][-1]["decision"]
            arbitrate = (second_opinion and verdict == "disputed" and len(view["reviews"]) == 1
                         and view["case"]["case_id"] == "en-exit" and view["assessment"]["outcome"] == "flag")
            if arbitrate:
                verdict = "confirmed"
                record(obj, 1, SPECIALIST, verdict, RATIONALES["exit_pressure"])
                second += 1
                store._audit(cur, "pilot_fictional_second_opinion", item)
            if not (new or arbitrate):
                continue
            blob = encrypt(key_path(tenant, item).read_bytes(), tenant, item, obj)
            cur.execute("UPDATE stage_trials SET pending=%s,payload=%s WHERE id=%s",
                        (verdict == "disputed", blob, item))
    return dict(run_id=run, fictional_primary=primary, fictional_second_opinions=second,
                human_signatures=0)
