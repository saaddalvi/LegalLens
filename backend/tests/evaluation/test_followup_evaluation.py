"""The Follow-up evaluation: how well the app's rewrite of a Follow-up finds the expected
Provisions, against searching the raw Query, over a real Corpus whose ranking the tests control."""

import json
from argparse import Namespace
from datetime import date
from pathlib import Path

import pytest
from conftest import FakeEmbedder, FakeFallback, FakeLLM
from pytest import approx

from legallens.ask.answering import Answerer
from legallens.core.llm import ProvisionRef
from legallens.core.models import Provision
from legallens.evaluate import main, run_followups
from legallens.evaluation.followup import (
    FollowUpCase,
    PinnedTurn,
    law_turns,
    load_followup_cases,
    render_followup_report,
    run_followup_evaluation,
)
from legallens.evaluation.report import write_report
from legallens.law.corpus import Corpus

ACT = "Test Act"
CASES_FILE = Path(__file__).parents[2] / "evaluation" / "follow_up_cases.json"
BUILT_CORPUS = Path(__file__).parents[2] / "data" / "chroma"


def ranked(n: int) -> Provision:
    """The Provision the search "alpha" finds `n`-th closest: the more filler, the further."""
    return Provision(
        act=ACT,
        chapter="I",
        number=str(n),
        status="in_force",
        text="alpha" + " filler" * n,
    )


def gamma(n: int) -> Provision:
    """A Provision only the search "gamma" finds, `n`-th closest."""
    return Provision(
        act=ACT,
        chapter="II",
        number=f"g{n}",
        status="in_force",
        text="gamma" + " filler" * n,
    )


PROVISIONS = [ranked(n) for n in range(1, 13)] + [gamma(n) for n in range(1, 13)]
HISTORY = [PinnedTurn(query="alpha first", answer="An answer about alpha.")]


def case(case_id, *numbers, follow_up="what about it", kind="pronoun_ellipsis", **kw):
    return FollowUpCase(
        id=case_id,
        kind=kind,
        history=kw.pop("history", HISTORY),
        follow_up=follow_up,
        expected_provisions=[ProvisionRef(act=ACT, number=str(n)) for n in numbers],
        **kw,
    )


class RewritingLLM(FakeLLM):
    """Rewrites every Follow-up as told, and keeps what it was asked."""

    def __init__(self, rewrites=None):
        super().__init__()
        self.rewrites = rewrites or {}
        self.asked: list[tuple[str, list[str], str]] = []

    def standalone_law_query(self, query, history, language):
        self.asked.append((query, [t.query for t in history], language))
        return self.rewrites.get(query, query)


def ranks(entries) -> dict[str, int | None]:
    return {e.provision.number: e.rank for e in entries}


def test_a_rewrite_that_recovers_a_provision_the_raw_query_misses(make_corpus):
    corpus = make_corpus(PROVISIONS)
    llm = RewritingLLM({"gamma": "alpha"})
    result = run_followup_evaluation(
        [case("recovers", 1, 2, follow_up="gamma")], corpus=corpus, llm=llm
    )
    [outcome] = result.outcomes
    assert outcome.rewrite == "alpha"
    assert ranks(outcome.with_rewrite) == {"1": 1, "2": 2}
    assert ranks(outcome.raw) == {
        "1": None,
        "2": None,
    }  # "gamma" fills the ten with gamma
    assert result.overall.with_rewrite.recall_at_10 == 1
    assert result.overall.raw.recall_at_10 == 0


def test_the_rewrite_is_made_from_the_pinned_history_in_the_follow_ups_language(
    make_corpus,
):
    llm = RewritingLLM()
    run_followup_evaluation(
        [case("a", 1, follow_up="alpha"), case("b", 1, follow_up="अल्फा क्या है")],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    assert llm.asked == [
        ("alpha", ["alpha first"], "en"),
        ("अल्फा क्या है", ["alpha first"], "hi"),
    ]


def test_recall_at_10_counts_only_the_first_ten_and_is_averaged_over_cases(make_corpus):
    llm = RewritingLLM({"x": "alpha", "y": "alpha"})
    result = run_followup_evaluation(
        [
            case("all", 1, 2, follow_up="x"),
            case("some", 3, 12, follow_up="y"),
        ],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    assert result.overall.cases == 2
    assert result.overall.with_rewrite.recall_at_10 == approx((1 + 1 / 2) / 2)


def test_figures_are_broken_down_by_kind(make_corpus):
    llm = RewritingLLM({"x": "alpha"})
    result = run_followup_evaluation(
        [
            case("p", 1, follow_up="x"),
            case("n", 12, follow_up="x", kind="named_provision"),
        ],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    assert result.by_kind["pronoun_ellipsis"].with_rewrite.recall_at_10 == 1
    assert result.by_kind["named_provision"].with_rewrite.recall_at_10 == 0
    assert result.by_kind["named_provision"].cases == 1


def test_a_provision_the_corpus_lacks_is_a_case_set_error_left_out(make_corpus):
    llm = RewritingLLM({"x": "alpha"})
    result = run_followup_evaluation(
        [case("found", 1, follow_up="x"), case("typo", 1, 99, follow_up="x")],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    found, typo = result.outcomes
    assert found.error is None
    assert typo.error == "case-set error: not in the Corpus: Test Act 99"
    assert result.overall.cases == 1
    assert result.overall.with_rewrite.recall_at_10 == 1
    assert len(llm.asked) == 1  # no call was spent on the erroneous case


class FlakyLLM(RewritingLLM):
    def __init__(self, failures, rewrites=None):
        super().__init__(rewrites)
        self.failures = failures

    def standalone_law_query(self, query, history, language):
        if self.failures:
            self.failures -= 1
            raise RuntimeError("503")
        return super().standalone_law_query(query, history, language)


def test_a_failed_rewrite_call_is_retried(make_corpus, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    llm = FlakyLLM(2, {"x": "alpha"})
    result = run_followup_evaluation(
        [case("flaky", 1, follow_up="x")], corpus=make_corpus(PROVISIONS), llm=llm
    )
    [outcome] = result.outcomes
    assert outcome.error is None and outcome.rewrite == "alpha"


def test_a_rewrite_call_that_keeps_failing_is_reported_and_excluded(
    make_corpus, monkeypatch
):
    monkeypatch.setattr("time.sleep", lambda s: None)
    llm = FlakyLLM(99, {"x": "alpha"})
    result = run_followup_evaluation(
        [case("down", 1, follow_up="x"), case("also", 1, follow_up="alpha")],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    assert all(
        "the rewrite call failed after retries" in o.error for o in result.outcomes
    )
    assert result.overall.cases == 0
    assert result.overall.with_rewrite.recall_at_10 is None


def test_cases_that_expect_a_refusal_or_no_provisions_are_not_measured(make_corpus):
    result = run_followup_evaluation(
        [case("none"), case("refusal", 1, expect_refusal=True), case("ok", 1)],
        corpus=make_corpus(PROVISIONS),
        llm=RewritingLLM(),
    )
    assert [o.case_id for o in result.outcomes] == ["ok"]
    assert result.not_measured == 2


def test_the_evaluation_uses_no_answer_cache(make_corpus):
    corpus = make_corpus(PROVISIONS)
    llm = RewritingLLM({"x": "alpha"})
    run_followup_evaluation([case("c", 1, follow_up="x")], corpus=corpus, llm=llm)
    assert llm.seen == []  # nothing was generated, so nothing was cached or answered


class RecordingLLM(RewritingLLM):
    """Keeps the Query the Grader was given and the Provisions."""

    def __init__(self, rewrites):
        super().__init__(rewrites)
        self.graded: list[tuple[str, list[Provision]]] = []

    def grade(self, query, provisions):
        self.graded.append((query, list(provisions)))
        return super().grade(query, provisions)


def test_the_rewrite_and_its_retrieval_are_what_the_answer_path_uses(make_corpus):
    corpus = make_corpus(PROVISIONS)
    llm = RecordingLLM({"what about it": "alpha under IPC 302"})
    Answerer(corpus=corpus, llm=llm, fallback=FakeFallback()).answer(
        "what about it", endpoint="test", history=law_turns(HISTORY)
    )
    result = run_followup_evaluation(
        [case("drift", 1, follow_up="what about it")], corpus=corpus, llm=llm
    )
    [from_app] = llm.graded
    [outcome] = result.outcomes
    assert outcome.rewrite == from_app[0]
    app_ranks = {p.number: i for i, p in enumerate(from_app[1], start=1)}
    assert ranks(outcome.with_rewrite) == {"1": app_ranks.get("1")}


def run(corpus, cases, llm=None, run_date=date(2026, 12, 12)) -> str:
    result = run_followup_evaluation(
        cases, corpus=corpus, llm=llm or RewritingLLM({"gamma": "alpha"})
    )
    return render_followup_report(
        result,
        run_date=run_date,
        embedding_model="fake-embed",
        gemini_model="fake-gemini",
    )


def test_the_section_states_the_run_the_figures_and_each_cases_rewrite_and_ranks(
    make_corpus,
):
    text = run(
        make_corpus(PROVISIONS),
        [
            case("recovers", 1, 12, follow_up="gamma"),
            case("typo", 99, follow_up="gamma"),
        ],
    )
    assert text.startswith("## Follow-up evaluation\n")
    assert text.endswith("<!-- end follow-up evaluation -->\n")
    assert "Run on 2026-12-12" in text
    assert "fake-embed" in text and "fake-gemini" in text
    assert "| Overall | 1 | 50% | 0% |" in text
    assert "| recovers | alpha | Test Act 1: 1; Test Act 12: not retrieved |" in text
    assert "Excluded" in text and "typo: case-set error" in text


def test_a_rewrite_with_a_pipe_or_newline_does_not_break_the_table(make_corpus):
    llm = RewritingLLM({"gamma": "alpha | beta\nsecond line"})
    text = run(make_corpus(PROVISIONS), [case("odd", 1, follow_up="gamma")], llm)
    assert "| odd | alpha \\| beta second line |" in text


def test_a_followup_run_replaces_only_its_own_section(tmp_path, make_corpus):
    corpus = make_corpus(PROVISIONS)
    path = tmp_path / "report.md"
    ask = "# LegalLens evaluation\n\nask results\n"
    retrieval = "## Retrieval evaluation\n\nkept\n<!-- end retrieval evaluation -->\n"
    write_report(path, ask)
    write_report(path, retrieval)
    write_report(path, run(corpus, [case("first-run", 1, follow_up="gamma")]))
    write_report(path, run(corpus, [case("second-run", 1, follow_up="gamma")]))
    text = path.read_text()
    assert text.startswith(f"{ask}\n{retrieval}\n## Follow-up evaluation\n")
    assert "second-run" in text and "first-run" not in text
    section = text[text.index("## Follow-up evaluation") :]
    write_report(path, ask.replace("ask", "newer ask"))
    write_report(path, retrieval.replace("kept", "newer"))
    assert path.read_text().endswith(section)


def test_the_case_file_loads_and_every_expected_provision_is_in_the_corpus():
    cases = load_followup_cases(CASES_FILE)
    assert len({c.id for c in cases}) == len(cases) >= 6
    assert {c.kind for c in cases} >= {"pronoun_ellipsis", "named_provision"}
    if not BUILT_CORPUS.exists():
        pytest.skip("no built Corpus")
    corpus = Corpus(BUILT_CORPUS, FakeEmbedder())
    if corpus.count() < 1000:
        pytest.skip("no built Corpus")
    missing = [
        (c.id, p.act, p.number)
        for c in cases
        for p in c.expected_provisions
        if corpus.get(p.act, p.number) is None
    ]
    assert missing == []


def command_args(tmp_path, **kw) -> Namespace:
    cases = tmp_path / "cases.json"
    cases.write_text(json.dumps([case("one", 1, follow_up="x").model_dump()]))
    report = tmp_path / "report.md"
    report.write_text("earlier results\n")
    return Namespace(follow_up_cases=cases, report=report, per_minute=6000, **kw)


@pytest.fixture
def gemini(monkeypatch):
    class FakeGemini(RewritingLLM):
        model_name = "fake-gemini"

        def __init__(self):
            super().__init__({"x": "alpha"})

    monkeypatch.setattr("legallens.evaluation.runner.GeminiLLM", FakeGemini)
    monkeypatch.setattr("time.sleep", lambda s: None)


def test_the_command_writes_its_section_after_the_earlier_results(
    tmp_path, make_corpus, gemini
):
    args = command_args(tmp_path)
    assert run_followups(args, make_corpus(PROVISIONS)) == 0
    text = args.report.read_text()
    assert text.startswith("earlier results\n\n## Follow-up evaluation\n")
    assert "| one | alpha |" in text


@pytest.mark.parametrize("other", ["--contracts", "--retrieval"])
def test_the_option_excludes_the_other_modes(monkeypatch, capsys, other):
    monkeypatch.setattr("sys.argv", ["evaluate", "--follow-ups", other])
    with pytest.raises(SystemExit):
        main()
    assert "not allowed with" in capsys.readouterr().err
