"""Run the evaluation: `python -m legallens.evaluate` (needs GOOGLE_API_KEY, and a built Corpus).

Asks every golden case through the endpoint in plain-RAG and CRAG modes against the real
Corpus, writes its results into a Markdown report (default `backend/evaluation/report.md`) and
prints them. Every kind of run replaces only its own results in the report.

Adding `--draw-labels` to that run also draws about 30 claims from the CRAG answers for a person
to label, to check the faithfulness judge. It writes `claims_to_label.md`, which opens with how to
fill it in, and `claims_judged.json`, the judge's verdicts on the same claims, beside the report.
It refuses to start when `claims_to_label.md` already has labels.

`python -m legallens.evaluate --score-labels` compares the labels in `claims_to_label.md` with the
judge's verdicts: how often they agree for each verdict, and every disagreement. It needs no keys
and no Corpus.

`python -m legallens.evaluate --retrieval` measures the app's retrieval alone: where it
ranks each golden case's expected Provisions. It needs a built Corpus and no keys. Adding
`--grader` also runs the Grader on what was retrieved, to compare each Verdict with the one
the case calls for. That needs GOOGLE_API_KEY and costs one Gemini call per graded case.

`python -m legallens.evaluate --follow-ups` measures how well the app's rewrite of each Follow-up
in the hand-written cases of `backend/evaluation/follow_up_cases.json` finds the expected
Provisions, against searching the raw Query, whether the rewrite is in English,
and whether the Follow-up is refused or answered correctly. `--kind` (repeatable) runs only
those case kinds. It needs GOOGLE_API_KEY and a built Corpus, and costs about five Gemini calls
per answered case.

`python -m legallens.evaluate --contracts` runs the Contract evaluation instead: the sample
Contracts in `backend/fixtures/contracts/` are uploaded and asked about through the Contract
endpoints. It needs a Postgres with pgvector, migrated, that it may write to
(`--database-url`, or EVAL_DATABASE_URL; it does not fall back to DATABASE_URL, which is
usually production). Each sample Contract is deleted when it has been scored.
"""

import argparse
import os
import shlex
import sys
from datetime import date
from pathlib import Path

from ..ask.answering import Answerer
from ..ask.fallback import default_fallback
from ..core.auth import InvalidToken
from ..core.embeddings import VOYAGE_MODEL
from ..core.llm import GeminiLLM
from ..main import BACKEND_DIR, default_corpus
from .answer import (
    EvaluationResult,
    GeminiJudge,
    GoldenCase,
    RateLimiter,
    ThrottledJudge,
    ThrottledLLM,
    load_golden_set,
    render_report,
    run_evaluation,
)
from .contract import (
    load_samples,
    render_contracts_report,
    run_contract_evaluation,
)
from .followup import (
    KIND_NAMES,
    load_followup_cases,
    render_followup_answers,
    render_followup_report,
    run_followup_evaluation,
    select_kinds,
)
from .labels import (
    SCORE_COMMAND,
    JudgedClaims,
    draw_claims,
    has_labels,
    render_label_file,
    score_labels,
)
from .report import write_report
from .retrieval import (
    render_grader_report,
    render_retrieval_report,
    run_retrieval_evaluation,
)

EVAL_USER = "legallens-evaluation"
DEFAULT_REPORT = BACKEND_DIR / "evaluation" / "report.md"
# Beside the report: every Follow-up case's answer and judge reason from the latest run.
FOLLOW_UP_ANSWERS = "follow_up_answers.json"
# Beside the report too: the claims for a person to label, and the judge's verdicts on them.
CLAIMS_TO_LABEL = "claims_to_label.md"
CLAIMS_JUDGED = "claims_judged.json"


class _EvalVerifier:
    """Signs the harness in as one throwaway user; there is no Clerk behind the harness."""

    def verify(self, token: str) -> str:
        if token != EVAL_USER:
            raise InvalidToken("not the evaluation token")
        return EVAL_USER


class _ThrottledAll:
    """Wraps an LLM so every call, whatever its name, goes through a shared RateLimiter."""

    def __init__(self, llm, limiter: RateLimiter):
        self._llm, self._limiter = llm, limiter

    def __getattr__(self, name):
        attr = getattr(self._llm, name)
        if not callable(attr):
            return attr

        def throttled(*args, **kwargs):
            self._limiter.wait()
            return attr(*args, **kwargs)

        return throttled


def run_contracts(args, corpus, limiter: RateLimiter) -> int:
    url = (args.database_url or os.environ.get("EVAL_DATABASE_URL", "")).strip()
    if not url:
        print(
            "Set --database-url or EVAL_DATABASE_URL to a migrated Postgres the evaluation may "
            "write to (it does not use DATABASE_URL).",
            file=sys.stderr,
        )
        return 1
    from fastapi.testclient import TestClient

    from ..main import Database, create_app

    app = create_app(
        corpus=corpus,
        llm=_ThrottledAll(GeminiLLM(), limiter),
        fallback=default_fallback(),
        verifier=_EvalVerifier(),
        database=Database(url, pooled=False),
    )
    with TestClient(app, headers={"Authorization": f"Bearer {EVAL_USER}"}) as client:
        result = run_contract_evaluation(
            load_samples(args.contract_cases),
            client=client,
            judge=ThrottledJudge(GeminiJudge(), limiter),
        )
    return _publish(args.report, render_contracts_report(result))


def run_retrieval(args, corpus) -> int:
    llm = grader = None
    if args.grader:
        llm = GeminiLLM()
        grader = ThrottledLLM(llm, RateLimiter(args.per_minute))
    result = run_retrieval_evaluation(_golden_cases(args), corpus=corpus, grader=grader)
    run = {"run_date": date.today(), "embedding_model": VOYAGE_MODEL}
    sections, status = [], 0
    if result.outcomes:
        sections.append(render_retrieval_report(result, **run))
    else:
        print(
            "No case to measure: none selected has expected Provisions and expects no "
            "refusal. The retrieval results in the report are unchanged.",
            file=sys.stderr,
        )
    grading = result.grader_evaluation
    if grading and any(o.error is None for o in grading.outcomes):
        sections.append(
            render_grader_report(
                grading,
                **run,
                gemini_model=llm.model_name,
                fallback_model=llm.fallback_model_name,
            )
        )
    elif grading:
        status = 1
        print(
            "No case was graded. The Grader results in the report are unchanged.",
            *(f"- {o.case_id}: {o.error}" for o in grading.outcomes),
            sep="\n",
            file=sys.stderr,
        )
    if not sections:
        return 1
    _publish(args.report, "\n".join(sections))
    return status


def run_followups(args, corpus) -> int:
    cases = select_kinds(load_followup_cases(args.follow_up_cases), args.kind)
    if not cases:
        print(
            f"No Follow-up case of the kinds {', '.join(args.kind or [])} in "
            f"{args.follow_up_cases}. The Follow-up results in the report are unchanged.",
            file=sys.stderr,
        )
        return 1
    llm = GeminiLLM()
    limiter = RateLimiter(args.per_minute)  # one quota shared by the LLM and the judge
    throttled = ThrottledLLM(llm, limiter)
    result = run_followup_evaluation(
        cases,
        corpus=corpus,
        answerer=Answerer(corpus=corpus, llm=throttled, fallback=default_fallback()),
        judge=ThrottledJudge(GeminiJudge(show_citations=True), limiter),
    )
    run = dict(
        run_date=date.today(), embedding_model=VOYAGE_MODEL, gemini_model=llm.model_name
    )
    answers = args.report.with_name(FOLLOW_UP_ANSWERS)
    answers.write_text(render_followup_answers(result, **run))
    print(f"Wrote {answers}")
    return _publish(args.report, render_followup_report(result, **run))


def _read_text(path: Path) -> str | None:
    """The text of a file that a person may have saved from an editor; None when it is not
    UTF-8."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return None


def _score_command(report: Path) -> str:
    """The command that scores the labels beside this report, run from backend/."""
    if report.resolve() == DEFAULT_REPORT.resolve():
        return SCORE_COMMAND
    return f"{SCORE_COMMAND} --report {shlex.quote(str(report.resolve()))}"


def _labels_in_the_way(args) -> bool:
    """Whether a new draw would overwrite labels someone has typed; says so if it would."""
    path = args.report.with_name(CLAIMS_TO_LABEL)
    if not path.exists():
        return False
    text = _read_text(path)
    if text is not None and not has_labels(text):
        return False
    print(
        f"{path} has labels in it, or was changed. No new claims were drawn, so that they are "
        f"not lost. To draw again, first move it and {CLAIMS_JUDGED} together to another folder. "
        "To score them there, add --report and the path of a report.md in that folder.",
        file=sys.stderr,
    )
    return True


def write_claims_to_label(args, result: EvaluationResult, judge_model: str) -> int:
    """Draws from the CRAG answers only, since that is the app."""
    items = draw_claims(result.modes["crag"].outcomes)
    if not items:
        print(
            "No claim to label: no CRAG answer has a judged claim whose Point names a "
            f"Provision. {CLAIMS_TO_LABEL} was not written.",
            file=sys.stderr,
        )
        return 1
    if _labels_in_the_way(args):  # typed while the evaluation was running
        return 1
    judged = JudgedClaims(run_date=date.today(), gemini_model=judge_model, items=items)
    for name, text in (
        (CLAIMS_JUDGED, judged.model_dump_json(indent=2) + "\n"),
        (CLAIMS_TO_LABEL, render_label_file(items, _score_command(args.report))),
    ):
        path = args.report.with_name(name)
        path.write_text(text, encoding="utf-8")
        print(f"Wrote {path}")
    return 0


def run_score_labels(args) -> int:
    label_file, judged_file = (
        args.report.with_name(n) for n in (CLAIMS_TO_LABEL, CLAIMS_JUDGED)
    )
    if missing := [str(p) for p in (label_file, judged_file) if not p.exists()]:
        print(
            f"Cannot find {' or '.join(missing)}. --draw-labels writes both files: if you moved "
            "one, put it back.",
            file=sys.stderr,
        )
        return 1
    text = _read_text(label_file)
    if text is None:
        return _not_compared(
            f"{label_file} is not UTF-8 text. Open it in your editor and save it as plain text, "
            "with the encoding UTF-8."
        )
    try:
        judged = JudgedClaims.model_validate_json(judged_file.read_bytes())
    except ValueError:
        return _not_compared(
            f"{judged_file} cannot be read: it was changed after it was written. Put back an "
            "unchanged copy of it."
        )
    try:
        print(score_labels(text, judged), end="")
    except ValueError as exc:
        return _not_compared(f"In {label_file}:\n{exc}")
    return 0


def _not_compared(reason: str) -> int:
    print(f"The labels were not compared.\n{reason}", file=sys.stderr)
    return 1


def _golden_cases(args) -> list[GoldenCase]:
    return [
        c
        for c in load_golden_set(args.golden)
        if not args.category or c.category in args.category
    ]


def _publish(report: Path, results: str) -> int:
    write_report(report, results)
    print(results)
    print(f"Wrote {report}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--golden", type=Path, default=BACKEND_DIR / "evaluation" / "golden_set.json"
    )
    ap.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    ap.add_argument(
        "--per-minute", type=int, default=15, help="Gemini requests per minute"
    )
    ap.add_argument(
        "--category", action="append", help="run only these categories (repeatable)"
    )
    kind = ap.add_mutually_exclusive_group()
    kind.add_argument(
        "--contracts",
        action="store_true",
        help="run the Contract evaluation instead of the /ask golden set",
    )
    kind.add_argument(
        "--retrieval",
        action="store_true",
        help="measure retrieval alone on the golden set (no keys needed)",
    )
    kind.add_argument(
        "--follow-ups",
        action="store_true",
        help="measure how well the rewrite of each Follow-up finds its Provisions, "
        "against the raw Query (needs GOOGLE_API_KEY)",
    )
    kind.add_argument(
        "--draw-labels",
        action="store_true",
        help="run the /ask golden set, and also draw claims from it for a person to label",
    )
    kind.add_argument(
        "--score-labels",
        action="store_true",
        help="compare the labels made by hand with the judge's verdicts (no keys or Corpus "
        "needed)",
    )
    ap.add_argument(
        "--follow-up-cases",
        type=Path,
        default=BACKEND_DIR / "evaluation" / "follow_up_cases.json",
    )
    ap.add_argument(
        "--kind",
        action="append",
        choices=list(KIND_NAMES),
        help="with --follow-ups, run only these case kinds (repeatable)",
    )
    ap.add_argument(
        "--grader",
        action="store_true",
        help="with --retrieval, also run the Grader on what was retrieved (needs "
        "GOOGLE_API_KEY; one call per graded case)",
    )
    ap.add_argument(
        "--contract-cases",
        type=Path,
        default=BACKEND_DIR / "fixtures" / "contracts" / "cases.json",
    )
    ap.add_argument(
        "--database-url", help="Postgres for --contracts (default: EVAL_DATABASE_URL)"
    )
    args = ap.parse_args()
    if args.grader and not args.retrieval:
        ap.error("--grader needs --retrieval")
    if args.kind and not args.follow_ups:
        ap.error("--kind needs --follow-ups")
    if args.grader and not os.environ.get("GOOGLE_API_KEY", "").strip():
        print("Set GOOGLE_API_KEY to run the Grader.", file=sys.stderr)
        return 1
    if args.follow_ups and not os.environ.get("GOOGLE_API_KEY", "").strip():
        print("Set GOOGLE_API_KEY to run the Follow-up evaluation.", file=sys.stderr)
        return 1

    if args.score_labels:
        return run_score_labels(args)
    if args.draw_labels and _labels_in_the_way(args):
        return 1

    corpus = default_corpus()
    if corpus.count() < 1000:
        print(
            f"Corpus has only {corpus.count()} Chunks: run `python -m legallens.build_corpus` first.",
            file=sys.stderr,
        )
        return 1
    if args.retrieval:
        return run_retrieval(args, corpus)
    if args.follow_ups:
        return run_followups(args, corpus)
    limiter = RateLimiter(args.per_minute)  # one quota shared by the LLM and the judge
    if args.contracts:
        return run_contracts(args, corpus, limiter)
    gemini_judge = GeminiJudge()
    judge = ThrottledJudge(gemini_judge, limiter)
    result = run_evaluation(
        _golden_cases(args),
        corpus=corpus,
        llm=ThrottledLLM(GeminiLLM(), limiter),
        fallback=default_fallback(),
        judge=judge,
        faithfulness_judge=judge,
    )
    status = _publish(args.report, render_report(result))
    if args.draw_labels:
        return write_claims_to_label(args, result, gemini_judge.model_name)
    return status


if __name__ == "__main__":
    sys.exit(main())
