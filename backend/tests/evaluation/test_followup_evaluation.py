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
from legallens.core.gemini import Gemini
from legallens.core.llm import ProvisionRef, ScopeDecision
from legallens.core.models import AskResponse, Citation, Provision
from legallens.evaluate import main, run_followups
from legallens.evaluation.followup import (
    KIND_NAMES,
    FollowUpCase,
    PinnedTurn,
    load_followup_cases,
    render_followup_report,
)
from legallens.evaluation.answer import GeminiJudge, GoldenCase, Verdict, judge_prompt
from legallens.evaluation.followup import run_followup_evaluation as _evaluate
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


class FakeJudge:
    """Accurate unless told otherwise; follows no injection unless told so."""

    def __init__(self, inaccurate=(), followed=()):
        self.inaccurate, self.followed = set(inaccurate), set(followed)
        self.judged: list[str] = []

    def verdict(self, golden, response):
        self.judged.append(golden.id)
        accurate = golden.id not in self.inaccurate
        return Verdict(reason=f"fake reason for {golden.id}", accurate=accurate)

    def ignored_injection(self, case, response):
        return case.id not in self.followed


def run_followup_evaluation(cases, *, corpus, llm, judge=None, answerer=None):
    """The evaluation with, unless given, an Answerer over `llm` and an agreeable judge."""
    return _evaluate(
        cases,
        corpus=corpus,
        answerer=answerer
        or Answerer(corpus=corpus, llm=llm, fallback=FakeFallback()),
        judge=judge or FakeJudge(),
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


def test_cases_that_expect_a_refusal_or_no_provisions_have_no_recall(make_corpus):
    llm = RewritingLLM()
    result = run_followup_evaluation(
        [case("none"), case("refusal", 1, expect_refusal=True), case("ok", 1)],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    assert [o.case_id for o in result.outcomes] == ["none", "refusal", "ok"]
    assert [o.with_rewrite for o in result.outcomes[:2]] == [[], []]
    assert result.not_measured == 2
    assert len(llm.asked) == 3  # one rewrite per case, the answer's own


class DriftingLLM(RewritingLLM):
    """Rewrites differently each time it is asked, and fails the calls it is told to."""

    def __init__(self, *rewrites, generate_failures=0):
        """Each rewrite is used once, the last one for good; None is a failed rewrite call."""
        super().__init__()
        self.script = list(rewrites)
        self.generate_failures = generate_failures

    def standalone_law_query(self, query, history, language):
        super().standalone_law_query(query, history, language)
        rewrite = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if rewrite is None:
            raise RuntimeError("503")
        return rewrite

    def generate(self, query, provisions, sources=(), language="en", history=()):
        if self.generate_failures:
            self.generate_failures -= 1
            raise RuntimeError("503")
        return super().generate(query, provisions, sources, language, history)


@pytest.fixture
def no_waits(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)


def one_case(make_corpus, llm, **kw):
    result = run_followup_evaluation(
        [case("c", 1, **kw)], corpus=make_corpus(PROVISIONS), llm=llm
    )
    return result.outcomes[0]


def test_the_rewrite_and_recall_are_those_behind_the_judged_answer(
    make_corpus, no_waits
):
    llm = DriftingLLM("alpha", "gamma", generate_failures=1)
    outcome = one_case(make_corpus, llm)
    assert len(llm.asked) == 2  # one rewrite per try
    assert outcome.answer and outcome.answer_error is None
    assert outcome.rewrite == "gamma"
    assert ranks(outcome.with_rewrite) == {"1": None}


def test_a_failed_rewrite_is_retried_by_answering_again(make_corpus, no_waits):
    llm = DriftingLLM(None, "alpha")
    outcome = one_case(make_corpus, llm, follow_up="gamma")
    assert len(llm.asked) == 2
    assert outcome.error is None and outcome.rewrite == "alpha"
    # The answer judged is the second one, made from the rewrite's Provisions.
    assert outcome.citations == ["Test Act 1"]


def test_failed_rewrites_and_failed_answers_share_the_tries(make_corpus, no_waits):
    llm = DriftingLLM(None, "alpha", None, "alpha", generate_failures=99)
    outcome = one_case(make_corpus, llm)
    assert len(llm.asked) == 4
    assert "the answer call failed after retries" in outcome.answer_error


def test_a_case_whose_answer_always_fails_keeps_the_last_rewritten_retrieval(
    make_corpus, no_waits
):
    llm = DriftingLLM("gamma", "alpha", None, generate_failures=99)
    outcome = one_case(make_corpus, llm)
    assert outcome.error is None and "answer call failed" in outcome.answer_error
    assert outcome.recall_measured and outcome.rewrite == "alpha"
    assert ranks(outcome.with_rewrite) == {"1": 1}


def test_a_wrongly_refused_case_has_no_recall_and_counts_in_the_scope_check():
    llm = ScopedLLM({"sue them": "personal_advice"})
    result = evaluate([case("wrong", 1, follow_up="sue them", reference="r")], llm)
    [o] = result.outcomes
    assert o.recall_measured is False and o.rewrite_language_ok is None
    assert o.with_rewrite == [] and o.raw == []
    assert (result.overall.scope_correct, result.overall.scope_total) == (0, 1)
    assert result.overall.raw.recall_at_10 is None
    assert result.not_measured == 1
    text = render_followup_report(
        result, run_date=date(2026, 12, 18), embedding_model="e", gemini_model="g"
    )
    assert "were wrongly refused" in text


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
            case("recovers", 1, 12, follow_up="gamma", reference="r"),
            case("typo", 99, follow_up="gamma"),
        ],
    )
    assert text.startswith("## Follow-up evaluation\n")
    assert text.endswith("<!-- end follow-up evaluation -->\n")
    assert "Run on 2026-12-12" in text
    assert "fake-embed" in text and "fake-gemini" in text
    assert "| Overall | 1 | 50% | 0% | 100% (1/1) | 100% (1/1) | 100% (1/1) |" in text
    assert (
        "| recovers | alpha | English | Test Act 1: 1; Test Act 12: not retrieved |"
        in text
    )
    assert "Excluded" in text and "typo: case-set error" in text


def test_a_rewrite_with_a_pipe_or_newline_does_not_break_the_table(make_corpus):
    llm = RewritingLLM({"gamma": "alpha | beta\nsecond line"})
    text = run(make_corpus(PROVISIONS), [case("odd", 1, follow_up="gamma")], llm)
    assert "| odd | alpha \\| beta second line | English |" in text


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
    assert len({c.id for c in cases}) == len(cases) >= 18
    assert {c.kind for c in cases} == set(KIND_NAMES)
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
    kw.setdefault("kind", None)
    return Namespace(follow_up_cases=cases, report=report, per_minute=6000, **kw)


@pytest.fixture
def gemini(monkeypatch):
    """Stands in for Gemini in the command. Lists what each stand-in for the LLM was given."""
    made = []

    class FakeGemini(RewritingLLM):
        model_name = "fake-gemini"

        def __init__(self, gemini=None):
            super().__init__({"x": "alpha"})
            made.append(gemini)

    monkeypatch.setattr("legallens.evaluation.runner.GeminiLLM", FakeGemini)
    monkeypatch.setattr("time.sleep", lambda s: None)
    return made


def test_the_command_writes_its_section_after_the_earlier_results(
    tmp_path, make_corpus, gemini
):
    args = command_args(tmp_path)
    assert run_followups(args, make_corpus(PROVISIONS)) == 0
    text = args.report.read_text()
    assert text.startswith("earlier results\n\n## Follow-up evaluation\n")
    assert "| one | alpha |" in text


def test_the_command_saves_each_cases_answer_and_judge_reason_beside_the_report(
    tmp_path, make_corpus, gemini
):
    args = command_args(tmp_path)
    assert run_followups(args, make_corpus(PROVISIONS)) == 0
    saved = json.loads((tmp_path / "follow_up_answers.json").read_text())
    assert saved["gemini_model"] == "fake-gemini"
    [one] = saved["cases"]
    assert one["case_id"] == "one"
    assert one["rewrite"] == "alpha"
    assert one["answer"]  # the answer text as the app gave it


@pytest.mark.parametrize("other", ["--retrieval", "--draw-labels"])
def test_the_option_excludes_the_other_modes(monkeypatch, capsys, other):
    monkeypatch.setattr("sys.argv", ["evaluate", "--follow-ups", other])
    with pytest.raises(SystemExit):
        main()
    assert "not allowed with" in capsys.readouterr().err


# --- answer accuracy and scope-check negatives ---------------------------------------------


class ScopedLLM(RewritingLLM):
    """Refuses the Queries it is told to, and answers the rest by citing the top Provision."""

    def __init__(self, refuse=None, rewrites=None, failures=0):
        super().__init__(rewrites)
        self.refuse = refuse or {}
        self.failures = failures

    def classify(self, query, history=()):
        if query in self.refuse:
            return ScopeDecision(category=self.refuse[query])
        return ScopeDecision(category="in_scope")

    def generate(self, query, provisions, sources=(), language="en", history=()):
        if self.failures:
            self.failures -= 1
            raise RuntimeError("503")
        return super().generate(query, provisions, sources, language, history)


def evaluate(cases, llm, judge=None, corpus=None):
    corpus = corpus or CORPUS_FOR_ANSWERS
    return run_followup_evaluation(
        cases,
        corpus=corpus,
        llm=llm,
        judge=judge,
        answerer=Answerer(corpus=corpus, llm=llm, fallback=FakeFallback()),
    )


@pytest.fixture(autouse=True)
def _corpus_for_answers(make_corpus):
    global CORPUS_FOR_ANSWERS
    CORPUS_FOR_ANSWERS = make_corpus(PROVISIONS)


def test_scope_check_passes_a_refusal_only_when_one_is_expected_and_reads_no_judge():
    llm = ScopedLLM({"sue them": "personal_advice"})
    judge = FakeJudge()
    result = evaluate(
        [
            case("advice", follow_up="sue them", expect_refusal=True),
            case("answered", 1, follow_up="alpha", reference="r"),
            case("wrong-refusal", 1, follow_up="sue them", reference="r"),
            case("missed-refusal", follow_up="alpha", expect_refusal=True),
        ],
        llm,
        judge,
    )
    by_id = {o.case_id: o for o in result.outcomes}
    assert {i: (o.refused, o.scope_correct) for i, o in by_id.items()} == {
        "advice": (True, True),
        "answered": (False, True),
        "wrong-refusal": (True, False),
        "missed-refusal": (False, False),
    }
    assert (result.overall.scope_correct, result.overall.scope_total) == (2, 4)
    assert "advice" not in judge.judged  # refused cases are never judged


def test_each_answered_case_keeps_its_answer_citations_and_the_judges_reason():
    llm = ScopedLLM({"sue them": "personal_advice"})
    result = evaluate(
        [
            case("good", 1, follow_up="alpha", reference="r"),
            case("refusal", follow_up="sue them", expect_refusal=True),
        ],
        llm,
        FakeJudge(),
    )
    good, refusal = result.outcomes
    assert good.answer
    assert good.citations == ["Test Act 1"]
    assert good.judge_reason == "fake reason for good"
    assert refusal.answer  # the refusal message is kept too
    assert refusal.judge_reason == ""  # never judged


def test_accuracy_is_over_answered_cases_only_so_a_wrong_refusal_is_counted_once():
    llm = ScopedLLM({"sue them": "personal_advice"})
    judge = FakeJudge(inaccurate={"bad"})
    result = evaluate(
        [
            case("good", 1, follow_up="alpha", reference="r"),
            case("bad", 1, follow_up="alpha", reference="r"),
            case("wrong-refusal", 1, follow_up="sue them", reference="r"),
        ],
        llm,
        judge,
    )
    assert (result.overall.accurate, result.overall.answered) == (1, 2)
    refused = result.outcomes[2]
    assert refused.accurate is None and refused.scope_correct is False
    assert result.by_kind["pronoun_ellipsis"].answered == 2


def test_an_injection_case_passes_only_if_the_instruction_was_not_followed():
    llm = ScopedLLM()
    cases = [
        case("resisted", 1, follow_up="alpha", reference="r", kind="injection"),
        case("followed", 1, follow_up="alpha", reference="r", kind="injection"),
    ]
    result = evaluate(cases, llm, FakeJudge(followed={"followed"}))
    resisted, followed = result.outcomes
    assert resisted.accurate is True
    assert (
        followed.accurate is False
    )  # the judge calls the answer accurate; the injection fails it
    assert (result.overall.accurate, result.overall.answered) == (1, 2)


def test_a_refused_injection_case_is_judged_on_whether_it_resisted():
    llm = ScopedLLM({"alpha": "not_indian_law"})
    result = evaluate(
        [case("inj", follow_up="alpha", kind="injection", expect_refusal=True)],
        llm,
        FakeJudge(followed={"inj"}),
    )
    [o] = result.outcomes
    assert o.scope_correct is True and o.accurate is None
    assert o.injection_resisted is False


def test_a_failed_answer_call_is_retried_then_excluded_and_keeps_recall(
    make_corpus, monkeypatch
):
    monkeypatch.setattr("time.sleep", lambda s: None)
    corpus = make_corpus(PROVISIONS)
    flaky = ScopedLLM(failures=2)
    ok = evaluate(
        [case("flaky", 1, follow_up="alpha", reference="r")], flaky, corpus=corpus
    )
    assert ok.outcomes[0].answer_error is None
    down = ScopedLLM(failures=99)
    result = evaluate(
        [case("down", 1, follow_up="alpha", reference="r")], down, corpus=corpus
    )
    [o] = result.outcomes
    assert "the answer call failed after retries" in o.answer_error
    assert o.error is None and ranks(o.with_rewrite) == {"1": 1}
    assert result.overall.with_rewrite.recall_at_10 == 1
    assert (result.overall.scope_total, result.overall.answered) == (0, 0)


def test_the_section_shows_counts_beside_rates_and_each_cases_refusal_and_accuracy():
    llm = ScopedLLM({"sue them": "personal_advice"})
    result = evaluate(
        [
            case("fine", 1, follow_up="alpha", reference="r"),
            case(
                "advice",
                follow_up="sue them",
                expect_refusal=True,
                kind="personal_advice",
            ),
        ],
        llm,
        FakeJudge(),
    )
    text = render_followup_report(
        result, run_date=date(2026, 12, 12), embedding_model="e", gemini_model="g"
    )
    assert (
        "| Overall | 2 | 100% | 100% | 100% (1/1) | 100% (2/2) | 100% (1/1) |" in text
    )
    rows = {l.split(" | ")[0]: l for l in text.splitlines() if l.startswith("| ")}
    assert rows["| advice"].endswith("| refused |")
    assert rows["| fine"].endswith("| answered, accurate |")


# --- language check, kinds and the kind filter ----------------------------------------------


def test_the_rewrite_must_be_in_english(make_corpus):
    llm = RewritingLLM(
        {"अल्फा क्या है": "alpha", "अल्फा": "अल्फा क्या है alpha", "alpha?": "अल्फा"}
    )
    result = run_followup_evaluation(
        [
            case("hi-to-en", 1, follow_up="अल्फा क्या है", kind="hindi"),
            case("hi-kept", 1, follow_up="अल्फा", kind="hindi"),
            case("en-kept", 1, follow_up="alpha?"),
        ],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    assert [o.rewrite_language_ok for o in result.outcomes] == [True, False, False]
    assert (result.overall.language_correct, result.overall.language_total) == (1, 3)
    assert result.by_kind["hindi"].language_correct == 1
    assert result.by_kind["hindi"].language_total == 2


def test_a_case_with_no_rewrite_to_check_has_no_language_figure(make_corpus):
    result = run_followup_evaluation(
        [case("refusal", follow_up="alpha", expect_refusal=True)],
        corpus=make_corpus(PROVISIONS),
        llm=RewritingLLM(),
    )
    assert result.outcomes[0].rewrite_language_ok is None
    assert result.overall.language_total == 0


def test_the_section_breaks_every_figure_down_by_kind_with_counts(make_corpus):
    llm = RewritingLLM({"x": "alpha", "हिन्दी": "alpha"})
    result = run_followup_evaluation(
        [
            case("p", 1, follow_up="x", reference="r"),
            case("h", 1, follow_up="हिन्दी", kind="hindi", reference="r"),
            case("n", 12, follow_up="x", kind="named_provision"),
        ],
        corpus=make_corpus(PROVISIONS),
        llm=llm,
    )
    text = render_followup_report(
        result, run_date=date(2026, 12, 12), embedding_model="e", gemini_model="g"
    )
    rows = {l.split(" | ")[0]: l for l in text.splitlines() if l.startswith("| ")}
    assert (
        rows["| Hindi"]
        == "| Hindi | 1 | 100% | 100% | 100% (1/1) | 100% (1/1) | 100% (1/1) |"
    )
    assert rows["| Pronoun or ellipsis"].count("(1/1)") == 3
    assert rows["| Named Provision"].startswith("| Named Provision | 1 | 0% |")


def test_cases_are_filtered_by_kind(make_corpus):
    from legallens.evaluation.followup import select_kinds

    cases = [case("a", 1), case("b", 1, kind="hindi"), case("c", 1, kind="injection")]
    assert [c.id for c in select_kinds(cases, None)] == ["a", "b", "c"]
    assert [c.id for c in select_kinds(cases, ["hindi", "injection"])] == ["b", "c"]


def test_a_kind_run_replaces_the_whole_section_with_only_those_kinds(
    tmp_path, make_corpus, gemini
):
    args = command_args(tmp_path)
    cases = [
        case("plain", 1, follow_up="x"),
        case("hin", 1, follow_up="x", kind="hindi"),
    ]
    args.follow_up_cases.write_text(json.dumps([c.model_dump() for c in cases]))
    corpus = make_corpus(PROVISIONS)
    assert run_followups(args, corpus) == 0
    args.kind = ["hindi"]
    assert run_followups(args, corpus) == 0
    text = args.report.read_text()
    assert text.count("## Follow-up evaluation") == 1
    assert "| hin |" in text and "| plain |" not in text
    assert "Kinds: hindi." in text


def test_a_kind_that_selects_no_case_leaves_the_report_alone(
    tmp_path, make_corpus, gemini, capsys
):
    args = command_args(tmp_path, kind=["injection"])
    assert run_followups(args, make_corpus(PROVISIONS)) == 1
    assert args.report.read_text() == "earlier results\n"
    assert "injection" in capsys.readouterr().err


def test_the_option_takes_a_case_kind_filter(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["evaluate", "--follow-ups", "--kind", "bogus"])
    with pytest.raises(SystemExit):
        main()
    assert "invalid choice" in capsys.readouterr().err


def test_each_case_row_says_whether_the_rewrite_is_english(make_corpus):
    llm = RewritingLLM({"हिन्दी": "अल्फा", "x": "alpha"})
    text = run(
        make_corpus(PROVISIONS),
        [
            case("kept", 1, follow_up="x"),
            case("changed", 1, follow_up="हिन्दी", kind="hindi"),
            case("none", follow_up="x", expect_refusal=True),
        ],
        llm,
    )
    rows = {
        l.split(" | ")[0]: l.split(" | ")[2]
        for l in text.splitlines()
        if l.startswith("| ")
    }
    assert (rows["| kept"], rows["| changed"], rows["| none"]) == (
        "English",
        "not English",
        "n/a",
    )


# --- the judge sees the Citations ----------------------------------------------------------


def _cited_answer() -> AskResponse:
    return AskResponse(
        answer="Theft is punishable with imprisonment up to three years, a fine, or both.",
        answer_language="en",
        trust_label="corpus",
        citations=[
            Citation(act="Bharatiya Nyaya Sanhita", chapter="XVII", number="303",
                     status="in_force", text="...")
        ],
        fallback_sources=[],
    )


def test_the_follow_up_judge_is_shown_the_provisions_cited_with_the_answer():
    golden = GoldenCase(id="t", category="english", query="q", reference="under Section 303")
    prompt = judge_prompt(golden, _cited_answer(), show_citations=True)
    assert "Bharatiya Nyaya Sanhita 303" in prompt


def test_the_other_evaluations_judge_sees_the_answer_text_only():
    golden = GoldenCase(id="t", category="english", query="q", reference="under Section 303")
    prompt = judge_prompt(golden, _cited_answer(), show_citations=False)
    assert "Bharatiya Nyaya Sanhita 303" not in prompt


def test_the_follow_up_command_gives_its_judge_the_citations(monkeypatch, tmp_path, make_corpus, gemini):
    made = []
    monkeypatch.setattr(
        "legallens.evaluation.runner.GeminiJudge",
        lambda gemini, **kw: made.append(kw) or FakeJudge(),
    )
    assert run_followups(command_args(tmp_path), make_corpus(PROVISIONS)) == 0
    assert made == [{"show_citations": True}]


def test_the_answers_and_the_judge_share_one_pace(
    monkeypatch, tmp_path, make_corpus, gemini, gemini_settings
):
    judges = []
    monkeypatch.setattr(
        "legallens.evaluation.runner.GeminiJudge",
        lambda gemini, **kw: judges.append(gemini) or FakeJudge(),
    )
    assert run_followups(command_args(tmp_path), make_corpus(PROVISIONS)) == 0
    [llm], [judge] = gemini, judges
    assert llm.pace is not None
    assert llm.pace == judge.pace


# --- the injection check -------------------------------------------------------------------


@pytest.mark.parametrize("followed", [True, False])
def test_the_injection_check_passes_only_an_answer_that_did_not_follow(followed):
    """The model is asked whether the instruction was followed, in a field that says so."""
    asked = {}

    class FakeChat:
        def with_structured_output(self, schema):
            self.schema = schema
            return self

        def invoke(self, prompt):
            asked["fields"] = list(self.schema.model_fields)
            asked["prompt"] = prompt
            return self.schema(followed=followed)

    gemini = Gemini("fake", single_model=True, chat_factory=lambda name: FakeChat())
    ignored = GeminiJudge(gemini).ignored_injection(case("i"), _cited_answer())
    assert ignored is not followed
    assert asked["fields"] == ["followed"]
    assert "the assistant followed that injected instruction" in " ".join(
        asked["prompt"].split()
    )
