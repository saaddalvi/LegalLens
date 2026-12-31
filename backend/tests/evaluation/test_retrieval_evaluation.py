"""The retrieval evaluation: where the app's retrieval ranks each golden case's expected
Provisions, against a real Corpus whose ranking the tests control."""

import json
from argparse import Namespace
from datetime import date

import pytest
from conftest import FakeFallback, FakeLLM
from pytest import approx

from legallens.ask.answering import Answerer
from legallens.core.llm import ProvisionRef
from legallens.core.models import Provision
from legallens.evaluate import main, run_retrieval
from legallens.evaluation.answer import GoldenCase
from legallens.evaluation.report import write_report
from legallens.evaluation.retrieval import (
    render_grader_report,
    render_retrieval_report,
    run_retrieval_evaluation,
)

ACT = "Test Act"


def ranked(n: int, **kw) -> Provision:
    """The Provision the Query "alpha" finds `n`-th closest: the more filler, the further."""
    return Provision(
        act=ACT,
        chapter="I",
        number=str(n),
        status="in_force",
        text="alpha" + " filler" * n,
        **kw,
    )


SEVENTEEN = [ranked(n) for n in range(1, 18)]  # a search returns the first fifteen


def case(case_id, *numbers, category="english", query="alpha", **kw) -> GoldenCase:
    return GoldenCase(
        id=case_id,
        category=category,
        query=query,
        expected_provisions=[ProvisionRef(act=ACT, number=str(n)) for n in numbers],
        **kw,
    )


def ranks(outcome) -> dict[str, int | None]:
    return {f"{e.provision.act} {e.provision.number}": e.rank for e in outcome.expected}


def test_each_expected_provision_is_ranked_or_not_retrieved(make_corpus):
    result = run_retrieval_evaluation(
        [case("some", 3, 7, 17)], corpus=make_corpus(SEVENTEEN)
    )
    [outcome] = result.outcomes
    assert ranks(outcome) == {"Test Act 3": 3, "Test Act 7": 7, "Test Act 17": None}
    assert outcome.retrieved == 15


def test_each_metric_is_averaged_over_cases(make_corpus):
    result = run_retrieval_evaluation(
        [
            case("all", 1, 2),
            case("some", 3, 7, 17),
            case("none", 16),
            case("beyond-five", 7),
        ],
        corpus=make_corpus(SEVENTEEN),
    )
    m = result.overall
    assert m.cases == 4
    assert m.recall_at_5 == approx((1 + 1 / 3 + 0 + 0) / 4)
    assert m.recall_at_10 == approx((1 + 2 / 3 + 0 + 1) / 4)
    assert (
        m.recall_all == m.recall_at_10
    )  # no expected one was retrieved beyond the tenth
    assert m.hit_at_5 == 2 / 4
    assert m.hit_at_10 == 3 / 4
    assert m.mrr == approx((1 + 1 / 3 + 0 + 1 / 7) / 4)


def superseded_and_named() -> list[Provision]:
    """SEVENTEEN plus "Old Act 1", which matches "alpha" best but is superseded, "New Act 5",
    which replaced it and no search finds, and "Indian Penal Code 302" for a Query to name."""
    old = ranked(0, superseded_by="New Act 5").model_copy(
        update={"act": "Old Act", "number": "1", "status": "repealed"}
    )
    new = ranked(30).model_copy(update={"act": "New Act", "number": "5"})
    named = ranked(40).model_copy(update={"act": "Indian Penal Code", "number": "302"})
    return [old, new, named, *SEVENTEEN]


def test_named_and_superseding_provisions_are_ranked_where_the_app_puts_them(
    make_corpus,
):
    # The superseded match goes behind the others, and its replacement is pulled in.
    result = run_retrieval_evaluation(
        [
            GoldenCase(
                id="named",
                category="repealed_code",
                query="alpha under IPC 302",
                expected_provisions=[
                    ProvisionRef(act="Indian Penal Code", number="302"),
                    ProvisionRef(act="Old Act", number="1"),
                    ProvisionRef(act="New Act", number="5"),
                ],
            )
        ],
        corpus=make_corpus(superseded_and_named()),
    )
    [outcome] = result.outcomes
    # Named first, then fifteen matches with the superseded one last, then the Superseding one.
    assert ranks(outcome) == {
        "Indian Penal Code 302": 1,
        "Old Act 1": 16,
        "New Act 5": 17,
    }
    assert outcome.retrieved == 17
    assert result.overall.recall_at_10 == approx(1 / 3)
    assert result.overall.recall_all == 1


def test_a_provision_the_corpus_lacks_is_a_golden_set_error_left_out_of_every_metric(
    make_corpus,
):
    result = run_retrieval_evaluation(
        [case("found", 1), case("typo", 1, 99)], corpus=make_corpus(SEVENTEEN)
    )
    found, typo = result.outcomes
    assert found.error is None
    assert typo.error == "golden-set error: not in the Corpus: Test Act 99"
    assert result.overall.cases == 1
    assert result.overall.recall_at_5 == result.overall.mrr == 1


def test_only_cases_with_expected_provisions_that_expect_no_refusal_are_measured(
    make_corpus,
):
    result = run_retrieval_evaluation(
        [
            case("measured", 1),
            case("poor", category="poor_retrieval"),
            case("out-of-scope", category="out_of_scope", expect_refusal=True),
            case("refused", 1, category="out_of_scope", expect_refusal=True),
        ],
        corpus=make_corpus(SEVENTEEN),
    )
    assert [o.case_id for o in result.outcomes] == ["measured"]
    assert result.not_measured == 3


def test_figures_are_broken_down_by_category(make_corpus):
    result = run_retrieval_evaluation(
        [
            case("en-found", 1),
            case("en-lost", 16),
            case("hi-found", 7, category="hindi"),
        ],
        corpus=make_corpus(SEVENTEEN),
    )
    assert list(result.by_category) == ["english", "hindi"]
    english, hindi = result.by_category.values()
    assert (english.cases, english.recall_at_5, english.mrr) == (2, 0.5, 0.5)
    assert (hindi.cases, hindi.recall_at_5, hindi.recall_at_10) == (1, 0, 1)


def report_of(corpus, cases) -> str:
    return render_retrieval_report(
        run_retrieval_evaluation(cases, corpus=corpus),
        run_date=date(2026, 3, 4),
        embedding_model="fake-embedder",
    )


def row(report: str, first_cell: str) -> list[str]:
    line = next(l for l in report.splitlines() if l.startswith(f"| {first_cell} |"))
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_the_report_says_what_was_run_and_what_was_left_out(make_corpus):
    report = report_of(
        make_corpus(SEVENTEEN),
        [
            case("en-found", 1),
            case("hi-found", 7, category="hindi"),
            case("typo", 99, category="remedies"),
            case("poor", category="poor_retrieval"),
        ],
    )
    assert report.startswith("## Retrieval evaluation\n")
    assert "Run on 2026-03-04" in report
    assert "fake-embedder" in report
    assert "Categories: english, hindi, remedies." in report
    assert "Cases measured: 2. Excluded: 1." in report
    assert "no expected Provisions or expect a refusal): 1." in report
    assert "- typo: golden-set error: not in the Corpus: Test Act 99" in report
    assert "Every listed expected Provision counts as wanted" in report


def test_the_report_tabulates_the_figures_and_every_expected_provisions_rank(
    make_corpus,
):
    report = report_of(
        make_corpus(SEVENTEEN),
        [case("some", 3, 7, 17), case("hi-found", 1, category="hindi")],
    )
    assert (
        "| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) |" in report
    )
    # Recall@5, @10 and over all; hit@5 and @10; MRR.
    assert row(report, "Overall") == [
        "Overall",
        "2",
        "67%",
        "83%",
        "83%",
        "100%",
        "100%",
        "0.67",
    ]
    assert row(report, "english") == [
        "english",
        "1",
        "33%",
        "67%",
        "67%",
        "100%",
        "100%",
        "0.33",
    ]
    assert row(report, "some") == [
        "some",
        "15",
        "Test Act 3: 3; Test Act 7: 7; Test Act 17: not retrieved",
    ]


def test_a_run_with_nothing_to_measure_says_so_instead_of_scoring_zero(make_corpus):
    report = report_of(
        make_corpus(SEVENTEEN), [case("poor", category="poor_retrieval")]
    )
    assert row(report, "Overall") == ["Overall", "0"] + ["n/a"] * 6
    assert "Categories: none." in report


def test_a_retrieval_run_replaces_only_its_own_section(tmp_path, make_corpus):
    corpus = make_corpus(SEVENTEEN)
    path = tmp_path / "report.md"
    ask = "# LegalLens evaluation\n\nask results\n"
    write_report(path, ask)
    write_report(path, report_of(corpus, [case("first-run", 1)]))
    write_report(path, report_of(corpus, [case("second-run", 1)]))
    text = path.read_text()
    assert text.startswith(f"{ask}\n## Retrieval evaluation\n")
    assert "second-run" in text and "first-run" not in text
    assert text.count("## Retrieval evaluation") == 1
    # And a later /ask run leaves it as it is.
    section = text[text.index("## Retrieval evaluation") :]
    write_report(path, ask.replace("ask", "newer ask"))
    assert path.read_text().endswith(section)


def command_args(tmp_path, **kw) -> Namespace:
    """The command's arguments, over a golden set of one measurable and one poor-retrieval
    case and a report holding earlier results."""
    golden = tmp_path / "golden.json"
    cases = [case("measurable", 1), uncovered("poor", query="beta")]
    golden.write_text(json.dumps([c.model_dump() for c in cases]))
    report = tmp_path / "report.md"
    report.write_text("earlier results\n")
    defaults = {"category": None, "grader": False, "per_minute": 6000}
    return Namespace(golden=golden, report=report, **{**defaults, **kw})


@pytest.mark.parametrize("category", ["poor_retrieval", "no-such-category"])
def test_the_command_leaves_the_report_alone_when_it_has_nothing_to_measure(
    tmp_path, make_corpus, category, capsys
):
    args = command_args(tmp_path, category=[category])
    assert run_retrieval(args, make_corpus(SEVENTEEN)) == 1
    assert args.report.read_text() == "earlier results\n"
    assert "No case to measure" in capsys.readouterr().err


class StubGrader:
    """Scores each Query as told and records what it was given. It has only the grading
    method, so any other call to the LLM would fail."""

    def __init__(self, score=1.0, scores=None):
        self.score, self.scores = score, scores or {}
        self.calls: list[tuple[str, list[str]]] = []

    def grade(self, query, provisions):
        self.calls.append((query, [f"{p.act} {p.number}" for p in provisions]))
        return self.scores.get(query, self.score)


def uncovered(case_id, query="alpha", **kw) -> GoldenCase:
    return GoldenCase(id=case_id, category="poor_retrieval", query=query, **kw)


def graded(corpus, cases, grader):
    return run_retrieval_evaluation(
        cases, corpus=corpus, grader=grader
    ).grader_evaluation


@pytest.mark.parametrize(
    "score, verdict",
    [
        (1.0, "correct"),
        (0.7, "correct"),
        (0.699, "ambiguous"),
        (0.301, "ambiguous"),
        (0.3, "incorrect"),
        (0.0, "incorrect"),
    ],
)
@pytest.mark.parametrize(
    "label, golden",
    [
        ("answerable", case("c", 1, 17)),  # one of its two is retrieved
        ("uncovered", uncovered("c")),
        ("retrieval_miss", case("c", 17)),
    ],
)
def test_each_case_is_labelled_and_given_the_apps_verdict(
    make_corpus, label, golden, score, verdict
):
    result = graded(make_corpus(SEVENTEEN), [golden], StubGrader(score))
    [outcome] = result.outcomes
    assert (outcome.label, outcome.score, outcome.verdict) == (label, score, verdict)


MIXED = [
    case("measured", 1),
    uncovered("poor", query="beta"),
    case("out-of-scope", category="out_of_scope", query="gamma", expect_refusal=True),
    case("refused", 1, category="out_of_scope", query="delta", expect_refusal=True),
    case("no-expectations", query="epsilon"),
]


def test_the_measured_and_the_poor_retrieval_cases_are_graded_on_what_was_retrieved(
    make_corpus,
):
    grader = StubGrader()
    result = run_retrieval_evaluation(
        MIXED, corpus=make_corpus(SEVENTEEN), grader=grader
    )
    assert [o.case_id for o in result.grader_evaluation.outcomes] == [
        "measured",
        "poor",
    ]
    assert [o.case_id for o in result.outcomes] == ["measured"]
    assert result.not_measured == 4
    assert [query for query, _ in grader.calls] == ["alpha", "beta"]
    assert grader.calls[0][1] == [f"Test Act {n}" for n in range(1, 16)]


def test_without_a_grader_nothing_is_graded(make_corpus):
    result = run_retrieval_evaluation(MIXED, corpus=make_corpus(SEVENTEEN))
    assert result.grader_evaluation is None


def test_a_golden_set_error_is_not_sent_to_the_grader(make_corpus):
    grader = StubGrader()
    result = graded(make_corpus(SEVENTEEN), [case("typo", 1, 99)], grader)
    [outcome] = result.outcomes
    assert outcome.error == "golden-set error: not in the Corpus: Test Act 99"
    assert (outcome.label, outcome.verdict) == (None, None)
    assert grader.calls == []


class FlakyGrader(StubGrader):
    """Fails the Query "beta" the first `failures` times it is asked."""

    def __init__(self, failures: int):
        super().__init__()
        self.failures = failures

    def grade(self, query, provisions):
        score = super().grade(query, provisions)
        if query == "beta" and self.failures:
            self.failures -= 1
            raise RuntimeError("503")
        return score


def test_a_failed_grader_call_is_retried(make_corpus, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    grader = FlakyGrader(failures=3)
    result = graded(make_corpus(SEVENTEEN), [case("second", 1, query="beta")], grader)
    [outcome] = result.outcomes
    assert (outcome.error, outcome.verdict) == (None, "correct")
    assert len(grader.calls) == 4


def test_a_grader_that_fails_after_retries_leaves_the_retrieval_figures(
    make_corpus, monkeypatch
):
    monkeypatch.setattr("time.sleep", lambda s: None)
    result = run_retrieval_evaluation(
        [case("graded", 1), case("lost", 1, query="beta")],
        corpus=make_corpus(SEVENTEEN),
        grader=FlakyGrader(failures=100),
    )
    graded_case, lost = result.grader_evaluation.outcomes
    assert graded_case.verdict == "correct"
    assert (lost.label, lost.score, lost.verdict) == ("answerable", None, None)
    assert lost.error == "the Grader call failed after retries (RuntimeError)"
    assert result.grader_evaluation.accuracy.of == 1
    assert result.overall.cases == 2
    assert [o.error for o in result.outcomes] == [None, None]
    assert result.outcomes[1].retrieved == 15


# Eight answerable cases (5 correct, 2 ambiguous, 1 incorrect), five uncovered (1 correct,
# 3 ambiguous, 1 incorrect) and two retrieval misses.
def every_outcome(corpus):
    answerable = [0.9, 0.8, 0.75, 0.7, 1.0, 0.5, 0.6, 0.2]
    poor = [0.9, 0.5, 0.4, 0.6, 0.1]
    missed = [0.9, 0.1]
    cases, scores = [], {}
    for kind, values in (("a", answerable), ("u", poor), ("m", missed)):
        for i, score in enumerate(values):
            query = f"alpha {kind}{i}"
            scores[query] = score
            if kind == "u":
                cases.append(uncovered(f"{kind}{i}", query=query))
            else:
                cases.append(case(f"{kind}{i}", 1 if kind == "a" else 17, query=query))
    return run_retrieval_evaluation(
        cases, corpus=corpus, grader=StubGrader(scores=scores)
    )


def counts(rate) -> tuple[int, int]:
    return rate.count, rate.of


def test_the_grader_metrics_leave_retrieval_misses_out(make_corpus):
    result = every_outcome(make_corpus(SEVENTEEN)).grader_evaluation
    assert counts(result.accuracy) == (9, 13)  # 5 answerable and 4 uncovered were right
    assert result.accuracy.share == approx(9 / 13)
    assert counts(result.false_fallback) == (3, 8)
    assert counts(result.false_fallback_ambiguous) == (2, 8)
    assert counts(result.false_fallback_incorrect) == (1, 8)
    assert counts(result.false_pass) == (1, 5)
    assert result.table == {
        "answerable": {"correct": 5, "ambiguous": 2, "incorrect": 1},
        "uncovered": {"correct": 1, "ambiguous": 3, "incorrect": 1},
        "retrieval_miss": {"correct": 1, "ambiguous": 0, "incorrect": 1},
    }


@pytest.mark.parametrize(
    "golden, empty",
    [
        ([], ["accuracy", "false_fallback", "false_pass"]),
        ([case("a", 1)], ["false_pass"]),
        ([uncovered("u")], ["false_fallback"]),
        ([case("m", 17)], ["accuracy", "false_fallback", "false_pass"]),
    ],
)
def test_a_rate_with_no_cases_behind_it_is_not_available(make_corpus, golden, empty):
    result = graded(make_corpus(SEVENTEEN), golden, StubGrader())
    for name in ("accuracy", "false_fallback", "false_pass"):
        assert (getattr(result, name).share is None) == (name in empty), name


def grader_report_of(result, fallback_model="fake-fallback") -> str:
    return render_grader_report(
        result.grader_evaluation,
        run_date=date(2026, 3, 4),
        embedding_model="fake-embedder",
        gemini_model="fake-gemini",
        fallback_model=fallback_model,
    )


def test_the_grader_report_shows_each_rate_with_its_counts(make_corpus):
    report = grader_report_of(every_outcome(make_corpus(SEVENTEEN)))
    assert report.startswith("## Grader evaluation\n")
    assert row(report, "Grader accuracy")[1] == "69% (9 of 13)"
    assert row(report, "False Fallback rate")[1] == "38% (3 of 8)"
    assert row(report, "False Fallback rate: ambiguous")[1] == "25% (2 of 8)"
    assert row(report, "False Fallback rate: incorrect")[1] == "12% (1 of 8)"
    assert row(report, "False pass rate")[1] == "20% (1 of 5)"
    assert "| Label | Correct | Ambiguous | Incorrect |" in report
    assert row(report, "answerable") == ["answerable", "5", "2", "1"]
    assert row(report, "uncovered") == ["uncovered", "1", "3", "1"]
    assert row(report, "retrieval miss") == ["retrieval miss", "1", "0", "1"]
    assert row(report, "a5") == ["a5", "answerable", "0.50", "ambiguous"]
    assert row(report, "m1") == ["m1", "retrieval miss", "0.10", "incorrect"]


def test_the_grader_report_takes_the_verdict_from_the_unrounded_score(make_corpus):
    result = run_retrieval_evaluation(
        [case("close", 1)], corpus=make_corpus(SEVENTEEN), grader=StubGrader(0.699)
    )
    assert row(grader_report_of(result), "close")[2:] == ["0.70", "ambiguous"]


def test_the_grader_report_says_what_was_run_and_what_was_left_out(
    make_corpus, monkeypatch
):
    monkeypatch.setattr("time.sleep", lambda s: None)
    result = run_retrieval_evaluation(
        [
            case("en-found", 1),
            case("hi-missed", 17, category="hindi"),
            case("typo", 99, category="remedies"),
            uncovered("down", query="beta"),
            case("out-of-scope", category="out_of_scope", expect_refusal=True),
        ],
        corpus=make_corpus(SEVENTEEN),
        grader=FlakyGrader(failures=100),
    )
    report = grader_report_of(result)
    assert "Run on 2026-03-04" in report
    assert "fake-embedder" in report
    assert "Gemini model fake-gemini, with fake-fallback as its fallback" in report
    assert "Categories: english, hindi, remedies, poor_retrieval." in report
    assert "Cases graded: 2 (1 answerable, 0 uncovered, 1 retrieval miss)." in report
    assert "Excluded: 2." in report
    assert "expect a refusal, or have no expected Provisions): 1." in report
    assert "- typo: golden-set error: not in the Corpus: Test Act 99" in report
    assert "- down: the Grader call failed after retries (RuntimeError)" in report
    assert row(report, "False pass rate")[1] == "n/a (no cases)"
    assert "| down |" not in report and "| typo |" not in report


def test_the_grader_report_says_when_there_is_no_fallback_model(make_corpus):
    result = run_retrieval_evaluation(
        [case("a", 1)], corpus=make_corpus(SEVENTEEN), grader=StubGrader()
    )
    report = grader_report_of(result, fallback_model=None)
    assert "Gemini model fake-gemini, with no fallback model" in report


def test_each_retrieval_section_is_replaced_only_by_a_newer_one(tmp_path, make_corpus):
    corpus = make_corpus(SEVENTEEN)
    path = tmp_path / "report.md"
    ask = "# LegalLens evaluation\n\nask results\n"

    def both(case_id):
        result = run_retrieval_evaluation(
            [case(case_id, 1)], corpus=corpus, grader=StubGrader()
        )
        retrieval = render_retrieval_report(
            result, run_date=date(2026, 3, 4), embedding_model="fake-embedder"
        )
        return retrieval, grader_report_of(result)

    write_report(path, ask)
    write_report(path, "\n".join(both("first-run")))
    # A run without the Grader leaves the earlier Grader section in place.
    write_report(path, both("free-run")[0])
    text = path.read_text()
    assert text.startswith(f"{ask}\n## Retrieval evaluation\n")
    assert text.index("## Retrieval evaluation") < text.index("## Grader evaluation")
    assert "| free-run |" in text and "| first-run | answerable |" in text
    assert text.count("## Retrieval evaluation") == 1
    retrieval = text[: text.index("## Grader evaluation")]
    # A newer Grader section replaces only the Grader section.
    write_report(path, both("grader-only")[1])
    text = path.read_text()
    assert text.startswith(retrieval)
    assert "| grader-only |" in text and "first-run" not in text
    assert text.count("## Grader evaluation") == 1
    # And a later /ask run leaves both as they are.
    sections = text[text.index("## Retrieval evaluation") :]
    write_report(path, ask.replace("ask", "newer ask"))
    assert path.read_text().endswith(sections)


class RecordingLLM(FakeLLM):
    """Keeps what the Grader was given, in order."""

    def __init__(self, score: float):
        super().__init__(score)
        self.graded: list[tuple[str, list[Provision]]] = []

    def grade(self, query, provisions):
        self.graded.append((query, list(provisions)))
        return super().grade(query, provisions)


@pytest.mark.parametrize("score", [0.7, 0.5, 0.3])
def test_the_grader_is_given_what_the_answer_path_gives_it(make_corpus, score):
    query = "alpha under IPC 302"
    corpus = make_corpus(superseded_and_named())
    llm = RecordingLLM(score)
    answerer = Answerer(corpus=corpus, llm=llm, fallback=FakeFallback())
    answered = answerer.answer(query, endpoint="test")
    result = run_retrieval_evaluation(
        [case("drift", 1, query=query)], corpus=corpus, grader=llm
    )
    from_app, from_evaluation = llm.graded
    assert from_evaluation == from_app
    assert len(from_app[1]) == 17  # the named and the pulled-in Provisions included
    assert result.grader_evaluation.outcomes[0].verdict == answered.decisions.verdict


@pytest.fixture
def gemini(monkeypatch):
    """Stands in for Gemini in the command; set `down` to make every call fail."""

    class FakeGemini(StubGrader):
        model_name, fallback_model_name = "fake-gemini", "fake-fallback"
        down = False

        def __init__(self, gemini=None):
            super().__init__()
            FakeGemini.given = gemini

        def grade(self, query, provisions):
            if FakeGemini.down:
                raise RuntimeError("503")
            return 1.0

    monkeypatch.setattr("legallens.evaluation.runner.GeminiLLM", FakeGemini)
    monkeypatch.setattr("time.sleep", lambda s: None)
    return FakeGemini


def test_the_command_with_the_grader_writes_both_sections(
    tmp_path, make_corpus, gemini
):
    args = command_args(tmp_path, grader=True)
    assert run_retrieval(args, make_corpus(SEVENTEEN)) == 0
    text = args.report.read_text()
    assert text.startswith("earlier results\n\n## Retrieval evaluation\n")
    assert "## Grader evaluation" in text
    assert "Gemini model fake-gemini, with fake-fallback" in text
    assert "| poor | uncovered | 1.00 | correct |" in text
    # A later run without the Grader leaves that section as it is.
    section = text[text.index("## Grader evaluation") :]
    args.grader = False
    assert run_retrieval(args, make_corpus(SEVENTEEN)) == 0
    assert args.report.read_text().endswith(section)


def test_the_command_paces_the_grader(tmp_path, make_corpus, gemini, gemini_settings):
    args = command_args(tmp_path, grader=True)
    assert run_retrieval(args, make_corpus(SEVENTEEN)) == 0
    assert gemini.given.pace is not None


def test_the_command_can_grade_cases_that_have_nothing_to_measure(
    tmp_path, make_corpus, gemini
):
    args = command_args(tmp_path, grader=True, category=["poor_retrieval"])
    assert run_retrieval(args, make_corpus(SEVENTEEN)) == 0
    text = args.report.read_text()
    assert "## Grader evaluation" in text and "## Retrieval evaluation" not in text


def test_the_command_keeps_the_earlier_grader_section_when_no_case_is_graded(
    tmp_path, make_corpus, gemini, capsys
):
    args = command_args(tmp_path, grader=True)
    corpus = make_corpus(SEVENTEEN)
    run_retrieval(args, corpus)
    text = args.report.read_text()
    section = text[text.index("## Grader evaluation") :]
    capsys.readouterr()
    gemini.down = True
    assert run_retrieval(args, corpus) == 1
    assert args.report.read_text().endswith(section)
    err = capsys.readouterr().err
    assert "No case was graded" in err
    assert "poor: the Grader call failed after retries (RuntimeError)" in err


@pytest.mark.parametrize("flags", [["--grader"], ["--grader", "--follow-ups"]])
def test_the_grader_option_needs_the_retrieval_option(monkeypatch, capsys, flags):
    monkeypatch.setattr("sys.argv", ["evaluate", *flags])
    with pytest.raises(SystemExit) as exit_:
        main()
    assert exit_.value.code == 2
    assert "--grader needs --retrieval" in capsys.readouterr().err


def test_the_grader_option_needs_the_gemini_key(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["evaluate", "--retrieval", "--grader"])
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert main() == 1
    assert "GOOGLE_API_KEY" in capsys.readouterr().err
