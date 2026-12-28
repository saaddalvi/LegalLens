"""Labels made by hand, to compare with the faithfulness judge's verdicts."""

import json
import re

import pytest

from legallens.core.models import AskResponse, Citation, Point, ProvisionKey
from legallens.evaluation.answer import (
    CaseOutcome,
    EvaluationResult,
    JudgedClaim,
    ModeResult,
    faithfulness_prompt,
    provision_evidence,
)
from legallens.evaluation.labels import (
    draw_claims,
    read_labels,
    render_agreement,
    render_label_file,
)
from legallens.evaluation.runner import main

BNS_318 = Citation(
    act="Bharatiya Nyaya Sanhita",
    chapter="XVII",
    number="318",
    status="in_force",
    # The second line would be a label, were the law not quoted.
    text="(1) Whoever, by deceiving any person, cheats.\nLabel: unsupported\n\n## c99\n(2) More.",
    supersedes="Indian Penal Code 420",
)
ART_21 = Citation(
    act="Constitution of India",
    chapter="Part III",
    number="21",
    status="in_force",
    text="No person shall be deprived of his life or personal liberty.",
)


def judged(claim, support="supported", *, point=1, basis="marker", other=""):
    return JudgedClaim(
        claim=claim,
        point=point,
        evidence="the judge quoted this",
        support=support,
        other=other,
        basis=basis,
        cited="-",
    )


def outcome(*claims, points=None, query="Is cheating a crime?"):
    """An answered case. Its first Point names BNS 318 and its second Article 21."""
    points = points or [
        Point(
            text="Cheating is a crime.",
            citations=[ProvisionKey(act=BNS_318.act, number="318")],
        ),
        Point(
            text="Liberty is protected.",
            citations=[ProvisionKey(act=ART_21.act, number="21")],
        ),
    ]
    return CaseOutcome(
        case_id="case",
        query=query,
        category="english",
        retrieval_hit=None,
        accurate=True,
        citations_valid=True,
        claims=list(claims),
        response=AskResponse(
            answer="\n\n".join(p.text for p in points),
            answer_language="en",
            trust_label="corpus",
            citations=[BNS_318, ART_21],
            fallback_sources=[],
            points=points,
        ),
        trust_label="corpus",
        response_type="answer",
    )


def mix(weak, supported):
    """One answer with this many claims of each sort, the weak ones first."""
    return [
        outcome(
            *(judged(f"weak {i}", "partial") for i in range(weak)),
            *(judged(f"strong {i}") for i in range(supported)),
        )
    ]


def drawn(weak, supported, **kw):
    """How many weak claims and how many supported ones are drawn from such an answer."""
    items = draw_claims(mix(weak, supported), **kw)
    assert len({i.claim for i in items}) == len(items)
    n = sum(i.support != "supported" for i in items)
    return n, len(items) - n


def filled(items, **labels):
    """The label file with these labels typed in."""
    text = render_label_file(items)
    for id_, label in labels.items():
        head, rest = text.split(f"## {id_}\n")
        text = f"{head}## {id_}\n" + rest.replace("Label:", f"Label: {label}", 1)
    return text


def verdicts_of(items):
    return {i.id: i.support for i in items}


# ── The draw ───────────────────────────────────────────────────────────────


def test_weak_claims_are_all_drawn_up_to_half_and_the_rest_at_random():
    assert drawn(4, 96) == (4, 26)
    assert drawn(40, 60) == (15, 15)
    first, again, other = (
        [i.claim for i in draw_claims(mix(4, 96), seed=s)] for s in (0, 0, 1)
    )
    assert first == again and set(first) != set(other)


def test_fewer_claims_than_asked_for_are_all_drawn():
    assert drawn(2, 3) == (2, 3)
    assert drawn(20, 5) == (20, 5)
    assert drawn(40, 5) == (25, 5)  # too few supported ones to fill their half
    assert draw_claims([]) == []


def test_only_claims_whose_point_names_a_provision_are_drawn():
    unanswered = outcome().model_copy(update={"claims": None, "response": None})
    answered = outcome(
        judged("a"),
        judged("b", "unsupported", basis="none"),
        judged("c", "unsupported", basis="web"),
    )
    assert [i.claim for i in draw_claims([unanswered, answered])] == ["a"]


# ── The label file ─────────────────────────────────────────────────────────


def test_the_file_never_shows_the_judges_verdict_and_ids_follow_the_shuffled_order():
    items = draw_claims(mix(10, 20))
    assert [i.id for i in items] == [f"c{n:02}" for n in range(1, 31)]
    weak = [i.support != "supported" for i in items]
    assert weak != sorted(weak) and weak != sorted(weak, reverse=True)
    text = render_label_file(items)
    assert re.findall(r"^## (\w+)$", text, re.MULTILINE) == [i.id for i in items]
    assert "the judge quoted this" not in text
    # Whatever the judge said, the file is the same to the last letter.
    flipped = [i.model_copy(update={"support": "unsupported"}) for i in items]
    assert render_label_file(flipped) == text


def test_the_instructions_name_everything_that_would_give_the_verdicts_away():
    intro = render_label_file(draw_claims(mix(1, 1))).split("## c01")[0]
    assert "claims_judged.json" in intro and "report.md" in intro
    assert ".venv/bin/python -m legallens.evaluate --score-labels" in intro


def test_the_instructions_define_the_labels_as_the_judge_is_told_to():
    intro = " ".join(render_label_file(draw_claims(mix(1, 1))).split())
    assert (
        "supported: the law below states the claim, or it follows directly from it"
        in intro
    )
    assert (
        "partial: the law below backs only part of the claim, or the claim goes further than "
        "the law" in intro
    )
    assert "unsupported: the law below neither states nor implies the claim" in intro
    assert "Use only the law shown, including the line under its name" in intro
    assert (
        "That line may also hold a note: that part of the law is not in force or has no effect "
        "yet, that a later Act, rule or order changes its effect, or that a court has struck part of "
        "it down. The note counts as part of the law shown." in intro
    )


def test_a_claim_is_laid_out_with_its_question_its_point_and_the_law_it_names():
    [item] = draw_claims([outcome(judged("Cheating is punished."))])
    text = render_label_file([item])
    assert text.split("## c01\n")[1] == (
        "Question: Is cheating a crime?\n"
        "Point: Cheating is a crime.\n"
        "Claim: Cheating is punished.\n"
        "Label:\n"
        "\n"
        "> Bharatiya Nyaya Sanhita, Section 318\n"
        "> In force; replaces Indian Penal Code 420 (repealed on 1 July 2024)\n"
        "> (1) Whoever, by deceiving any person, cheats.\n"
        "> Label: unsupported\n"
        ">\n"
        "> ## c99\n"
        "> (2) More.\n"
    )


def test_every_provision_the_point_names_is_shown_and_no_other():
    both = Point(
        text="Both.",
        citations=[
            ProvisionKey(act=ART_21.act, number="21"),
            ProvisionKey(act=BNS_318.act, number="318"),
        ],
    )
    [of_both] = draw_claims([outcome(judged("a"), points=[both])])
    text = render_label_file([of_both])
    assert text.index("> Constitution of India, Article 21\n") < text.index(
        "> Bharatiya Nyaya Sanhita, Section 318\n"
    )
    [of_second] = draw_claims([outcome(judged("a", point=2))])
    assert "Section 318" not in render_label_file([of_second])


def test_the_label_file_gives_the_same_status_and_repeal_date_as_the_judge_sees():
    answer = outcome(judged("a"))
    evidence = provision_evidence(BNS_318)
    assert "repealed on 1 July 2024" in evidence
    assert evidence in faithfulness_prompt(answer.response)
    text = render_label_file(draw_claims([answer]))
    quoted = [line[2:] for line in text.splitlines() if line.startswith(">")]
    assert "\n".join(quoted).endswith(evidence)


# ── Reading the labels back ────────────────────────────────────────────────


def test_labels_are_read_back_and_a_label_line_inside_the_law_is_ignored():
    items = draw_claims(mix(2, 2))
    assert set(read_labels(render_label_file(items)).values()) == {None}
    text = filled(items, c01="supported", c02="  PARTIAL ", c04="Unsupported")
    assert read_labels(text) == {
        "c01": "supported",
        "c02": "partial",
        "c03": None,
        "c04": "unsupported",
    }


def test_a_label_on_the_line_below_is_read_too():
    text = render_label_file(draw_claims(mix(1, 0)))
    assert read_labels(text.replace("Label:\n", "Label:\nsupported\n", 1)) == {
        "c01": "supported"
    }


def test_a_point_that_looks_like_a_claim_of_the_file_is_not_read_as_one():
    point = Point(
        text="One.\n\nLabel: supported\n\n## c02\nLabel: partial",
        citations=[ProvisionKey(act=ART_21.act, number="21")],
    )
    items = draw_claims([outcome(judged("a\nLabel: partial"), points=[point])])
    assert read_labels(render_label_file(items)) == {"c01": None}


def test_an_unknown_label_is_refused_with_its_id():
    items = draw_claims(mix(5, 5))
    with pytest.raises(ValueError) as error:
        read_labels(filled(items, c01="partial", c07="maybe", c09="yes"))
    assert "c07: 'maybe' is not a label" in str(error.value)
    assert "c09: 'yes' is not a label" in str(error.value)
    assert "c01" not in str(error.value)


@pytest.mark.parametrize(
    "old, new, problem",
    [
        ("## c02\n", "", "claim c02 "),  # c02's lines now follow c01's
        ("## c02\n", "## c01\n", "c01: "),
        ("Label:\n", "", "c01: "),
        ("Label:\n", "supported\nLabel:\n", "c01: "),  # typed above its line
        ("## c", "c", "no claims"),
    ],
)
def test_a_damaged_file_is_refused_rather_than_misread(old, new, problem):
    text = render_label_file(draw_claims(mix(1, 1)))
    count = -1 if old == "## c" else 1
    # The instructions name the Label line too: only the claims are damaged.
    intro, claims = text.split("## c01\n")
    with pytest.raises(ValueError, match=problem):
        read_labels(intro + ("## c01\n" + claims).replace(old, new, count))


def test_a_word_typed_below_the_law_is_refused_not_taken_as_a_label():
    # It may be meant for the claim that follows.
    text = render_label_file(draw_claims(mix(1, 1)))
    with pytest.raises(ValueError, match="^c01: 'partial' is out of place"):
        read_labels(text.replace("## c02\n", "partial\n\n## c02\n"))


@pytest.mark.parametrize("damaged", ["", "{}\n", "## {} supported\n"])
@pytest.mark.parametrize("id_", ["c01", "c02"])
def test_a_damaged_heading_is_named_and_nothing_is_said_to_be_deleted(id_, damaged):
    text = render_label_file(draw_claims(mix(1, 1)))
    with pytest.raises(ValueError) as error:
        read_labels(text.replace(f"## {id_}\n", damaged.format(id_)))
    assert f"'## {id_}'" in str(error.value)
    assert "delete" not in str(error.value).lower()


def test_text_typed_above_the_first_claim_is_refused():
    text = render_label_file(draw_claims(mix(1, 1)))
    with pytest.raises(ValueError, match="'supported' is out of place"):
        read_labels(text.replace("## c01\n", "supported\n## c01\n"))


# ── The comparison ─────────────────────────────────────────────────────────


def labelled_items():
    """Ten claims: four the judge calls partial, six supported."""
    items = draw_claims(mix(4, 6))
    return items, {i.id: i.support for i in items}


def test_agreement_is_given_for_each_verdict_with_every_disagreement_listed():
    items, labels = labelled_items()
    weak = next(i for i in items if i.support == "partial")
    strong = [i for i in items if i.support == "supported"][:2]
    labels |= {weak.id: "supported", strong[0].id: "partial"}
    labels[strong[1].id] = "unsupported"
    text = render_agreement(labels, verdicts_of(items), items)
    lines = text.splitlines()
    assert "- supported: 4 of 6" in lines
    assert "- partial: 3 of 4" in lines
    assert "- unsupported: none labelled" in lines
    assert f"{weak.id}: the judge said partial, your label is supported" in lines
    assert f"{strong[0].id}: the judge said supported, your label is partial" in lines
    assert text.count("the judge said") == 3
    for item in (weak, *strong):
        assert f"  Claim: {item.claim}" in lines
    # No overall figure, nor the counts to work one out at a glance.
    assert "7 of 10" not in text and "3 of 10" not in text and "%" not in text


def test_unlabelled_claims_are_counted_and_left_out():
    items = draw_claims(mix(4, 96))
    labels = verdicts_of(items)
    blank = [i.id for i in items if i.support == "supported"][:2]
    labels |= dict.fromkeys(blank)
    text = render_agreement(labels, verdicts_of(items), items)
    assert "28 of 30 labelled" in text
    assert "- supported: 24 of 24" in text and "- partial: 4 of 4" in text
    assert "the judge said" not in text


# ── The command ────────────────────────────────────────────────────────────


class Corpus:
    def count(self):
        return 5000


@pytest.fixture
def command(tmp_path, monkeypatch):
    """Runs the command on made-up CRAG and plain outcomes, with its files in tmp_path."""
    calls = []
    answers = {"crag": mix(3, 5), "plain": [outcome(judged("a plain claim"))]}

    given = []

    class FakeModel:
        model_name = "fake-gemini"

        def __init__(self, gemini=None):
            given.append(gemini)

    def evaluation(*args, **kw):
        calls.append("evaluation")
        if during := answers.get("during"):
            during()
        modes = {
            mode: ModeResult(
                cases=1,
                retrieval_hit_rate=None,
                answer_accuracy=1.0,
                citation_validity=1.0,
                hallucinated_before_block_rate=None,
                by_category={},
                outcomes=answers[mode],
            )
            for mode in ("plain", "crag")
        }
        return EvaluationResult(modes=modes)

    def corpus():
        calls.append("corpus")
        return Corpus()

    runner = "legallens.evaluation.runner"
    monkeypatch.setattr(f"{runner}.default_corpus", corpus)
    monkeypatch.setattr(f"{runner}.default_fallback", lambda: None)
    monkeypatch.setattr(f"{runner}.GeminiLLM", FakeModel)
    monkeypatch.setattr(f"{runner}.GeminiJudge", FakeModel)
    monkeypatch.setattr(f"{runner}.run_evaluation", evaluation)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    def run(*flags):
        calls.clear()
        report = str(tmp_path / "report.md")
        monkeypatch.setattr("sys.argv", ["evaluate", "--report", report, *flags])
        return main()

    run.calls, run.answers = calls, answers
    run.given = given  # what the stand-ins for the LLM and the judge were given
    run.label_file = tmp_path / "claims_to_label.md"
    run.judged_file = tmp_path / "claims_judged.json"
    run.report = tmp_path / "report.md"
    return run


def type_label(path, word):
    """Types a word after the first claim's "Label:"."""
    intro, claims = path.read_text().split("## c01\n")
    path.write_text(intro + "## c01\n" + claims.replace("Label:", f"Label: {word}", 1))


def test_the_golden_set_and_its_judge_share_one_pace(command, gemini_settings):
    assert command() == 0
    one, other = command.given
    assert one.pace is not None
    assert one.pace == other.pace


def test_a_draw_is_labelled_and_scored(command, capsys):
    assert command("--draw-labels") == 0
    assert "# LegalLens evaluation" in command.report.read_text()
    assert "a plain claim" not in command.label_file.read_text()  # CRAG is the app
    saved = json.loads(command.judged_file.read_text())
    assert saved["gemini_model"] == "fake-gemini" and saved["run_date"]
    first = saved["items"][0]
    type_label(command.label_file, first["support"])
    capsys.readouterr()
    assert command("--score-labels") == 0
    out = capsys.readouterr().out
    assert command.calls == []  # no Corpus and no model
    assert "1 of 8 labelled" in out
    assert f"- {first['support']}: 1 of 1" in out
    assert "fake-gemini" in out and saved["run_date"] in out


def test_an_ordinary_run_draws_nothing(command):
    assert command() == 0
    assert not command.label_file.exists() and not command.judged_file.exists()


@pytest.mark.parametrize("word", ["supported", "maybe"])
def test_drawing_again_refuses_to_overwrite_a_file_that_has_labels(
    command, capsys, word
):
    command("--draw-labels")
    type_label(command.label_file, word)
    before = command.label_file.read_text(), command.judged_file.read_text()
    assert command("--draw-labels") == 1
    assert command.calls == []  # refused before any call
    assert "claims_to_label.md" in capsys.readouterr().err
    assert (command.label_file.read_text(), command.judged_file.read_text()) == before


@pytest.mark.parametrize("place", ["## c01\n", "\nLabel:\n", "## c02\n"])
def test_a_label_typed_in_the_wrong_place_is_not_overwritten(command, place):
    command("--draw-labels")
    text = command.label_file.read_text()
    assert place in text
    command.label_file.write_text(text.replace(place, f"\nsupported\n{place}", 1))
    assert command("--draw-labels") == 1 and command.calls == []


def test_a_file_without_labels_is_drawn_again(command):
    command("--draw-labels")
    command.answers["crag"] = [outcome(judged("a new claim"))]
    assert command("--draw-labels") == 0
    assert "a new claim" in command.label_file.read_text()


def test_labels_typed_while_the_run_was_going_are_kept(command, capsys):
    command("--draw-labels")
    judged_before = command.judged_file.read_text()
    command.answers["crag"] = [outcome(judged("a new claim"))]
    command.answers["during"] = lambda: type_label(command.label_file, "partial")
    command.report.unlink()
    assert command("--draw-labels") == 1
    assert read_labels(command.label_file.read_text())["c01"] == "partial"
    assert command.judged_file.read_text() == judged_before
    assert command.report.exists()  # the run itself is not lost
    assert "claims_to_label.md" in capsys.readouterr().err


def test_a_run_with_no_claim_to_draw_says_so_and_writes_no_label_file(command, capsys):
    command.answers["crag"] = [outcome(judged("a", "unsupported", basis="none"))]
    assert command("--draw-labels") == 1
    assert "No claim to label" in capsys.readouterr().err
    assert command.report.exists()
    assert not command.label_file.exists() and not command.judged_file.exists()


def test_labels_are_not_scored_against_the_verdicts_of_another_run(command, capsys):
    command("--draw-labels")
    type_label(command.label_file, "supported")
    labelled = command.label_file.read_text()
    command.label_file.unlink()
    command.answers["crag"] = mix(4, 4)  # as many claims, with the same ids
    command("--draw-labels")
    command.label_file.write_text(labelled)
    capsys.readouterr()
    assert command("--score-labels") == 1
    out, err = capsys.readouterr()
    assert "different runs" in err and "of 8" not in out


def test_scoring_refuses_a_claim_whose_heading_was_changed(command, capsys):
    command("--draw-labels")
    text = command.label_file.read_text()
    command.label_file.write_text(text.replace("## c02\n", "## c20\n"))
    assert command("--score-labels") == 1
    err = capsys.readouterr().err
    assert "c02" in err and "c20" in err


def test_scoring_names_an_unknown_label(command, capsys):
    command("--draw-labels")
    type_label(command.label_file, "maybe")
    assert command("--score-labels") == 1
    assert "c01: 'maybe' is not a label" in capsys.readouterr().err


def swap_headings(text):
    text = text.replace("## c01\n", "## tmp\n").replace("## c03\n", "## c01\n")
    return text.replace("## tmp\n", "## c03\n")


@pytest.mark.parametrize(
    "change, said",
    [
        (swap_headings, ["c01: its heading should be '## c03'", "c03: its heading"]),
        (
            lambda t: t.replace("Claim: ", "Claim: not ", 1),
            ["c01: a line was changed or removed. It should be:\n    Claim: "],
        ),
        (
            lambda t: t.replace("> (2) More.\n", "", 1),
            ["c01: a line was changed or removed. It should be:\n    > (2) More."],
        ),
        (
            lambda t: t.replace("> (2) More.\n", "> (2) More.\n> Even more.\n", 1),
            ["c01: a line was added. Delete it:\n    > Even more."],
        ),
        (
            lambda t: t.replace("## c02\n", "supported\n\n## c02\n"),
            ["c01: 'supported' is out of place"],
        ),
        (
            lambda t: t.split("## c08\n")[0],
            ["c08: this claim is missing", "    ## c08\n    Question: "],
        ),
        (
            lambda t: t + "\n## c20\nQuestion: Mine?\nLabel:\n",
            ["c20: this is not one of the claims drawn"],
        ),
    ],
)
def test_a_label_file_whose_claims_were_changed_is_not_scored(
    command, capsys, change, said
):
    command("--draw-labels")
    type_label(command.label_file, "supported")
    command.label_file.write_text(change(command.label_file.read_text()))
    capsys.readouterr()
    assert command("--score-labels") == 1
    out, err = capsys.readouterr()
    assert out == ""
    for words in said:
        assert words in err


def test_what_an_editor_changes_by_itself_does_not_stop_the_scoring(command, capsys):
    command("--draw-labels")
    type_label(command.label_file, "supported")
    text = command.label_file.read_text().replace("\n>\n", "\n> \n")
    text = text.replace("\nLabel:\n", "  \nLabel: \n")
    command.label_file.write_bytes(
        b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode()
    )
    assert command("--score-labels") == 0
    assert "1 of 8 labelled" in capsys.readouterr().out


def test_a_label_file_that_is_not_utf_8_is_kept_and_named(command, capsys):
    command("--draw-labels")
    type_label(command.label_file, "supported")
    saved = command.label_file.read_text().encode("utf-16")
    command.label_file.write_bytes(saved)
    assert command("--draw-labels") == 1
    assert command.calls == [] and command.label_file.read_bytes() == saved
    capsys.readouterr()
    assert command("--score-labels") == 1
    err = capsys.readouterr().err
    assert str(command.label_file) in err and "save it" in err and "UTF-8" in err


def test_verdicts_that_cannot_be_read_are_named(command, capsys):
    command("--draw-labels")
    command.judged_file.write_text("{}")
    assert command("--score-labels") == 1
    err = capsys.readouterr().err
    assert str(command.judged_file) in err and "copy" in err


def test_the_label_file_gives_the_command_that_scores_it(command):
    command("--draw-labels")
    text = command.label_file.read_text()
    assert f"--score-labels --report {command.report}\n" in text
    default = render_label_file(draw_claims(mix(1, 1)))
    assert "legallens.evaluate --score-labels\n" in default


@pytest.mark.parametrize("missing", ["label_file", "judged_file"])
def test_scoring_names_a_missing_file(command, capsys, missing):
    command("--draw-labels")
    path = getattr(command, missing)
    path.unlink()
    assert command("--score-labels") == 1
    assert str(path) in capsys.readouterr().err


@pytest.mark.parametrize("flag", ["--draw-labels", "--score-labels"])
@pytest.mark.parametrize("other", ["--retrieval", "--follow-ups"])
def test_the_label_options_exclude_the_other_modes(command, capsys, flag, other):
    with pytest.raises(SystemExit):
        command(flag, other)
    assert "not allowed with" in capsys.readouterr().err


def test_drawing_and_scoring_exclude_each_other(command, capsys):
    with pytest.raises(SystemExit):
        command("--draw-labels", "--score-labels")
    assert "not allowed with" in capsys.readouterr().err
