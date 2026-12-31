"""Recorded fixes to a source's section records (the IPC from Indian Kanoon needs a few)."""

import pytest

from legallens.law.ingestion.record_patches import apply_record_patches

RECORDS = [
    {
        "section": "331",
        "chapter": "Chapter XVI",
        "title": "T331.",
        "text": "Whoever shall he punished.",
    },
    {
        "section": "332",
        "chapter": "Chapter XVI",
        "title": "T332.",
        "text": "Under 21 Regulation VII.",
    },
    {"section": "334", "chapter": "Chapter XVI", "title": "T334.", "text": "Hurt."},
]


def spec(**kw):
    return {"replacements": [], "insertions": [], **kw}


def test_a_replacement_is_applied_once_to_the_named_section():
    out = apply_record_patches(
        RECORDS,
        spec(
            replacements=[
                {
                    "section": "331",
                    "find": "shall he punished",
                    "replace": "shall be punished",
                }
            ]
        ),
    )
    assert out[0]["text"] == "Whoever shall be punished."
    assert RECORDS[0]["text"] == "Whoever shall he punished."  # the input is untouched


def test_a_replacement_matches_across_a_line_break():
    recs = [
        {
            "section": "1",
            "chapter": "",
            "title": "",
            "text": "Whoever shall\nhe punished.",
        }
    ]
    out = apply_record_patches(
        recs,
        spec(
            replacements=[
                {
                    "section": "1",
                    "find": "shall he punished",
                    "replace": "shall be punished",
                }
            ]
        ),
    )
    assert out[0]["text"] == "Whoever shall be punished."


def test_a_replacement_that_matches_nothing_or_twice_is_an_error():
    with pytest.raises(ValueError, match="331"):
        apply_record_patches(
            RECORDS,
            spec(replacements=[{"section": "331", "find": "absent", "replace": "x"}]),
        )
    with pytest.raises(ValueError, match="2 times"):
        apply_record_patches(
            [{"section": "1", "chapter": "", "title": "", "text": "a b a"}],
            spec(replacements=[{"section": "1", "find": "a", "replace": "x"}]),
        )


def test_a_replacement_for_a_missing_section_is_an_error():
    with pytest.raises(ValueError, match="999"):
        apply_record_patches(
            RECORDS,
            spec(replacements=[{"section": "999", "find": "a", "replace": "b"}]),
        )


def test_a_missing_section_is_inserted_in_order():
    ins = {
        "section": "333",
        "after": "332",
        "chapter": "Chapter XVI",
        "title": "T333.",
        "text": "Hurt to a servant.",
    }
    out = apply_record_patches(RECORDS, spec(insertions=[ins]))
    assert [r["section"] for r in out] == ["331", "332", "333", "334"]
    assert out[2] == {
        "section": "333",
        "chapter": "Chapter XVI",
        "title": "T333.",
        "text": "Hurt to a servant.",
    }


def test_inserting_a_section_that_exists_is_an_error():
    ins = {"section": "332", "after": "331", "chapter": "", "title": "", "text": "x"}
    with pytest.raises(ValueError, match="332"):
        apply_record_patches(RECORDS, spec(insertions=[ins]))


def test_text_is_filled_in_only_where_the_source_has_none():
    recs = [
        {
            "section": "58",
            "chapter": "",
            "title": "",
            "text": "[Offenders.] Rep. by Act 26.",
        },
        {"section": "59", "chapter": "", "title": "Transportation.", "text": ""},
    ]
    out = apply_record_patches(
        recs, spec(texts=[{"section": "59", "text": "Rep. by Act 26."}])
    )
    assert out[1]["text"] == "Rep. by Act 26."
    with pytest.raises(ValueError, match="58"):
        apply_record_patches(recs, spec(texts=[{"section": "58", "text": "other"}]))


def rec(section, text):
    return {"section": section, "chapter": "", "title": "", "text": text}


def test_an_ending_is_removed_only_from_the_end():
    recs = [rec("23", "Void agreements are listed.\nVoid agreements")]
    out = apply_record_patches(
        recs, spec(endings=[{"section": "23", "text": "Void agreements"}])
    )
    assert out[0]["text"] == "Void agreements are listed."


def test_an_ending_matches_across_a_line_break():
    out = apply_record_patches(
        [rec("23", "Listed.\nVoid\nagreements\n")],
        spec(endings=[{"section": "23", "text": "Void agreements"}]),
    )
    assert out[0]["text"] == "Listed."


@pytest.mark.parametrize("text", ["Void agreements are listed.", "Void agreements"])
def test_an_ending_that_does_not_fit_is_an_error(text):
    with pytest.raises(ValueError, match="23"):
        apply_record_patches(
            [rec("23", text)],
            spec(endings=[{"section": "23", "text": "Void agreements"}]),
        )


def test_an_ending_for_a_missing_section_is_an_error():
    with pytest.raises(ValueError, match="999"):
        apply_record_patches(RECORDS, spec(endings=[{"section": "999", "text": "x"}]))


def test_an_ending_may_not_cut_inside_a_word():
    with pytest.raises(ValueError, match="23"):
        apply_record_patches(
            [rec("23", "Listed disagreements")],
            spec(endings=[{"section": "23", "text": "agreements"}]),
        )


def test_an_ending_may_follow_punctuation_with_no_space():
    out = apply_record_patches(
        [rec("95", "Such harm.Of Defence")],
        spec(endings=[{"section": "95", "text": "Of Defence"}]),
    )
    assert out[0]["text"] == "Such harm."


@pytest.mark.parametrize(
    "patches",
    [
        {"replacements": [{"section": "331", "find": "absent", "replace": "x"}]},
        {"replacements": [{"section": "999", "find": "a", "replace": "x"}]},
        {"texts": [{"section": "331", "text": "x"}]},
        {"insertions": [{"section": "332", "after": "331"}]},
        {"insertions": [{"section": "333", "after": "999"}]},
        {"endings": [{"section": "331", "text": "absent"}]},
    ],
)
def test_an_error_names_the_act_and_the_section(patches):
    number = next(iter(patches.values()))[0]["section"]
    with pytest.raises(ValueError, match=rf"(?s)bsa.*{number}"):
        apply_record_patches(RECORDS, patches, "bsa")


def test_a_misspelt_list_is_an_error():
    with pytest.raises(ValueError, match="(?s)bsa.*ending'"):
        apply_record_patches(RECORDS, {"source": "x", "ending": []}, "bsa")
