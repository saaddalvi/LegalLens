"""The recorded corrections to the Constitution, on the real dataset."""

import re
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
        (
            "231",
            (
                "In relation to any such High Court, — (a) the reference in article 217 to"
                " the Governor of the State shall be construed as a reference to the"
                " Governors of all the States in relation to which the High Court exercises"
                " jurisdiction; (b) the reference in article 227"
            ),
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


def notes_on(articles):
    notes = [n for n in load_notes() if n["act"] == "Constitution of India"]
    return {p.number: p.note for p in apply_notes([*articles.values()], notes)}


def test_the_womens_seats_articles_say_they_have_no_effect_yet(articles):
    noted = notes_on(articles)
    for number in ("239AA", "330A", "332A"):
        assert "since 16 April 2026" in noted[number]
        assert "no seat is reserved" in noted[number]
        assert "Under Article 334A" in noted[number]


def test_168_lists_tamil_nadu_and_says_the_words_are_not_in_force(articles):
    assert "Karnataka, Tamil Nadu, Telangana" in words(articles["168"])
    assert notes_on(articles)["168"] == (
        'The words "Tamil Nadu" in clause (1)(a) are not in force: no start date was'
        " found for the 2010 Act that added them. Tamil Nadu has one House, the"
        " Legislative Assembly."
    )


@pytest.mark.parametrize(
    "number, struck, note",
    [
        (
            "31C",
            [
                "securing all or any of the principles laid down in Part IV shall",
                (
                    "article 19 and no law containing a declaration that it is for giving"
                    " effect to such policy shall be called in question in any court on the"
                    " ground that it does not give effect to such policy: Provided"
                ),
            ],
            (
                "The Supreme Court has struck down two parts of this Article. The words"
                ' "all or any of the principles laid down in Part IV" have no effect'
                ' (Minerva Mills, 1980); the words they replaced, "the principles'
                ' specified in clause (b) or clause (c) of article 39", apply. The words'
                ' from "and no law containing a declaration" to "does not give effect to'
                ' such policy" have no effect either (Kesavananda Bharati, 1973).'
            ),
        ),
        (
            "368",
            ["(4) No amendment of this", "(5) For the removal of doubts"],
            (
                "Clauses (4) and (5) have no effect: the Supreme Court declared the"
                " section that added them invalid (Minerva Mills, 1980)."
            ),
        ),
        (
            "371D",
            ["(5) The Order of the Administrative Tribunal", "Provided that the State"],
            (
                "Clause (5), with its proviso, has no effect: the Supreme Court declared"
                " it unconstitutional (P. Sambamurthy v. State of Andhra Pradesh, 1986)."
            ),
        ),
    ],
)
def test_words_a_court_struck_down_stay_and_a_note_says_so(
    articles, number, struck, note
):
    text = words(articles[number])
    assert [part for part in struck if part not in text] == []
    assert notes_on(articles)[number] == note


CO_OPERATIVES = (
    "This Part (IXB) applies only to multi-State co-operative societies. In 2021 the"
    " Supreme Court held that it has no effect for other co-operative societies, in a"
    " State or a Union territory (Union of India v. Rajendra N. Shah)."
)


def tribunals(clause):
    return (
        f"Clause {clause} has no effect as far as it shuts out the High Courts under"
        " Articles 226 and 227 and the Supreme Court under Article 32: the Supreme Court"
        " declared it unconstitutional to that extent (L. Chandra Kumar, 1997)."
    )


@pytest.mark.parametrize(
    "number, limited, note",
    [
        (
            "124",
            "of not more than seven other Judges",
            (
                "In clause (1), the largest number of other Judges is now thirty-seven, not"
                " seven, by the Supreme Court (Number of Judges) Act, 1956, as amended by"
                " Act 14 of 2026, in force from 16 May 2026."
            ),
        ),
        ("323A", "(d) exclude the jurisdiction of all courts", tribunals("(2)(d)")),
        ("323B", "(d) exclude the jurisdiction of all courts", tribunals("(3)(d)")),
    ],
)
def test_words_that_are_limited_stay_and_a_note_says_so(
    articles, number, limited, note
):
    assert limited in words(articles[number])
    assert notes_on(articles)[number] == note


def test_every_article_on_co_operative_societies_says_which_it_applies_to(articles):
    noted = notes_on(articles)
    part = [n for n, a in articles.items() if a.chapter == "Part IXB"]
    assert part == [f"243Z{c}" for c in "HIJKLMNOPQRST"]
    assert {noted[n] for n in part} == {CO_OPERATIVES}


def test_no_article_keeps_a_footnote_mark(articles):
    marked = [n for n, a in articles.items() if re.search(r"\b\d{1,2} ?\[", a.text)]
    unpaired = [
        n for n, a in articles.items() if a.text.count("[") != a.text.count("]")
    ]
    assert (marked, unpaired) == ([], [])


@pytest.mark.parametrize(
    "number, gone, present",
    [
        # footnote marks
        ("19", "1 [sub-clauses", "Nothing in sub-clauses (d) and (e) of the"),
        ("31A", "[article 14", "conferred by article 14 or article 19: Provided"),
        ("31A", "[raiyat", "tenure-holder, raiyat, under-raiyat or other"),
        (
            "31C",
            "4 [all",
            "securing all or any of the principles laid down in Part IV shall",
        ),
        ("55", "1 [2026]", "until the year 2051"),
        ("81", "4 [five", "eight hundred and fifteen members chosen"),
        ("81", "5 [twenty", "thirty-five members to represent"),
        ("164", "1 [Chh", "States of Chhattisgarh, Jharkhand, Madhya Pradesh"),
        ("172", "1 [five", "said period of five years shall operate"),
        ("276", "1 [two", "exceed two thousand and five hundred rupees per annum"),
        ("304", "1 [or", "other States or the Union territories any tax"),
        ("330", "2 [or", "allotted to that State or Union territory in the House"),
        ("341", "2 [may", "(1) The President may with respect to any State"),
        ("341", "3 [or", "any State or Union territory, and where"),
        ("341", "2[or", "in relation to that State or Union territory, as the"),
        ("371B", "2 [Part", "specified in Part I of the table"),
        ("101", "or 5", "article 102, or (b) resigns"),
        ("190", "rules1", "specified in rules made by"),
        ("217", "High Court 3", "an advocate of a High Court or of two or more"),
        ("342", "State 4", "where it is a State, after consultation"),
        ("342", "notification6", "by public notification, specify"),
        ("372", "order1", "the President may by order make such"),
        # amendment brackets
        (
            "49",
            "[under",
            "declared by or under law made by Parliament to be of national",
        ),
        ("326", "[eighteen", "not less than eighteen years of age on such date"),
        # half of a bracket pair
        ("16", "Union territory]", "State or Union territory prior to such"),
        ("16", "class]", "to any class or classes of posts"),
        ("19", "India,]", "integrity of India, the security of the State"),
        ("19", "or]", "of India or public order or morality"),
        ("80", "States]", "(1) The Council of States shall consist of"),
        ("80", "territories]", "Union territories shall be in accordance"),
        ("102", "clause]", "purposes of this clause a person"),
        ("128", "Court]", "Judge of the Supreme Court to sit and act"),
        ("134", "134A]", "under article 134A that the case"),
        ("145", "number]", "The minimum number of Judges who"),
        ("158", "determine.]", "may by order determine. (4)"),
        ("240", "law]which", "any other law, which is for the time"),
        ("246A", "]", "Goods and Services Tax Council."),
        ("269", "goods]", "consignment of, goods takes place"),
        ("368", "thereupon]", "thereupon the Constitution shall stand"),
        ("371", "Gujarat]", "Maharashtra or Gujarat, provide"),
        ("394A", "]", "authoritative text thereof in the Hindi language."),
        # repeated words
        (
            "101",
            "vacant: his seat",
            "as the case may be, his seat shall thereupon become vacant: Provided",
        ),
        ("170", "published published", "have been published shall, until"),
        ("148", "the persons serving", "in respect of persons serving in that office"),
        (
            "243ZK",
            "expiry of the term of the office",
            "expiry of the office of members",
        ),
        # typing errors and single words
        ("243ZJ", "coterminous", "shall be conterminous with the term of the board"),
        ("243ZP", "(1) Every", "Every co-operative society shall file returns, within"),
        ("372", "brining", "purpose of bringing the provisions"),
        ("372", "contiue", "aforesaid, continue to have"),
        (
            "338B",
            "it any",
            "relating to the State and the reasons for the non-acceptance, if any",
        ),
        ("338A", "President by rule", "as the President may by rule determine. (3)"),
        (
            "338A",
            "relating to the Union and the reasons for the non-acceptance, if any, of any of",
            "relating to the Union and the reasons for the non-acceptance, if any, of any such",
        ),
        ("243ZL", "under supersession", "superseded or kept under suspension for"),
        ("243ZO", "such members", "business with such member. (2)"),
        ("243ZO", "members of the management", "of members in the management of"),
        # new names
        ("31A", "Kerala,", "the States of Tamil Nadu and Keralam, any janmam right;"),
        ("164", "Orissa", "Madhya Pradesh and Odisha"),
        ("273", "Orissa", "Assam, Bihar, Odisha and West Bengal"),
        (
            "290A",
            "Kerala ",
            "Fund of the State of Keralam every year to the Travancore",
        ),
    ],
)
def test_a_wrong_word_is_gone_and_the_right_one_is_there(
    articles, number, gone, present
):
    text = words(articles[number])
    assert gone not in text
    assert present in text


@pytest.mark.parametrize(
    "number, kept",
    [
        ("368", "[whether before or after the commencement of section 55 of the"),
        ("371D", "powers and authority [including any jurisdiction, power and"),
        (
            "338A",
            "relating to the State and the reasons for the non-acceptance, if any, of any of",
        ),
        # the edition prints a typing error in each of these; ours is kept; see the
        # file's notes
        ("221", "nor his rights in respect of leave of absence"),
        ("335", "reservation in matters of promotion"),
        ("361B", "or the Government of a State and the salary"),
    ],
)
def test_words_that_were_right_are_kept(articles, number, kept):
    assert kept in words(articles[number])
