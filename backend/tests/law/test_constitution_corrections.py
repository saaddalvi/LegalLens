"""The recorded corrections to the Constitution, on the real dataset."""

from pathlib import Path

import pytest

from legallens.law.ingestion import parse_constitution
from legallens.law.ingestion.notes import apply_notes, load_notes
from legallens.law.ingestion.sources import fetch_constitution, load_patches

BACKEND = Path(__file__).resolve().parents[2]
DATASET = BACKEND / "data" / "raw" / "constitution_of_india.json"

pytestmark = pytest.mark.skipif(
    not DATASET.exists(), reason="the dataset is not in backend/data/raw"
)
CENSUS_FIGURES = (
    "latest published census figures available on the date of the commencement of the"
    " Constitution (One Hundred and Seventh Amendment) Act, 2026"
)


@pytest.fixture(scope="module")
def articles():
    patches = load_patches(BACKEND / "sources" / "constitution_patches.json")
    return {
        p.number: p for p in parse_constitution(fetch_constitution(DATASET), patches)
    }


def words(article) -> str:
    return " ".join(article.text.split())


def test_every_official_article_is_there(articles):
    assert len(articles) == 502


@pytest.mark.parametrize(
    "number, expected",
    [
        ("19", "to form associations or unions or co-operative societies;"),
        ("19", "in any part of the territory of India; and (g) to practise"),
        (
            "35",
            (
                "offences under this Part, and Parliament shall, as soon as may be after the"
                " commencement of this Constitution, make laws for prescribing punishment for"
                " the acts referred to in sub-clause (ii); (b) any law in force"
            ),
        ),
        ("64", "ex officio Chairman of the Council of the States and"),
        ("81", "Subject to the provisions of article 331, the House"),
        ("82", "seats in the House of the People to the States as readjusted"),
        ("142", "any decree so passed or order so made"),
        ("159", "I, A. B., do swear in the name of God / solemnly affirm that I"),
        ("168", "Maharashtra, Karnataka, Tamil Nadu, Telangana and Uttar Pradesh, two"),
        (
            "239AA",
            "by law made by Parliament. (ba) Seats shall be reserved for women in",
        ),
        (
            "239AA",
            "Delhi. (bb) As nearly as may be, one-third of the seats reserved for",
        ),
        ("239AA", "women. (bc) As nearly as may be, one-third of the total number"),
        ("239AA", "(including the number of seats reserved for women belonging to the"),
        (
            "239AA",
            "Parliament may by law determine. (c) The provisions of articles 324",
        ),
        ("240", "(c) Dadra and Nagar Haveli and Daman and Diu; (e) Puducherry;"),
        ("243ZL", "the Banking Regulation Act, 1949 (10 of 1949) shall also apply"),
        ("248", "(1) Subject to article 246A, Parliament has exclusive power"),
        ("249", "goods and services tax provided under article 246A or any matter"),
        ("250", "goods and services tax provided under article 246A or any of the"),
        ("269", "consignment of goods except as provided in article 269A shall be"),
        ("270", "referred to in articles 268, 269 and 269A, respectively, surcharge"),
        ("270", "(1A) The tax collected by the Union under clause (1) of article 246A"),
        ("270", "(1B) The tax levied and collected by the Union under clause (2)"),
        ("271", "articles except the goods and services tax under article 246A, by a"),
        ("366", "(12A) “goods and services tax” means any tax on supply of goods, or"),
        ("366", "(26A) “Services” means anything other than goods;"),
        ("366", "(26B) “State” with reference to articles 246A, 268, 269, 269A and"),
        ("366", "(26C) “socially and educationally backward classes” means such"),
        ("368", "article 73, article 162, article 241 or article 279A; or (b) Chapter"),
        ("371D", "State of Andhra Pradesh or the State of Telangana, provide, having"),
        ("371D", "regard to the requirement of each State, for equitable"),
        ("371D", "different parts of such State, in the matter"),
        ("371D", "made for various parts of the States. (2) An order"),
        ("371D", "for the State of Andhra Pradesh and for the State of Telangana to"),
        ("330A", "(1) Seats shall be reserved for women in the House of the People."),
        ("330A", "(3) As nearly as may be, one-third (including the number of seats"),
        ("332A", "women in the Legislative Assembly of every State. (2)"),
        (
            "332A",
            "in the Legislative Assembly of every State shall be reserved for women.",
        ),
        ("370", "All provisions of this Constitution, as amended from time to time,"),
    ],
)
def test_the_constitution_has_the_official_words(articles, number, expected):
    assert expected in words(articles[number])


def test_article_370_no_longer_has_its_old_clauses(articles):
    text = words(articles["370"])
    assert text.startswith("All provisions") and text.endswith("363 or otherwise.")
    assert "article 238" not in text
    assert "Constituent Assembly" not in text


@pytest.mark.parametrize(
    "number, expected",
    [
        (
            "54",
            (
                "“State” includes the Union territory of Jammu and Kashmir, the National"
                " Capital Territory of Delhi and the Union territory of Puducherry."
            ),
        ),
        (
            "55",
            (
                "published shall, until the year 2051, be construed as a reference to the"
                " 1971 census."
            ),
        ),
        ("81", "not more than eight hundred and fifteen members chosen by"),
        ("81", "not more than thirty-five members to represent"),
        ("81", "published shall, until the year 2051, be construed,—"),
        ("81", "that clause, as a reference to the 1971 census; and"),
        ("81", f"clause (2) as a reference to the {CENSUS_FIGURES}."),
        ("82", "Provided also that until the year 2051, it shall not be necessary"),
        ("82", "to the States as readjusted in accordance with article 334A; and (ii)"),
        ("82", f"may be readjusted on the basis of the {CENSUS_FIGURES}, under this"),
        ("170", "not more than six hundred and fifty, and not less than sixty"),
        (
            "170",
            (
                "until the year 2051, be construed as a reference to the"
                f" {CENSUS_FIGURES}. (3) Upon"
            ),
        ),
        ("170", "Provided also that until the year 2051, it shall not be necessary"),
        ("170", "each State as readjusted in accordance with article 334A; and (ii)"),
        ("170", f"may be readjusted on the basis of the {CENSUS_FIGURES}, under this"),
        (
            "330",
            (
                "until the year 2051, be construed as a reference to the"
                f" {CENSUS_FIGURES}."
            ),
        ),
        (
            "332",
            (
                "clause (3), until the readjustment, under article 170, takes effect after"
                " the year 2051, of the number of seats in the Legislative Assemblies"
            ),
        ),
        (
            "332",
            (
                "until the re-adjustment, under article 170, takes effect after the year"
                " 2051, of the number of seats in the Legislative Assembly of the State of"
                " Tripura"
            ),
        ),
        (
            "334A",
            "shall take effect after the first delimitation exercise undertaken upon",
        ),
        (
            "334A",
            "commencement of the Constitution (One Hundred and Seventh Amendment)",
        ),
        ("334A", "an increase of fifty per cent. in— (a) the number of seats"),
        ("334A", "(2) The reservation of seats for women"),
        ("334A", "(3) The reservation of seats for women"),
        ("334A", "(4) Nothing in this article shall affect"),
    ],
)
def test_the_107th_amendment_is_applied(articles, number, expected):
    assert expected in words(articles[number])


def test_no_article_still_waits_for_the_census_after_2026(articles):
    waiting = [n for n, a in articles.items() if "after the year 2026" in words(a)]
    assert waiting == []


def test_the_womens_seats_articles_say_they_have_no_effect_yet(articles):
    notes = [n for n in load_notes() if n["act"] == "Constitution of India"]
    noted = {
        p.number: p.note for p in apply_notes([*articles.values()], notes) if p.note
    }
    assert set(noted) == {"239AA", "330A", "332A"}
    for note in noted.values():
        assert "since 16 April 2026" in note
        assert "no seat is reserved" in note
        assert "Under Article 334A" in note
