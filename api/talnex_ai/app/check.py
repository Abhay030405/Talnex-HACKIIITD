"""Testing one project: what happens after a reviewer clicks its box.

  find the claims -> is the live link up? -> plan each claim -> the never-blame ladder for each -> summary

Every step is written to the chat (messages) as it happens, so the left side shows the test live. Only one test runs
at a time across the whole site (store.start_test). Anything that goes wrong on our side makes a claim "could not
test", never "broken": it never counts against anyone.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from talnex_ai.app import store
from talnex_ai.app.services import Services
from talnex_ai.claims.reader import extract_claims
from talnex_ai.formats import Claim, Result, TestPlan
from talnex_ai.login import TestAccount, new_test_account
from talnex_ai.safety.site_rules import RunLimits
from talnex_ai.testing.planner.planner import plan_claim
from talnex_ai.testing.proof_check import check_proof, devtools_notes, screens_for_check
from talnex_ai.testing.retries import LadderDeps, judge_claim, to_result
from talnex_ai.testing.runner.runner import run_plan

log = logging.getLogger("talnex.check")

SITE_TEXT_CHARS = 6000  # how much of the live page is read to find claims when nothing describes the project
VERDICT_WORDS = {"works": "Works", "partly_works": "Partly works", "broken": "Doesn't work",
                 "could_not_test": "Could not test"}


class Chat:
    """Writes the test's progress into the project's chat."""

    def __init__(self, sv: Services, project_id: str, test_id: str):
        self.sv, self.project_id, self.test_id = sv, project_id, test_id

    def say(self, kind: str, text: str, **data: Any) -> None:
        try:
            store.add_message(self.sv.pool, self.project_id, "agent", kind, text, data or None, self.test_id)
        except Exception as err:  # the chat must never stop the test
            log.warning("could not write a chat message: %s", err)


def start(sv: Services, project_id: str) -> str:
    """Start testing a project in the background. Raises store.Busy when another test is running."""
    test_id = store.start_test(sv.pool, project_id)
    threading.Thread(target=run_test, args=(sv, project_id, test_id), name=f"test-{test_id[:8]}", daemon=True).start()
    return test_id


def run_test(sv: Services, project_id: str, test_id: str) -> None:
    """The whole test of one project. Never raises: a problem on our side ends the test as failed."""
    chat = Chat(sv, project_id, test_id)
    try:
        project = store.get_project(sv.pool, project_id)
        if project is None:
            raise LookupError("the project no longer exists")
        side = store.project_side(sv.pool, project_id)
        verdicts = _test_project(sv, chat, project, side, test_id)
        summary = summarize(verdicts)
        chat.say("summary", summary, verdicts=verdicts)
        store.set_project_status(sv.pool, project_id, "done", summary)
        store.finish_test(sv.pool, test_id, "done")
    except Exception as err:
        log.exception("the test of project %s failed", project_id)
        chat.say("error", f"The test stopped because of a problem on our side ({type(err).__name__}). "
                          "Nothing here counts against the project. You can test it again.")
        store.set_project_status(sv.pool, project_id, "failed")
        store.finish_test(sv.pool, test_id, "failed", f"{type(err).__name__}: {err}"[:500])


def summarize(verdicts: dict[str, int]) -> str:
    tested = sum(n for v, n in verdicts.items() if v != "could_not_test")
    if not tested:
        return "Nothing could be tested on the live site."
    parts = [f"{verdicts[v]} {word.lower()}" for v, word in VERDICT_WORDS.items() if verdicts.get(v)]
    return f"Tested {tested} claim{'s' if tested != 1 else ''}: " + ", ".join(parts) + "."


def _test_project(sv: Services, chat: Chat, project: store.ProjectView, side: Optional[str],
                  test_id: str) -> dict[str, int]:
    since = datetime.now(timezone.utc)
    chat.say("text", f"Starting the test of {project.name}" + (f" at {project.live_url}." if project.live_url else "."))
    if not project.live_url:
        chat.say("error", "This project has no live link, so it could not be tested. That never counts against it.")
        return {}

    page = sv.tinyfish.fetch([project.live_url])[0]
    claims = find_claims(sv, chat, project, side, page.text if page.ok else "", test_id)
    if not claims:
        chat.say("error", "No claims could be found to test for this project.")
        return {}
    testable = [c for c in claims if c.testable]
    counts: dict[str, int] = {}
    for c in claims:
        if not c.testable:
            _finish(sv, chat, could_not_test(c.id, f"not testable on a live site: {c.untestable_reason}"), c)
            counts["could_not_test"] = counts.get("could_not_test", 0) + 1
    if not page.ok:
        why = f"the live link did not load ({page.error_code or 'no answer'})"
        chat.say("error", f"The live site did not load ({page.error_code or 'no answer'}). Nothing was marked broken.")
        for c in testable:
            _finish(sv, chat, could_not_test(c.id, why), c)
        counts["could_not_test"] = counts.get("could_not_test", 0) + len(testable)
        return counts

    limits = RunLimits(sv.cfg.limits.max_tries_per_claim, sv.cfg.limits.max_agent_runs_per_project)
    account = new_test_account()  # one per test, so a later claim can sign in to the account an earlier one made
    for number, claim in enumerate(testable, start=1):
        chat.say("claim", f"Claim {number} of {len(testable)}: {claim.text}", claim_id=claim.id,
                 group=claim.claim_group, importance=claim.importance)
        verdict = judge(sv, chat, project.id, project.live_url, claim, limits, since, test_id, account)
        counts[verdict] = counts.get(verdict, 0) + 1
    return counts


def find_claims(sv: Services, chat: Chat, project: store.ProjectView, side: Optional[str], page_text: str,
                test_id: str) -> list[Claim]:
    """What the project says it can do: the resume lines, the organizer's description, or else the live page."""
    if project.description.strip():
        source = "resume" if side == "recruiter" else "description"
        text = project.description if side != "recruiter" else "\n".join(
            f"- {line}" for line in project.description.splitlines() if line.strip())
        chat.say("text", "Reading what the project claims to do.")
    elif page_text.strip():
        source, text = "site", page_text[:SITE_TEXT_CHARS]
        chat.say("text", "Nothing describes this project, so its claims are read from the live page.")
    else:
        return []
    found = extract_claims(sv.model, text, source, project_name=project.name, job_id=test_id)
    saved = store.replace_claims(sv.pool, project.id, found.claims)
    if found.findings:
        chat.say("error", "Heads up: hidden text aimed at an AI checker was found. It was ignored.")
    chat.say("text", f"Found {len(saved)} claim{'s' if len(saved) != 1 else ''} to check.",
             claims=[{"id": c.id, "text": c.text, "testable": c.testable} for c in saved])
    return saved


def could_not_test(claim_id: str, reason: str) -> Result:
    return Result(claim_id=claim_id, verdict="could_not_test", confidence="low", reason=reason)


def _finish(sv: Services, chat: Chat, result: Result, claim: Claim) -> str:
    store.save_result(sv.pool, result)
    chat.say("verdict", f"{VERDICT_WORDS[result.verdict]}: {claim.text}", claim_id=claim.id,
             verdict=result.verdict, confidence=result.confidence, reason=result.reason,
             proof_keys=result.proof_keys[:4])
    return result.verdict


def choose_plan(plans: Sequence[TestPlan]) -> Optional[TestPlan]:
    """The plan that goes through the full ladder: the normal test, or the access test for sign-in claims."""
    for wanted in ("normal", "access"):
        for plan in plans:
            if plan.test_type == wanted:
                return plan
    return plans[0] if plans else None


def judge(sv: Services, chat: Chat, project_id: str, site_url: str, claim: Claim, limits: RunLimits,
          since: datetime, test_id: str, account: Optional[TestAccount] = None) -> str:
    """Test one claim through the never-blame ladder and save its result. Returns the verdict. Never raises."""
    account = account or new_test_account()
    way_in = account.way_in()
    try:
        plan = choose_plan(plan_claim(sv.model, claim, site_url=site_url, way_in=way_in, job_id=test_id))
        if plan is None:
            return _finish(sv, chat, could_not_test(claim.id, "no test could be planned for this claim"), claim)

        def on_event(kind: str, **data: Any) -> None:
            if kind == "step.record":
                chat.say("step", account.hide(f"Step {data.get('number')}: {data.get('label')}"),
                         observed=account.hide(data.get("observed")),
                         proof_key=data.get("proof_key"), url=data.get("url"))
            elif kind == "screen.frame" and data.get("proof_key"):
                store.set_live_key(sv.pool, test_id, data["proof_key"])
            elif kind == "run.started" and (data.get("try_number") or 1) > 1:
                chat.say("text", f"Trying again (try {data['try_number']}).")

        def run(p: TestPlan):
            return run_plan(pool=sv.pool, store_files=sv.files, tinyfish=sv.browser, client=sv.model, claim=claim,
                            plan=p, site_url=site_url, subject_id=project_id, limits=limits,
                            runner_cfg=sv.cfg.runner, uploads_root=sv.uploads_root, job_id=test_id,
                            connect=sv.connect, on_event=on_event, since=since, way_in=way_in,
                            secrets=account.secrets())

        def alternate(p: TestPlan, _previous) -> TestPlan:
            fresh = plan_claim(sv.model, claim, site_url=site_url, way_in=way_in, avoid=p, only=p.test_type, job_id=test_id)
            if not fresh:
                raise ValueError("no second plan")
            return fresh[0]

        def check(record, p: TestPlan):
            found = check_proof(sv.model, sv.files, claim_text=claim.text, expected_result=p.expected_result,
                                proof_keys=screens_for_check(record.steps), notes=devtools_notes(record.steps),
                                job_id=test_id, checks=p.checks)
            chat.say("check", account.hide(f"Independent check of the screenshots: {found.seen}"), outcome=found.outcome)
            return found

        deps = LadderDeps(fetch=lambda url: sv.tinyfish.fetch([url])[0], run=run, alternate=alternate, check=check,
                          wait_seconds=sv.cfg.limits.sleeping_host_wait_seconds,
                          on_trace=lambda line: chat.say("text", account.hide(line)))
        return _finish(sv, chat, to_result(claim.id, judge_claim(plan, site_url, deps)), claim)
    except Exception as err:  # a problem on our side is never the project's fault
        log.exception("testing claim %s hit a problem", claim.id)
        return _finish(sv, chat, could_not_test(claim.id, f"the test hit a problem on our side ({type(err).__name__})"),
                       claim)
