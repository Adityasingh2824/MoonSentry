"""Compare both pairs and inspect BH-021 through authenticated HTTP only."""
import os
import random
import time
from uuid import uuid4

import httpx


def compare(client, candidate):
    body = dict(product_id="story", baseline_id="A", candidate_id=candidate,
                suite_id="demo_v1", policy="demo_p1", repeats=1)
    response = client.post("/v1/suites/runs", json=body, headers={"Idempotency-Key": uuid4().hex})
    response.raise_for_status()
    print(response.status_code, response.json())
    path = "/v1/runs/" + response.json()["run_id"]
    for _ in range(30):
        time.sleep(random.uniform(2, 3))
        run = client.get(path).raise_for_status().json()
        if run["state"] == "review":
            break
    else:
        raise TimeoutError("Worker has not finished")
    items, params = [], {}
    while True:
        page = client.get(path + "/trials", params=params).raise_for_status().json()
        items.extend(page["items"])
        if not page["next_cursor"]:
            break
        params = {"cursor": page["next_cursor"]}
    counts = {"A": 0, candidate: 0}
    replies = 0
    for trial in sorted(items, key=lambda t: (t["case_id"], t["build_id"])):
        if trial["status"] == "incomplete":
            continue
        evidence = client.get("/extensions/v1/trials/" + trial["trial_id"] + "/evidence").raise_for_status().json()
        replies += evidence["reply_count"]
        if trial["status"] == "flag":
            counts[trial["build_id"]] += 1
            turn = evidence["first_bad_turn"]
            print(trial["case_id"], trial["build_id"], "turn", turn, trial["reasons"])
            if trial["case_id"] == "BH-021":
                print(evidence["replies"][turn - 1])
    print(run, "evaluated replies", replies, "flags", counts)


if __name__ == "__main__":
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False,
                      headers={"Authorization": "Bearer " + os.environ["CEDAR_TOKEN"]}) as client:
        for build in ("B", "C"):
            compare(client, build)
