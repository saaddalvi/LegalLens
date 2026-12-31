"""What retrieval puts first, on a real Corpus."""

from conftest import ART_21

from legallens.ask.retrieval import retrieve
from legallens.core.models import Provision


def test_the_apps_own_link_to_an_article_finds_it_by_name(make_corpus):
    """Seventeen Provisions that repeat the question's words would otherwise crowd it out."""
    crowd = [
        Provision(
            act="Code on Wages",
            chapter="I",
            number=str(n),
            status="in_force",
            text=f"what does article of the constitution of india say {n}",
        )
        for n in range(1, 18)
    ]
    found = retrieve(
        "What does Article 21 of the Constitution of India say?",
        make_corpus([ART_21, *crowd]),
    )
    assert (found[0].act, found[0].number) == ("Constitution of India", "21")
