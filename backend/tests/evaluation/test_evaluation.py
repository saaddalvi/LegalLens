from pathlib import Path

import pytest
from conftest import (
    ART_21,
    IPC_302,
    FakeEmbedder,
    FakeLLM,
    GradingStub,
    generation,
)

from legallens.core.language import detect_language
from legallens.core.llm import DraftPoint, Generation, ProvisionRef, ScopeDecision
from legallens.core.models import (
    AskResponse,
    Citation,
    FallbackSource,
    Point,
    Provision,
    ProvisionKey,
)
from legallens.evaluation.answer import (
    RETRIES,
    ClaimVerdict,
    GeminiJudge,
    GoldenCase,
    faithfulness_prompt,
    judging_gemini,
    load_golden_set,
    provision_evidence,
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
            return generation(
                answer="ghost",
                citations=[ProvisionRef(act="Indian Penal Code", number="420")],
            )
        if sources and not provisions:
            return generation(answer="web-answer", citations=[])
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


# ── Faithfulness: does each claim follow from the Provisions its Point names? ──


def verdict(claim, point=1, support="supported", other="", evidence="e"):
    return ClaimVerdict(
        claim=claim, point=point, evidence=evidence, support=support, other=other
    )


class ClaimJudge:
    """Gives the same verdicts on every answer, and remembers which answers it was shown."""

    def __init__(self, *verdicts):
        self.verdicts = verdicts or (verdict("c1"),)
        self.seen = []

    def faithfulness(self, response):
        self.seen.append(response)
        return list(self.verdicts)


ART = f"{ART_21.act} 21"
IPC = f"{IPC_302.act} 302"


class PointsLLM(GradingStub):
    """Is given Provisions and a web source, and answers with four Points: one naming Article 21,
    one naming nothing, one naming the web source, and one naming IPC 302 and the web source."""

    score = 0.5  # ambiguous: CRAG adds the Fallback's sources to the Provisions

    def generate(self, query, provisions, sources=(), language="en", history=()):
        art_21 = ProvisionRef(act=ART_21.act, number="21")
        ipc_302 = ProvisionRef(act=IPC_302.act, number="302")
        return Generation(
            points=[
                DraftPoint(text="Liberty is protected.", citations=[art_21]),
                DraftPoint(text="Bail is a right."),
                DraftPoint(text="A site says so.", web_sources=[1]),
                DraftPoint(text="Murder.", citations=[ipc_302], web_sources=[1]),
            ]
        )


def run_with_faithfulness(tmp_path, faithfulness_judge, *, cases=CASES, llm=None):
    corpus = Corpus(tmp_path / "chroma", FakeEmbedder())
    corpus.add([ART_21, IPC_302])
    return run_evaluation(
        cases,
        corpus=corpus,
        llm=llm or EvalLLM(),
        fallback=StubFallback(),
        judge=ReferenceJudge(),
        faithfulness_judge=faithfulness_judge,
    )


def judged_points(tmp_path, *verdicts):
    """The run in which the answer of four Points (PointsLLM) got these verdicts, in CRAG mode."""
    return run_with_faithfulness(
        tmp_path, ClaimJudge(*verdicts), cases=CASES[:1], llm=PointsLLM()
    )


def answer_of(points, *provisions):
    return AskResponse(
        answer="\n\n".join(p.text for p in points),
        answer_language="en",
        trust_label="corpus",
        citations=[Citation(**p.model_dump()) for p in provisions],
        fallback_sources=[WEB],
        points=points,
    )


def key(provision):
    return ProvisionKey(act=provision.act, number=provision.number)


def test_the_judge_is_shown_which_provisions_each_point_names():
    prompt = faithfulness_prompt(
        answer_of(
            [
                Point(text="Liberty is protected.", citations=[key(ART_21)]),
                Point(text="Bail is a right."),
                Point(text="A site says so.", web=[WEB.url]),
                Point(
                    text="Both.", citations=[key(ART_21), key(IPC_302)], web=[WEB.url]
                ),
            ],
            ART_21,
            IPC_302,
        )
    )
    assert f"Point 1 (rests on: {ART}): Liberty is protected." in prompt
    assert "Point 2 (rests on: nothing): Bail is a right." in prompt
    assert "Point 3 (rests on: web sources only): A site says so." in prompt
    # The judge is not shown the web source, so it is not told of it here.
    assert f"Point 4 (rests on: {ART}; {IPC}): Both." in prompt
    for provision, name in ((ART_21, ART), (IPC_302, IPC)):
        assert f"[{name}]\n" in prompt and provision.text in prompt


def test_the_judge_is_told_the_repeal_date_of_the_old_codes_only():
    ipc = IPC_302.model_copy(update={"superseded_by": "Bharatiya Nyaya Sanhita 103"})
    bns = Provision(
        act="Bharatiya Nyaya Sanhita",
        chapter="VI",
        number="103",
        status="in_force",
        text="Whoever commits murder shall be punished.",
        supersedes="Indian Penal Code 302; Indian Penal Code 303",
    )
    article = Provision(
        act="Constitution of India",
        chapter="Part III",
        number="31",
        status="repealed",
        text="Repealed.",
    )
    assert provision_evidence(ipc) == (
        "Repealed on 1 July 2024; replaced by Bharatiya Nyaya Sanhita 103\n" + ipc.text
    )
    assert provision_evidence(bns) == (
        "In force; replaces Indian Penal Code 302 (repealed on 1 July 2024), "
        "Indian Penal Code 303 (repealed on 1 July 2024)\n" + bns.text
    )
    assert provision_evidence(article) == "Repealed\nRepealed."
    model = article.model_copy(update={"act": "Model Tenancy Act", "status": "model"})
    assert provision_evidence(model) == (
        "From a model Act, a template that States may adopt: not law in force by itself\n"
        "Repealed."
    )

    noted = bns.model_copy(update={"note": "Sub-section (2) is not in force."})
    assert provision_evidence(Citation(**noted.model_dump())) == (
        "In force; replaces Indian Penal Code 302 (repealed on 1 July 2024), "
        "Indian Penal Code 303 (repealed on 1 July 2024); "
        "note: Sub-section (2) is not in force.\n" + bns.text
    )

    prompt = faithfulness_prompt(
        answer_of([Point(text="Murder.", citations=[key(bns)])], ipc, bns, article)
    )
    for provision in (ipc, bns, article):
        assert (
            f"[{provision.act} {provision.number}]\n{provision_evidence(provision)}"
            in prompt
        )
    assert (
        "any note that part of it is not in force or has no effect yet, that a later Act, rule"
        " or order changes its effect, or that a court has struck part of it down."
    ) in " ".join(prompt.split())


def test_an_answer_with_points_and_no_citations_is_judged(tmp_path):
    judge = ClaimJudge(verdict("c", support="unsupported"))
    crag = run_with_faithfulness(tmp_path, judge).modes["crag"]
    outcome = next(o for o in crag.outcomes if o.case_id == "poor-obscure")
    assert outcome.response.citations == []
    assert [(c.basis, c.cited) for c in outcome.claims] == [("none", "none")]


def test_refusals_and_blocked_answers_are_not_judged(tmp_path):
    judge = ClaimJudge()
    crag = run_with_faithfulness(tmp_path, judge).modes["crag"]
    outcomes = {o.case_id: o for o in crag.outcomes}
    assert outcomes["en-liberty"].claims is not None
    assert outcomes["oos-sue"].claims is None and outcomes["en-miss"].claims is None
    assert all(r.points for r in judge.seen)


def test_each_claim_is_given_what_its_point_rests_on(tmp_path):
    crag = judged_points(tmp_path, *(verdict("c", point=n) for n in (1, 2, 3, 4)))
    claims = crag.modes["crag"].outcomes[0].claims
    assert [(c.basis, c.cited) for c in claims] == [
        ("marker", ART),
        ("none", "none"),
        ("web", "none"),
        ("marker", IPC),  # a Provision and a web source
    ]


def test_figures_for_a_mix_of_claims(tmp_path):
    m = judged_points(
        tmp_path,
        verdict("a", point=1),
        verdict("b", point=1, support="partial"),
        verdict("c", point=1, support="unsupported", other=IPC),
        verdict("d", point=2, support="unsupported"),
        verdict("e", point=3, support="unsupported"),
    ).modes["crag"]
    assert m.marker_support_rate == 1 / 3 and m.wrong_marker_rate == 1 / 3
    assert m.unsourced_claim_rate == 1 / 4 and m.web_only_claims == 1
    assert m.answers_with_unsupported_claim_rate == 1.0


def test_a_wrong_marker_alone_is_not_an_unsupported_claim(tmp_path):
    m = judged_points(tmp_path, verdict("a", support="unsupported", other=IPC)).modes[
        "crag"
    ]
    assert m.wrong_marker_rate == 1.0 and m.marker_support_rate == 0.0
    assert m.answers_with_unsupported_claim_rate == 0.0


def test_an_answer_resting_on_the_web_alone_has_no_part_in_the_marker_figures(tmp_path):
    m = judged_points(tmp_path, verdict("a", point=3, support="unsupported")).modes[
        "crag"
    ]
    assert m.web_only_claims == 1
    assert m.marker_support_rate is None and m.unsourced_claim_rate is None
    assert m.answers_with_unsupported_claim_rate is None


@pytest.mark.parametrize(
    "point, written, kept",
    [
        (1, f"[{IPC}]", IPC),
        (1, f"{ART}; {IPC}", IPC),  # Article 21 is what the Point itself names
        (1, "IPC 302", IPC),
        (1, "Section 302 of the Indian Penal Code", IPC),
        (1, "Section 302(1) of the Indian Penal Code", IPC),
        (1, "Indian Penal Code 302(1)", IPC),
        (1, "Indian Penal Code Section 302", IPC),
        (1, "Indian Penal Code, 1860, Section 302", IPC),
        (1, "Indian Penal Code (IPC) 302", IPC),
        (1, "Section 302, Indian Penal Code", IPC),
        (1, "Indian Penal Code 302.", IPC),
        (1, "indian penal code 302", IPC),
        (1, "IPC 302; Indian Penal Code 302", IPC),
        (4, "Article 21 of the Constitution", ART),
        (4, "Constitution of India, Article 21", ART),
        (4, "Constitution of India, 1950, Art. 21(1)", ART),
        (4, "constitution of india 21", ART),
        (4, "Article 21A of the Constitution", ""),  # not cited with the answer
        (1, "BNS 103", ""),
        (1, "Bharatiya Nyaya Sanhita 103", ""),
        (1, ART, ""),
        (1, "Article 21 of the Constitution", ""),
        (4, "IPC 302", ""),
        (1, "none", ""),
        (1, "None.", ""),
        (1, "N/A", ""),
        (1, "", ""),
    ],
)
def test_only_another_cited_provision_makes_a_marker_wrong_however_it_is_written(
    tmp_path, caplog, point, written, kept
):
    m = judged_points(
        tmp_path, verdict("a", point=point, support="unsupported", other=written)
    ).modes["crag"]
    assert m.outcomes[0].claims[0].other == kept
    assert m.wrong_marker_rate == (1.0 if kept else 0.0)
    assert m.answers_with_unsupported_claim_rate == (0.0 if kept else 1.0)
    assert "cannot tell which Provision" not in caplog.text


def test_a_provision_the_judge_names_unreadably_is_logged(tmp_path, caplog):
    written = f"the murder section; {IPC}"
    m = judged_points(
        tmp_path, verdict("a", support="unsupported", other=written)
    ).modes["crag"]
    assert m.outcomes[0].claims[0].other == IPC
    assert "cannot tell which Provision the judge means: the murder section" in (
        caplog.text
    )


@pytest.mark.parametrize("point", [2, 3])
def test_a_claim_whose_point_names_no_provision_is_never_supported(tmp_path, point):
    m = judged_points(
        tmp_path, verdict("a", point=point), verdict("b", point=point, other=IPC)
    ).modes["crag"]
    claims = m.outcomes[0].claims
    assert [(c.support, c.other) for c in claims] == [
        ("unsupported", ""),
        ("unsupported", IPC),
    ]
    # The web Point's claims are counted apart.
    assert m.answers_with_unsupported_claim_rate == (1.0 if point == 2 else None)


def test_the_report_names_the_answers_whose_claims_could_not_be_judged(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("time.sleep", lambda s: None)

    class DownForTheWeb(ClaimJudge):
        def faithfulness(self, response):
            if response.fallback_sources:
                raise RuntimeError("503")
            return super().faithfulness(response)

    result = run_with_faithfulness(tmp_path, DownForTheWeb())
    line = (
        "The claims of 1 answers could not be judged after retries and are excluded from the "
        "figures about claims: poor-obscure (CRAG)"
    )
    assert line in render_report(result).splitlines()
    # Refused and blocked answers had no claims to judge.
    all_judged = run_with_faithfulness(tmp_path, ClaimJudge())
    assert "could not be judged" not in render_report(all_judged)
    assert "could not be judged" not in render_report(run(tmp_path))


@pytest.mark.parametrize("point", [0, -1, 5])
def test_a_verdict_on_a_point_that_does_not_exist_counts_as_a_failed_judgement(
    tmp_path, monkeypatch, point
):
    monkeypatch.setattr("time.sleep", lambda s: None)
    judge = ClaimJudge(verdict("a"), verdict("b", point=point))
    result = run_with_faithfulness(tmp_path, judge, cases=CASES[:1], llm=PointsLLM())
    outcome = result.modes["crag"].outcomes[0]
    assert len(judge.seen) == 2 * RETRIES  # in each mode
    assert outcome.claims is None
    assert outcome.error is None and outcome.retrieval_hit
    assert result.modes["crag"].marker_support_rate is None


def test_the_judge_never_uses_the_backup_model(monkeypatch):
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "backup")
    assert judging_gemini().fallback_model_name is None


def test_the_judge_tries_once_and_keeps_the_pace_it_is_given(gemini_settings):
    pace = object()
    assert vars(judging_gemini(pace)) == {
        "single_model": True,
        "max_retries": 1,
        "pace": pace,
    }


def test_the_faithfulness_judge_is_given_a_minute():
    timeouts = []

    class RecordingGemini:
        def ask(self, schema, prompt, *, timeout=30):
            timeouts.append(timeout)
            return schema.model_construct(claims=[])

    judge = GeminiJudge(RecordingGemini())
    response = AskResponse(
        answer="A.",
        answer_language="en",
        trust_label="corpus",
        citations=[],
        fallback_sources=[],
    )
    judge.verdict(CASES[0], response)
    judge.faithfulness(response)
    assert timeouts == [30, 60]


def test_faithfulness_is_n_a_without_a_judge(tmp_path):
    result = run(tmp_path)
    crag = result.modes["crag"]
    assert crag.marker_support_rate is None and crag.web_only_claims is None
    assert "## Claims not fully supported" not in render_report(result)


def test_the_report_gives_a_row_for_each_figure(tmp_path):
    result = judged_points(
        tmp_path,
        verdict("a", point=1),
        verdict("b", point=2, support="unsupported"),
        verdict("c", point=3, support="unsupported"),
    )
    result.modes["plain"] = result.modes["crag"]
    rows = render_report(result).splitlines()
    for row in (
        "| Claims fully supported by their Marker | 100% | 100% |",
        "| Claims with the wrong Marker | 0% | 0% |",
        "| Claims with no source | 50% | 50% |",
        "| Answers with an unsupported claim | 100% | 100% |",
        "| Claims resting on web sources only (not judged) | 1 | 1 |",
        "| Answers rewritten for a source not shown | 0% | 0% |",
        "| Answers blocked | 0% | 0% |",
    ):
        assert row in rows


def test_the_report_lists_every_weak_wrong_or_unsourced_claim_and_what_is_wrong(
    tmp_path,
):
    result = judged_points(
        tmp_path,
        verdict("fine", point=1),
        verdict("half | true", point=1, support="partial", evidence="some words"),
        verdict("invented", point=1, support="unsupported", evidence=""),
        verdict("misplaced", point=1, support="unsupported", other=IPC, evidence=""),
        verdict("bare", point=2, support="unsupported", evidence=""),
        verdict("bare but called supported", point=2, evidence=""),
        verdict("bare, though", point=2, support="partial", other=IPC, evidence=""),
        verdict("from a site", point=3, support="unsupported", evidence=""),
    )
    result.modes["plain"].outcomes = []
    report = render_report(result)
    table = report.split("## Claims not fully supported by their Marker")[1]
    assert [l for l in table.splitlines() if l.startswith("| CRAG")] == [
        f"| CRAG | en-liberty | half \\| true | {ART} | partial | some words |",
        f"| CRAG | en-liberty | invented | {ART} | unsupported | - |",
        f"| CRAG | en-liberty | misplaced | {ART} | unsupported; wrong Marker: {IPC} states it | - |",
        "| CRAG | en-liberty | bare | none | no source | - |",
        "| CRAG | en-liberty | bare but called supported | none | no source | - |",
        f"| CRAG | en-liberty | bare, though | none | no source; {IPC} states it | - |",
    ]


def test_a_case_with_unsupported_claims_says_how_many(tmp_path):
    result = judged_points(
        tmp_path,
        verdict("a", point=1, support="unsupported"),
        verdict("b", point=1, support="unsupported", other=IPC),
        verdict("c", point=2, support="unsupported"),
        verdict("d", point=3, support="unsupported"),
    )
    assert _case_line(result, "en-liberty").count("2 unsupported") == 1


def _case_line(result, case_id):
    result.modes["plain"].outcomes = [
        o.model_copy(update={"claims": None, "blocked": False})
        for o in result.modes["plain"].outcomes
    ]
    report = render_report(result).split("## Per case")[1]
    return next(l for l in report.splitlines() if l.startswith(f"| {case_id} |"))


def test_a_blocked_answer_is_counted_and_named_per_case(tmp_path):
    result = run(tmp_path)
    crag = result.modes["crag"]
    assert [o.case_id for o in crag.outcomes if o.blocked] == ["en-miss"]
    # Of the three generated answers: the refused case had none to block.
    assert crag.blocked_rate == 1 / 3
    assert _case_line(result, "en-miss").count("blocked") == 1
    assert "blocked" not in _case_line(result, "en-liberty")


def test_an_answer_rewritten_for_a_source_not_shown_is_counted_apart(tmp_path):
    class UnshownSource(EvalLLM):
        """Names a web source it was not shown in every answer about liberty."""

        def generate(self, query, provisions, sources=(), language="en", history=()):
            gen = super().generate(query, provisions, sources, language)
            if query == CASES[0].query:
                gen.points[0].web_sources = [9]
            return gen

    corpus = Corpus(tmp_path / "chroma", FakeEmbedder())
    corpus.add([ART_21, IPC_302])
    crag = run_evaluation(
        CASES,
        corpus=corpus,
        llm=UnshownSource(),
        fallback=StubFallback(),
        judge=ReferenceJudge(),
    ).modes["crag"]
    assert {o.case_id: o.unshown_recheck for o in crag.outcomes} == {
        "en-liberty": True,
        "en-miss": False,
        "oos-sue": None,
        "poor-obscure": False,
    }
    assert crag.unshown_recheck_rate == 1 / 3
    assert crag.hallucinated_before_block_rate == 0.5  # en-miss alone, as before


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
    assert crag.marker_support_rate is None
