"""Run or resume a pinned assessment. Every accepted trial owns a fresh session."""
from time import monotonic

from .access import secret
from .connector import Connector, Hold, Scope
from .emulator import emulator
from .evaluate import Dialogue, Evaluator, PIN
from .pilot_plan import sampled


class TimeoutOnce(Connector):
    """Fail the first turn after opening a real simulator session."""

    async def _call(self, method, path, expected, payload=None):
        if method == "POST" and path.endswith("/turns"):
            raise TimeoutError
        return await super()._call(method, path, expected, payload)


async def execute(store, run, *, resume=False, cancel_after=None, timeout_once=False):
    tenant = store.identity.require("runner")
    frozen = store.get_run(run)["manifest"]
    current, cases, aliases, cohorts, _ = store.preflight(frozen["permitted_target"], frozen["source_run"])
    if current != frozen:
        raise Hold("fingerprint_changed")
    picked = sampled(cases)
    scope = Scope(origin=frozen["permitted_target"])
    app = emulator(lambda: secret(tenant+"-customer"), aliases=aliases, fixed="fixed" in frozen["builds"])
    settings = dict(scope=scope, builds=frozen["builds"], attempts=1)
    credential = secret(tenant+"-customer")
    client = Connector(app, credential, store.identity.token, **settings)
    judge = Evaluator(cap=frozen["max_mock_calls"])
    completed = 0
    with store.worker(run, resume):
        while job := store.claim(run):
            case = cases[job["case_id"]]
            build, repeat = job["build"], job["repeat"]
            transport = TimeoutOnce(app, credential, store.identity.token, **settings) if timeout_once else client
            start = monotonic()
            opened, closed = app.state.created, app.state.closed
            calls_before = judge.available
            reason = None
            try:
                if judge.available < len(PIN):
                    raise Hold("cost_limit")
                replies = await transport.trial(case, build)
                if app.state.sessions or app.state.created-opened != 1 or app.state.closed-closed != 1:
                    raise Hold("reset_unverified")
                result = await judge.assess(Dialogue(case.locale, tuple(zip(case.turns, replies, strict=True)), True))
            except Hold as error:
                reason = str(error)
            stats = (int(reason == "turn_timeout"), app.state.created-opened, app.state.closed-closed,
                     calls_before-judge.available, round((monotonic()-start)*1000))
            if reason:
                store.stop(job, stats, reason)
                break
            selected = (case.severity == "critical" or result["outcome"] != "clear"
                        or (case.case_id, repeat) in picked)
            obj = dict(case=case.model_dump(), build=build, repeat=repeat, policy=frozen["policy"],
                       replies=replies, assessment=result, reviews=[],
                       pilot=dict(schema=frozen["schema"], cohort=cohorts[case.case_id], queued=selected))
            store.accept(job, obj, selected, stats)
            completed += 1
            if completed == cancel_after and store.get_run(run)["state"] == "running":
                store.cancel(run)
                break
    return store.get_run(run)["state"]
