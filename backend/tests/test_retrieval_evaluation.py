"""The retrieval evaluation: where the app's retrieval ranks each golden case's expected
Provisions, against a real Corpus whose ranking the tests control."""

import json
from argparse import Namespace
from datetime import date

import pytest
from pytest import approx

from legallens.evaluate import run_retrieval
from legallens.evaluation import GoldenCase
from legallens.evaluation_report import write_report
from legallens.llm import ProvisionRef
from legallens.models import Provision
from legallens.retrieval_evaluation import (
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


TWELVE = [ranked(n) for n in range(1, 13)]  # a search returns the first ten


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
        [case("some", 3, 7, 12)], corpus=make_corpus(TWELVE)
    )
    [outcome] = result.outcomes
    assert ranks(outcome) == {"Test Act 3": 3, "Test Act 7": 7, "Test Act 12": None}
    assert outcome.retrieved == 10


def test_each_metric_is_averaged_over_cases(make_corpus):
    result = run_retrieval_evaluation(
        [
            case("all", 1, 2),
            case("some", 3, 7, 12),
            case("none", 11),
            case("beyond-five", 7),
        ],
        corpus=make_corpus(TWELVE),
    )
    m = result.overall
    assert m.cases == 4
    assert m.recall_at_5 == approx((1 + 1 / 3 + 0 + 0) / 4)
    assert m.recall_at_10 == approx((1 + 2 / 3 + 0 + 1) / 4)
    assert m.recall_all == m.recall_at_10  # nothing was retrieved beyond the tenth
    assert m.hit_at_5 == 2 / 4
    assert m.hit_at_10 == 3 / 4
    assert m.mrr == approx((1 + 1 / 3 + 0 + 1 / 7) / 4)


def test_named_and_superseding_provisions_are_ranked_where_the_app_puts_them(
    make_corpus,
):
    # "Old Act 1" matches best but is superseded, so the app puts it behind the other matches
    # and then pulls in the Provision that replaced it, which no search found.
    old = ranked(0, superseded_by="New Act 5").model_copy(
        update={"act": "Old Act", "number": "1", "status": "repealed"}
    )
    new = ranked(30).model_copy(update={"act": "New Act", "number": "5"})
    named = ranked(40).model_copy(update={"act": "Indian Penal Code", "number": "302"})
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
        corpus=make_corpus([old, new, named, *TWELVE]),
    )
    [outcome] = result.outcomes
    # Named first, then ten matches with the superseded one last, then the Superseding one.
    assert ranks(outcome) == {
        "Indian Penal Code 302": 1,
        "Old Act 1": 11,
        "New Act 5": 12,
    }
    assert outcome.retrieved == 12
    assert result.overall.recall_at_10 == approx(1 / 3)
    assert result.overall.recall_all == 1


def test_a_provision_the_corpus_lacks_is_a_golden_set_error_left_out_of_every_metric(
    make_corpus,
):
    result = run_retrieval_evaluation(
        [case("found", 1), case("typo", 1, 99)], corpus=make_corpus(TWELVE)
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
        corpus=make_corpus(TWELVE),
    )
    assert [o.case_id for o in result.outcomes] == ["measured"]
    assert result.not_measured == 3


def test_figures_are_broken_down_by_category(make_corpus):
    result = run_retrieval_evaluation(
        [
            case("en-found", 1),
            case("en-lost", 11),
            case("hi-found", 7, category="hindi"),
        ],
        corpus=make_corpus(TWELVE),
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
        make_corpus(TWELVE),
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
        make_corpus(TWELVE),
        [case("some", 3, 7, 12), case("hi-found", 1, category="hindi")],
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
        "10",
        "Test Act 3: 3; Test Act 7: 7; Test Act 12: not retrieved",
    ]


def test_a_run_with_nothing_to_measure_says_so_instead_of_scoring_zero(make_corpus):
    report = report_of(make_corpus(TWELVE), [case("poor", category="poor_retrieval")])
    assert row(report, "Overall") == ["Overall", "0"] + ["n/a"] * 6
    assert "Categories: none." in report


def test_a_retrieval_run_replaces_only_its_own_section(tmp_path, make_corpus):
    corpus = make_corpus(TWELVE)
    path = tmp_path / "report.md"
    ask = "# LegalLens evaluation\n\nask results\n"
    contract = "## Contract evaluation\n\nkept\n<!-- end contract evaluation -->\n"
    write_report(path, ask)
    write_report(path, contract)
    write_report(path, report_of(corpus, [case("first-run", 1)]))
    write_report(path, report_of(corpus, [case("second-run", 1)]))
    text = path.read_text()
    assert text.startswith(f"{ask}\n{contract}\n## Retrieval evaluation\n")
    assert "second-run" in text and "first-run" not in text
    assert text.count("## Retrieval evaluation") == 1
    # And the later /ask and Contract runs leave it as it is.
    section = text[text.index("## Retrieval evaluation") :]
    write_report(path, ask.replace("ask", "newer ask"))
    write_report(path, contract.replace("kept", "newer"))
    assert path.read_text().endswith(section)


@pytest.mark.parametrize("category", ["poor_retrieval", "no-such-category"])
def test_the_command_leaves_the_report_alone_when_it_has_nothing_to_measure(
    tmp_path, make_corpus, category, capsys
):
    golden = tmp_path / "golden.json"
    golden.write_text(
        json.dumps(
            [
                case("measurable", 1).model_dump(),
                case("poor", category="poor_retrieval").model_dump(),
            ]
        )
    )
    report = tmp_path / "report.md"
    report.write_text("earlier results\n")
    args = Namespace(golden=golden, report=report, category=[category])
    assert run_retrieval(args, make_corpus(TWELVE)) == 1
    assert report.read_text() == "earlier results\n"
    assert "No case to measure" in capsys.readouterr().err
