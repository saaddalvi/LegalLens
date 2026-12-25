import pytest

from legallens.law.refs import (
    ACT_ALIASES,
    find_references,
    provision_name,
    split_refs,
)

IPC = "Indian Penal Code"
BNS = "Bharatiya Nyaya Sanhita"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("What is IPC 302?", [(IPC, "302")]),
        ("IPC section 376", [(IPC, "376")]),
        ("section 420 of the IPC", [(IPC, "420")]),
        ("Section 498A IPC", [(IPC, "498A")]),
        ("IPC sections 302", [(IPC, "302")]),
        ("IPC 100 BNS 101", [(IPC, "100"), (BNS, "101")]),
        ("in 2023 BNS 103", [(BNS, "103")]),
        ("what is the punishment for murder", []),
        ("Article 21 of the Constitution", [("Constitution of India", "21")]),
    ],
)
def test_find_references(query, expected):
    assert find_references(query) == expected


def test_a_provision_is_named_as_the_app_writes_it():
    assert (
        provision_name("Constitution of India", "21A")
        == "Constitution of India, Article 21A"
    )
    assert provision_name(BNS, "103") == "Bharatiya Nyaya Sanhita, Section 103"


def test_split_refs_round_trips_multiple_references():
    assert split_refs(f"{BNS} 103; {BNS} 64") == [(BNS, "103"), (BNS, "64")]
    assert split_refs(None) == []


@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "section 106 of the Transfer of Property Act",
            [("Transfer of Property Act", "106")],
        ),
        ("section 27 of the Indian Contract Act", [("Indian Contract Act", "27")]),
        ("Contract Act section 74", [("Indian Contract Act", "74")]),
        ("section 11 of the Model Tenancy Act", [("Model Tenancy Act", "11")]),
        ("Consumer Protection Act section 35", [("Consumer Protection Act", "35")]),
        ("section 17 of the Code on Wages", [("Code on Wages", "17")]),
        (
            "section 25 of the OSH Code",
            [("Occupational Safety, Health and Working Conditions Code", "25")],
        ),
    ],
)
def test_find_references_to_everyday_acts(query, expected):
    assert find_references(query) == expected


@pytest.mark.parametrize(
    ("query", "number"),
    [
        ("What does Article 21 of the Constitution of India say?", "21"),
        ("Article 21", "21"),
        ("Art. 21", "21"),
        ("Article 19(1)(a) of the Constitution", "19"),
        ("Article 21 of India's Constitution", "21"),
        ("Constitution 21", "21"),
        ("अनुच्छेद 21 क्या है", "21"),
    ],
)
def test_find_references_to_articles(query, number):
    assert find_references(query) == [("Constitution of India", number)]


@pytest.mark.parametrize(
    "query",
    [
        "Article 137 of the Limitation Act",
        "Article 65 Limitation Act",
        "Article 14 of the GDPR",
        "Article 5 of my rent agreement",
        "Part 5",
        "Under the BNS, 47 people",
    ],
)
def test_an_article_of_something_else_is_not_the_constitutions(query):
    assert find_references(query) == []


def test_an_article_bound_to_an_act_is_that_acts_only():
    assert find_references("IPC article 302") == [(IPC, "302")]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("section 302 IPC, section 103 BNS", [(IPC, "302"), (BNS, "103")]),
        (
            "Section 302 IPC, Article 21",
            [(IPC, "302"), ("Constitution of India", "21")],
        ),
        ("Under the Constitution, section 377 IPC", [(IPC, "377")]),
        ("Section 302 IPC 376", [(IPC, "302"), (IPC, "376")]),
        ("BNS, section 103", [(BNS, "103")]),
    ],
)
def test_the_comma_of_a_list_does_not_tie_an_act_to_the_next_number(query, expected):
    assert find_references(query) == expected


@pytest.mark.parametrize("act", ACT_ALIASES)
def test_a_name_the_app_writes_is_read_back(act):
    assert find_references(provision_name(act, "21")) == [(act, "21")]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Section 376(2) IPC, Section 64(2) BNS", []),
        ("Section 302(1) of the IPC, section 103(1) BNS", []),
        ("sections 498A and 406 IPC, section 4 Dowry Prohibition Act", []),
        ("FIR under sections 302, 34 IPC, section 25 Arms Act", []),
        ("offences under the IPC, section 66 of the IT Act", []),
        (
            "Article 19(2) of the Constitution, section 69A of the IT Act",
            [("Constitution of India", "19")],
        ),
        ("in 2023 BNS, section 103", [(BNS, "103")]),  # a year, not a Section
    ],
)
def test_a_charge_list_does_not_lend_an_act_to_the_next_section(query, expected):
    assert find_references(query) == expected


@pytest.mark.parametrize(
    ("query", "number"),
    [
        ("What is Article 300-A?", "300A"),
        ("Article 21-A of the Constitution", "21A"),
        ("Constitution of India Article 243-ZG", "243ZG"),
        ("अनुच्छेद 51-A", "51A"),
        ("Articles 14-18", "14"),
    ],
)
def test_an_articles_letter_may_follow_a_hyphen(query, number):
    assert find_references(query) == [("Constitution of India", number)]
