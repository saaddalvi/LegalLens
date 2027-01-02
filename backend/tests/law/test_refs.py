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
        (
            "sections 498A and 406 IPC, section 4 Dowry Prohibition Act",
            [("Dowry Prohibition Act", "4")],
        ),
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


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("भारतीय न्याय संहिता की धारा 103 क्या है?", [(BNS, "103")]),
        ("भारतीय न्याय संहिता धारा 103", [(BNS, "103")]),
        ("भारतीय न्याय संहिता, धारा 103", [(BNS, "103")]),
        ("धारा 103 भारतीय न्याय संहिता", [(BNS, "103")]),
        ("बीएनएस 103", [(BNS, "103")]),
        (
            "बीएनएसएस की धारा 47",
            [("Bharatiya Nagarik Suraksha Sanhita", "47")],
        ),
        ("भारतीय दंड संहिता की धारा 498A", [(IPC, "498A")]),
        ("भारतीय दण्ड संहिता की धारा 302", [(IPC, "302")]),
        ("दंड प्रक्रिया संहिता की धारा 154", [("Code of Criminal Procedure", "154")]),
        ("संविधान के अनुच्छेद 21 में", [("Constitution of India", "21")]),
        ("सम्पत्ति अन्तरण अधिनियम की धारा 106", [("Transfer of Property Act", "106")]),
        ("कोड ऑन वेजेज की धारा 17", [("Code on Wages", "17")]),
        (
            "भारतीय दंड संहिता की धारा 302 और भारतीय न्याय संहिता की धारा 103",
            [(IPC, "302"), (BNS, "103")],
        ),
    ],
)
def test_find_references_to_acts_by_their_hindi_names(query, expected):
    assert find_references(query) == expected


@pytest.mark.parametrize("query", ["IPC की धारा 302", "IPC के धारा 302"])
def test_a_hindi_particle_may_stand_between_the_act_and_the_section(query):
    assert find_references(query) == [(IPC, "302")]


def test_a_hindi_particle_alone_does_not_make_a_number_a_section():
    assert find_references("BNS के 47 लोग") == []


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (
            "भारतीय साक्ष्य अधिनियम की धारा 63",
            [("Bharatiya Sakshya Adhiniyam", "63")],
        ),
        ("भारतीय साक्ष्य अधिनियम, 1872 की धारा 65B", [("Indian Evidence Act", "65B")]),
        ("भारतीय साक्ष्य अधिनियम 1872 की धारा 65B", [("Indian Evidence Act", "65B")]),
    ],
)
def test_the_two_evidence_acts_share_a_hindi_name_and_the_year_tells_them_apart(
    query, expected
):
    assert find_references(query) == expected


def test_every_act_has_a_hindi_name():
    without = [
        act
        for act, aliases in ACT_ALIASES.items()
        if not any("\u0900" <= ch <= "\u097f" for alias in aliases for ch in alias)
    ]
    assert without == []


def test_no_alias_belongs_to_two_acts():
    aliases = [alias for names in ACT_ALIASES.values() for alias in names]
    assert len(aliases) == len(set(aliases))


@pytest.mark.parametrize(
    "query",
    [
        "भारतीय दंड संहिता की धारा 302 भारतीय न्याय संहिता की धारा 103",
        "IPC section 302 BNS section 103",
    ],
)
def test_a_section_already_tied_to_an_act_is_not_lent_to_the_next(query):
    assert find_references(query) == [(IPC, "302"), (BNS, "103")]


@pytest.mark.parametrize(
    "query, act, number",
    [
        ("Section 13B of the Hindu Marriage Act", "Hindu Marriage Act", "13B"),
        ("हिन्दू विवाह अधिनियम की धारा 13", "Hindu Marriage Act", "13"),
        ("हिंदू विवाह अधिनियम धारा 9", "Hindu Marriage Act", "9"),
        ("Special Marriage Act section 5", "Special Marriage Act", "5"),
        ("विशेष विवाह अधिनियम की धारा 4", "Special Marriage Act", "4"),
        ("section 12 of the Domestic Violence Act", "Protection of Women from Domestic Violence Act", "12"),
        ("section 12 of the Protection of Women from Domestic Violence Act", "Protection of Women from Domestic Violence Act", "12"),
        ("घरेलू हिंसा से महिला संरक्षण अधिनियम की धारा 18", "Protection of Women from Domestic Violence Act", "18"),
        ("Section 3 Dowry Prohibition Act", "Dowry Prohibition Act", "3"),
        ("दहेज प्रतिषेध अधिनियम की धारा 4", "Dowry Prohibition Act", "4"),
        ("Section 23 of the Senior Citizens Act", "Maintenance and Welfare of Parents and Senior Citizens Act", "23"),
        ("Section 2 of the Shariat Act", "Muslim Personal Law (Shariat) Application Act", "2"),
        ("Section 2 of the Dissolution of Muslim Marriages Act", "Dissolution of Muslim Marriages Act", "2"),
        ("Muslim Women (Protection of Rights on Divorce) Act, Section 3", "Muslim Women (Protection of Rights on Divorce) Act", "3"),
        ("Section 4 of the Muslim Women (Protection of Rights on Marriage) Act", "Muslim Women (Protection of Rights on Marriage) Act", "4"),
        ("Triple Talaq Act section 4", "Muslim Women (Protection of Rights on Marriage) Act", "4"),
    ],
)  # fmt: skip
def test_the_family_acts_are_found_by_the_names_people_use(query, act, number):
    assert find_references(query) == [(act, number)]
