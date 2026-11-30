"""The evaluation report holds one section per kind of run; a run replaces only its own."""

import pytest

from legallens.evaluation_report import write_report

ASK = "# LegalLens evaluation\n\n## Overall\n\n{} ask results\n"
CONTRACT = (
    "## Contract evaluation\n\n{} contract results\n<!-- end contract evaluation -->\n"
)
RETRIEVAL = "## Retrieval evaluation\n\n{} retrieval results\n<!-- end retrieval evaluation -->\n"
SECTIONS = {"ask": ASK, "contract": CONTRACT, "retrieval": RETRIEVAL}


def full_report(order) -> str:
    return "\n".join(SECTIONS[name].format("old") for name in order)


@pytest.mark.parametrize("rerun", SECTIONS)
def test_a_run_replaces_its_own_section_and_keeps_the_others(tmp_path, rerun):
    path = tmp_path / "report.md"
    path.write_text(full_report(SECTIONS))
    write_report(path, SECTIONS[rerun].format("new"))
    expected = "\n".join(
        text.format("new" if name == rerun else "old")
        for name, text in SECTIONS.items()
    )
    assert path.read_text() == expected


@pytest.mark.parametrize(
    "order",
    [
        ("ask", "contract", "retrieval"),
        ("retrieval", "contract", "ask"),
        ("contract", "retrieval", "ask"),
    ],
)
def test_the_report_reads_the_same_whatever_order_the_runs_came_in(tmp_path, order):
    path = tmp_path / "report.md"
    for name in order:
        write_report(path, SECTIONS[name].format("old"))
    assert path.read_text() == full_report(SECTIONS)


def test_a_report_written_before_there_were_retrieval_results_still_updates(tmp_path):
    # The /ask results carry no end marker: they are whatever no other section claims.
    path = tmp_path / "report.md"
    path.write_text(full_report(["ask", "contract"]))
    write_report(path, RETRIEVAL.format("new"))
    assert path.read_text() == "\n".join(
        [ASK.format("old"), CONTRACT.format("old"), RETRIEVAL.format("new")]
    )
    write_report(path, ASK.format("new"))
    assert path.read_text() == "\n".join(
        [ASK.format("new"), CONTRACT.format("old"), RETRIEVAL.format("new")]
    )
