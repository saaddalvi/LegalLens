import pytest
from conftest import ART_21, IPC_302, WEB, FakeEmbedder

from legallens.ask.citation_check import check_citations, check_points
from legallens.core.llm import DraftPoint, ProvisionRef
from legallens.core.models import ProvisionKey
from legallens.law.corpus import Corpus


def make_corpus(tmp_path, provisions):
    corpus = Corpus(tmp_path / "chroma", FakeEmbedder())
    corpus.add(provisions)
    return corpus


def test_citation_present_in_corpus_is_valid(tmp_path):
    corpus = make_corpus(tmp_path, [ART_21])
    result = check_citations(
        [ProvisionRef(act=ART_21.act, number=ART_21.number)], corpus=corpus
    )
    assert result.hallucinated == []
    assert len(result.valid) == 1
    assert result.valid[0].text == ART_21.text


def test_citation_absent_from_corpus_is_hallucinated(tmp_path):
    corpus = make_corpus(tmp_path, [ART_21])
    ghost = ProvisionRef(act="Indian Penal Code", number="420")
    result = check_citations([ghost], corpus=corpus)
    assert result.valid == []
    assert result.hallucinated == [ghost]


def test_repeated_hallucinated_citation_is_deduped(tmp_path):
    corpus = make_corpus(tmp_path, [ART_21])
    ghost = ProvisionRef(act="Indian Penal Code", number="420")
    result = check_citations([ghost, ghost], corpus=corpus)
    assert result.hallucinated == [ghost]


# ── Points ─────────────────────────────────────────────────────────────────

SHOWN = ProvisionRef(act=ART_21.act, number=ART_21.number)
NOT_SHOWN = ProvisionRef(act=IPC_302.act, number=IPC_302.number)
GHOST = ProvisionRef(act="Indian Penal Code", number="420")


@pytest.fixture
def check(tmp_path):
    """Checks Points against a Corpus of Art. 21 and IPC 302, of which only Art. 21 was
    shown, beside one web source."""
    corpus = make_corpus(tmp_path, [ART_21, IPC_302])

    def run(*points, provisions=(ART_21,)):
        return check_points(points, corpus=corpus, provisions=provisions, sources=[WEB])

    return run


def test_a_shown_provision_and_web_source_are_kept_on_their_own_point(check):
    result = check(
        DraftPoint(text="Law.", citations=[SHOWN]),
        DraftPoint(text="Web.", web_sources=[1]),
        DraftPoint(text="Neither."),
    )
    assert [p.text for p in result.points] == ["Law.", "Web.", "Neither."]
    key = ProvisionKey(act=ART_21.act, number=ART_21.number)
    assert [p.citations for p in result.points] == [[key], [], []]
    assert [p.web for p in result.points] == [[], [WEB.url], []]
    assert [c.text for c in result.citations] == [ART_21.text]
    assert result.hallucinated == []
    assert result.unshown is False


def test_a_source_named_twice_is_kept_once_per_point_and_once_per_answer(check):
    twice = DraftPoint(text="x", citations=[SHOWN, SHOWN], web_sources=[1, 1])
    result = check(twice, twice)
    assert [len(p.citations) for p in result.points] == [1, 1]
    assert [p.web for p in result.points] == [[WEB.url], [WEB.url]]
    assert len(result.citations) == 1


def test_citations_are_gathered_in_order_of_first_appearance(check):
    result = check(
        DraftPoint(text="x", citations=[NOT_SHOWN]),
        DraftPoint(text="y", citations=[SHOWN, NOT_SHOWN]),
        provisions=(ART_21, IPC_302),
    )
    assert [c.number for c in result.citations] == [IPC_302.number, ART_21.number]


def test_a_provision_in_the_corpus_that_was_not_shown_is_dropped(check):
    result = check(DraftPoint(text="x", citations=[NOT_SHOWN]))
    assert result.points[0].citations == []
    assert result.citations == []
    assert result.hallucinated == []
    assert result.unshown is True


def test_a_provision_not_in_the_corpus_is_hallucinated(check):
    result = check(
        DraftPoint(text="x", citations=[SHOWN, GHOST]),
        DraftPoint(text="y", citations=[GHOST]),
    )
    assert result.hallucinated == [GHOST]
    assert [len(p.citations) for p in result.points] == [1, 0]
    assert result.unshown is False


@pytest.mark.parametrize("ref", [NOT_SHOWN, GHOST], ids=["in_corpus", "not_in_corpus"])
def test_with_no_provision_shown_a_named_one_is_dropped_without_failing(check, ref):
    result = check(DraftPoint(text="x", citations=[ref]), provisions=())
    assert result.points[0].citations == []
    assert result.citations == []
    assert result.hallucinated == []
    assert result.unshown is False


@pytest.mark.parametrize("source_id", [0, -1, 2])
def test_a_web_source_id_that_was_not_listed_is_unshown(check, source_id):
    result = check(DraftPoint(text="x", web_sources=[source_id]))
    assert result.points[0].web == []
    assert result.unshown is True
