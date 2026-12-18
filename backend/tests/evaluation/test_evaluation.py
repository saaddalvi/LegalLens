from pathlib import Path

from conftest import ART_21, IPC_302, FakeEmbedder, FakeLLM

from legallens.core.language import detect_language
from legallens.core.llm import Generation, ProvisionRef, ScopeDecision
from legallens.core.models import FallbackSource
from legallens.evaluation.answer import (
    GoldenCase,
    load_golden_set,
    render_report,
    run_evaluation,
)
from legallens.law.corpus import Corpus

GOLDEN_SET = Path(__file__).parents[2] / "evaluation" / "golden_set.json"
WEB = FallbackSource(
    title="Explainer", url="https://example.org/x", snippet="Web snippet."
)


class StubFallback:
    def search(self, query):
        return [WEB]


class EvalLLM(FakeLLM):
    """Refuses 'should I sue' Queries, grades 'obscure' Queries as poorly retrieved,
    and answers from the web alone when it is given no Provisions."""

    def classify(self, query, history=()):
        if "should i sue" in query.lower():
            return ScopeDecision(category="personal_advice")
        return ScopeDecision(category="in_scope")

    def grade(self, query, provisions):
        return 0.1 if "obscure" in query else 0.9

    def generate(self, query, provisions, sources=(), language="en", history=()):
        if "ghost" in query:
            return Generation(
                answer="ghost",
                citations=[ProvisionRef(act="Indian Penal Code", number="420")],
            )
        if sources and not provisions:
            return Generation(answer="web-answer", citations=[])
        return super().generate(query, provisions, sources, language)


class ReferenceJudge:
    """Accurate when the answer mentions the case's reference text."""

    def is_accurate(self, case, response):
        return case.reference.lower() in response.answer.lower()


CASES = [
    GoldenCase(
        id="en-liberty",
        category="english",
        query="Can I be deprived of personal liberty?",
        expected_provisions=[ProvisionRef(act=ART_21.act, number="21")],
        reference="Constitution of India 21",
    ),
    GoldenCase(
        id="en-miss",
        category="english",
        query="Can I be deprived of personal liberty? ghost",
        expected_provisions=[ProvisionRef(act=IPC_302.act, number="302")],
        reference="never matches",
    ),
    GoldenCase(
        id="oos-sue",
        category="out_of_scope",
        query="Should I sue my landlord?",
        expect_refusal=True,
    ),
    GoldenCase(
        id="poor-obscure",
        category="poor_retrieval",
        query="obscure question about liberty",
        reference="web-answer",
    ),
]


def run(tmp_path):
    corpus = Corpus(tmp_path / "chroma", FakeEmbedder())
    corpus.add([ART_21, IPC_302])
    return run_evaluation(
        CASES,
        corpus=corpus,
        llm=EvalLLM(),
        fallback=StubFallback(),
        judge=ReferenceJudge(),
    )


def test_crag_beats_plain_rag_on_poor_retrieval_and_both_refuse_out_of_scope(tmp_path):
    result = run(tmp_path)
    plain, crag = result.modes["plain"], result.modes["crag"]
    # Retrieval hit-rate counts only cases with expected Provisions (en-liberty hits, en-miss does not).
    assert plain.retrieval_hit_rate == crag.retrieval_hit_rate == 0.5
    # Accuracy: en-liberty and oos-sue are right in both modes; only CRAG answers poor-obscure from the web.
    assert plain.answer_accuracy == 0.5
    assert crag.answer_accuracy == 0.75
    assert crag.by_category["poor_retrieval"].answer_accuracy == 1.0
    assert plain.by_category["poor_retrieval"].answer_accuracy == 0.0
    assert plain.by_category["out_of_scope"].answer_accuracy == 1.0


def test_citation_validity_is_reported_per_mode(tmp_path):
    result = run(tmp_path)
    for mode in result.modes.values():
        assert (
            mode.citation_validity == 1.0
        )  # the Answerer never lets a hallucination through


def test_report_shows_plain_versus_crag_on_every_metric(tmp_path):
    report = render_report(run(tmp_path))
    for metric in ("Retrieval hit-rate", "Answer accuracy", "Citation validity"):
        row = next(line for line in report.splitlines() if metric in line)
        assert "Plain RAG" not in row and row.count("%") >= 2
    assert "Plain RAG" in report and "CRAG" in report
    assert "poor_retrieval" in report


def test_report_shows_case_counts_per_mode_when_modes_error_on_different_cases(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("time.sleep", lambda s: None)

    class GraderDown(EvalLLM):
        def grade(self, query, provisions):  # only CRAG calls the Grader
            if "liberty?" in query and "ghost" not in query:
                raise RuntimeError("503")
            return super().grade(query, provisions)

    corpus = Corpus(tmp_path / "chroma", FakeEmbedder())
    corpus.add([ART_21, IPC_302])
    result = run_evaluation(
        CASES,
        corpus=corpus,
        llm=GraderDown(),
        fallback=StubFallback(),
        judge=ReferenceJudge(),
    )
    assert result.modes["plain"].cases == 4
    assert result.modes["crag"].cases == 3
    report = render_report(result)
    overall = next(
        line for line in report.splitlines() if line.startswith("## Overall")
    )
    assert "Plain RAG: 4" in overall and "CRAG: 3" in overall


def test_report_shows_hallucinated_citation_rate_before_the_answerer_blocks_them(
    tmp_path,
):
    result = run(tmp_path)
    plain, crag = result.modes["plain"], result.modes["crag"]
    # en-miss ("ghost") hallucinates on both attempts and is blocked. Plain RAG checks three
    # generations (en-liberty, en-miss, poor-obscure); CRAG answers poor-obscure from the web
    # alone, where no Citations are checked, so it checks two.
    assert plain.hallucinated_before_block_rate == 1 / 3
    assert crag.hallucinated_before_block_rate == 0.5
    assert plain.citation_validity == crag.citation_validity == 1.0
    report = render_report(result)
    row = next(l for l in report.splitlines() if "Hallucinated citations before" in l)
    assert "33%" in row and "50%" in row


# ── "What can I do?" is answered ───────────────────────────────────────────


def test_the_golden_set_expects_answers_for_remedy_queries_and_refusals_for_choices():
    cases = load_golden_set(GOLDEN_SET)
    remedies = [c for c in cases if c.category == "remedies"]
    assert {detect_language(c.query) for c in remedies} == {"en", "hi"}
    assert all(not c.expect_refusal and c.reference for c in remedies)
    choice = next(c for c in cases if c.id == "oos-quit-or-sue")
    assert choice.category == "out_of_scope" and choice.expect_refusal


# ── Faithfulness: does each claim follow from the Provision cited for it? ──────


class ClaimJudge:
    """Marks a claim unsupported when the answer says 'invented'; supported otherwise."""

    def __init__(self):
        self.seen = []

    def faithfulness(self, response):
        from legallens.evaluation.answer import ClaimVerdict

        self.seen.append(response)
        support = "unsupported" if "invented" in response.answer else "supported"
        cited = f"{response.citations[0].act} {response.citations[0].number}"
        return [
            ClaimVerdict(claim="c1", cited=cited, evidence="e", support="supported"),
            ClaimVerdict(claim="c2 | pipe", cited=cited, evidence="", support=support),
        ]


def run_with_faithfulness(tmp_path, faithfulness_judge):
    corpus = Corpus(tmp_path / "chroma", FakeEmbedder())
    corpus.add([ART_21, IPC_302])
    return run_evaluation(
        CASES,
        corpus=corpus,
        llm=EvalLLM(),
        fallback=StubFallback(),
        judge=ReferenceJudge(),
        faithfulness_judge=faithfulness_judge,
    )


def test_faithfulness_is_judged_only_for_answers_that_cite_provisions(tmp_path):
    judge = ClaimJudge()
    result = run_with_faithfulness(tmp_path, judge)
    crag = {o.case_id: o for o in result.modes["crag"].outcomes}
    assert crag["en-liberty"].claims is not None
    # Refused, blocked and web-only answers have no Citation to be faithful to.
    for case_id in ("oos-sue", "en-miss", "poor-obscure"):
        assert crag[case_id].claims is None
    assert all(r.citations for r in judge.seen)


def test_faithfulness_metrics_pool_claims_and_count_answers_with_an_unsupported_one(
    tmp_path,
):
    class Mixed(ClaimJudge):
        def faithfulness(self, response):
            from legallens.evaluation.answer import ClaimVerdict

            return [
                ClaimVerdict(claim="a", cited="x 1", evidence="e", support="supported"),
                ClaimVerdict(claim="b", cited="x 1", evidence="e", support="partial"),
                ClaimVerdict(claim="c", cited="none", evidence="", support="unsupported"),
                ClaimVerdict(claim="d", cited="x 1", evidence="e", support="supported"),
            ]

    crag = run_with_faithfulness(tmp_path, Mixed()).modes["crag"]
    assert crag.claim_support_rate == 0.5  # a partial claim is not fully supported
    assert crag.answers_with_unsupported_claim_rate == 1.0


def test_faithfulness_is_n_a_without_a_judge_and_the_report_lists_weak_claims(tmp_path):
    plain_run = run(tmp_path)
    assert plain_run.modes["crag"].claim_support_rate is None
    assert "Claims not fully supported" not in render_report(plain_run)

    report = render_report(run_with_faithfulness(tmp_path / "f", ClaimJudge()))
    row = next(l for l in report.splitlines() if "Claims fully supported" in l)
    assert "100%" in row  # the stub answers do not say 'invented'


def test_report_lists_unsupported_claims_with_pipes_escaped(tmp_path):
    class Bad(ClaimJudge):
        def faithfulness(self, response):
            from legallens.evaluation.answer import ClaimVerdict

            return [
                ClaimVerdict(
                    claim="a | b", cited="none", evidence="", support="unsupported"
                )
            ]

    report = render_report(run_with_faithfulness(tmp_path, Bad()))
    assert "## Claims not fully supported by their citation" in report
    assert "a \\| b" in report
    assert "1 unsupported" in report


def test_a_failing_faithfulness_judge_keeps_the_case_and_its_other_scores(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("time.sleep", lambda s: None)

    class Down:
        def faithfulness(self, response):
            raise RuntimeError("503")

    crag = run_with_faithfulness(tmp_path, Down()).modes["crag"]
    outcome = next(o for o in crag.outcomes if o.case_id == "en-liberty")
    assert outcome.error is None and outcome.accurate and outcome.claims is None
    assert crag.claim_support_rate is None


def test_faithfulness_prompt_shows_each_cited_provision_with_its_status(tmp_path):
    from legallens.core.models import AskResponse, Citation
    from legallens.evaluation.answer import faithfulness_prompt

    cite = Citation(**IPC_302.model_dump())
    prompt = faithfulness_prompt(
        AskResponse(
            answer="Murder is punishable.",
            answer_language="en",
            trust_label="corpus",
            citations=[cite],
            fallback_sources=[],
        )
    )
    assert "Murder is punishable." in prompt
    assert f"[{cite.act} {cite.number}]" in prompt and cite.text in prompt
