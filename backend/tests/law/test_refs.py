import pytest

from legallens.law.refs import find_references, provision_name, split_refs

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
        ("Article 21 of the Constitution", []),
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
