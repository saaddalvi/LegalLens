"""Labels made by hand, to check the faithfulness judge: claims are drawn from a run into a file
for a person to label, and the labels are then compared with the judge's verdicts.

The person must not be swayed, so nothing in the label file may give a verdict away: the claims
are shuffled, and the verdicts are kept in a file of their own.
"""

import hashlib
import random
import re
import textwrap
from datetime import date
from typing import NamedTuple, get_args

from pydantic import BaseModel

from ..core.models import Citation
from ..law.refs import provision_name
from .answer import CaseOutcome, JudgedClaim, Support, provision_evidence

SUPPORTS: tuple[Support, ...] = get_args(Support)


class LabelItem(BaseModel):
    """One claim to label."""

    id: str  # "c01", counted in the shuffled order
    question: str
    point: str
    claim: str
    law: list[
        str
    ]  # each Provision its Point names: its name, then what the judge saw of it
    support: Support  # the judge's verdict: never shown in the label file


class JudgedClaims(BaseModel):
    """What is kept beside the label file, to compare the labels with."""

    run_date: date
    gemini_model: str  # the judge's
    items: list[LabelItem]


def _law(c: Citation) -> str:
    return f"{provision_name(c.act, c.number)}\n{provision_evidence(c)}"


def draw_claims(
    outcomes: list[CaseOutcome], *, size: int = 30, seed: int = 0
) -> list[LabelItem]:
    """Up to `size` claims whose Point names a Provision, in a shuffled order. Those the judge
    did not call supported are all drawn, up to half; the rest are a random draw of the others.
    When either sort is too few to fill its half, more of the other are drawn."""
    weak: list[tuple[CaseOutcome, JudgedClaim]] = []
    supported: list[tuple[CaseOutcome, JudgedClaim]] = []
    for o in outcomes:
        for c in o.claims or []:
            if c.basis == "marker":
                (supported if c.support == "supported" else weak).append((o, c))
    rng = random.Random(seed)
    n_weak = min(len(weak), max(size // 2, size - len(supported)))
    n_supported = min(len(supported), size - n_weak)
    drawn = rng.sample(weak, n_weak) + rng.sample(supported, n_supported)
    rng.shuffle(drawn)
    items = []
    for n, (o, c) in enumerate(drawn, start=1):
        point = o.response.points[c.point - 1]
        cited = {(p.act, p.number): p for p in o.response.citations}
        items.append(
            LabelItem(
                id=f"c{n:02}",
                question=o.query,
                point=point.text,
                claim=c.claim,
                law=[_law(cited[p.act, p.number]) for p in point.citations],
                support=c.support,
            )
        )
    return items


# The labels mean what the judge is told they mean (see its prompt in answer.py), or the two would
# differ for that reason alone.
_INTRODUCTION = """# Claims to label

Each claim below was made by LegalLens in an answer. Please decide whether the law shown under it
backs it.

After "Label:", type one of these words:

- supported: the law below states the claim, or it follows directly from it
- partial: the law below backs only part of the claim, or the claim goes further than the law
- unsupported: the law below neither states nor implies the claim

Use only the law shown, including the line under its name, which says whether that law is in force.
That line may also hold a note: that part of the law is not in force or has no effect yet, that a
later Act, rule or order changes its effect, or that a court has struck part of it down. The note
counts as part of the law shown.
Do not use what you know of the law: a claim can be true and still be unsupported here.
Change nothing but the labels. You may leave a label empty: that claim is then not counted.

Until you have finished, do not open claims_judged.json or report.md, or read what the evaluation
printed. They show what the AI judge decided, which could sway you.

When you have finished, save this file, open a terminal in the backend folder and run:

    {command}
"""
SCORE_COMMAND = ".venv/bin/python -m legallens.evaluate --score-labels"
# Ties the labels to the run they were drawn from.
_DRAW = "Draw: "


def _draw_code(items: list[LabelItem]) -> str:
    """A code for this set of claims. It is made without the verdicts, which it could tell."""
    shown = "".join(i.model_dump_json(exclude={"support"}) for i in items)
    return hashlib.sha256(shown.encode()).hexdigest()[:12]


def _one_line(text: str) -> str:
    return " ".join(text.split())


def render_label_file(items: list[LabelItem], command: str = SCORE_COMMAND) -> str:
    """The Markdown file for a person to fill in, with the command that scores it. The law is
    quoted on every line, so that nothing in it is read as a label."""
    out = [_INTRODUCTION.format(command=command), f"{_DRAW}{_draw_code(items)}"]
    for i in items:
        out += [
            "",
            f"## {i.id}",
            f"Question: {_one_line(i.question)}",
            f"Point: {_one_line(i.point)}",
            f"Claim: {_one_line(i.claim)}",
            "Label:",
        ]
        for law in i.law:
            out += ["", *(f"> {line}".rstrip() for line in law.splitlines())]
    return "\n".join(out) + "\n"


_HEADING = re.compile(r"^## (c\d+)\s*$", re.MULTILINE)
_GIVEN = ("Question:", "Point:", "Claim:")  # the lines above a claim's label
_LABEL = re.compile(r"\s*label\s*:(.*)", re.IGNORECASE)
# What may stand above the first claim: the introduction, with any scoring command, and the code.
_ABOVE = {line.strip() for line in _INTRODUCTION.splitlines()} - {"{command}"}
_ABOVE_VARIES = re.compile(
    rf"{re.escape(SCORE_COMMAND)}( --report .+)?|{re.escape(_DRAW)}\w*"
)


class _Block(NamedTuple):
    """What stands under one claim's heading."""

    label_lines: int  # how many there are: there should be one
    typed: str  # the label, as typed
    out_of_place: list[str]  # text typed where no label belongs
    # Everything but the label and empty lines, without trailing spaces: what must not change.
    given: list[str]


def _read_block(body: str) -> _Block:
    typed, out_of_place, given = [], [], []
    label_lines, in_law = 0, False
    for line in filter(None, map(str.rstrip, body.splitlines())):
        if line.startswith(">"):
            in_law = True
            given.append(line)
        elif match := _LABEL.match(line):
            label_lines += 1
            typed.append(match[1])
        elif not label_lines and line.startswith(_GIVEN):
            given.append(line)
        elif label_lines and not in_law:  # typed below the label's line, not on it
            typed.append(line)
        else:
            out_of_place.append(line)
    return _Block(label_lines, _one_line(" ".join(typed)), out_of_place, given)


def _read_blocks(text: str) -> tuple[str, list[tuple[str, _Block]]]:
    """What stands above the first claim, and each claim's id with its block."""
    above, *parts = _HEADING.split(text)
    return above, [
        (id_, _read_block(body)) for id_, body in zip(parts[::2], parts[1::2])
    ]


def _out_of_place(line: str) -> str:
    return (
        f"'{_short(line)}' is out of place. If it is a label, move it to after the \"Label:\" of "
        "the claim it is for. If not, delete it."
    )


def _heading_lost(id_: str) -> str:
    return (
        f'The heading of claim {id_} is damaged or missing. Just above its "Question:" line '
        f"there should be a line with only '## {id_}'."
    )


def _short(text: str) -> str:
    text = _one_line(text)
    return text if len(text) <= 80 else text[:80] + "..."


def read_labels(text: str) -> dict[str, Support | None]:
    """The label of each claim, None where there is none yet. Raises ValueError when text was
    typed where it cannot be read, naming each claim and saying what to do."""
    above, blocks = _read_blocks(text)
    if not blocks:
        raise ValueError(
            "There are no claims in the label file. Each should begin with a line such as "
            "'## c01'. Undo your last changes to the file, and save it as plain text."
        )
    stray = [
        line
        for line in map(str.strip, above.splitlines())
        if line not in _ABOVE and not _ABOVE_VARIES.fullmatch(line)
    ]
    if any(line.startswith("Question:") for line in stray):
        problems = [_heading_lost("c01")]
    else:
        problems = [f"Above the first claim: {_out_of_place(line)}" for line in stray]
    labels: dict[str, Support | None] = {}
    for id_, block in blocks:
        if id_ in labels:
            problems.append(
                f"{id_}: more than one claim has the heading '## {id_}'. The claims are numbered "
                "in order: correct the heading that is wrong."
            )
            continue
        if any(line.startswith("Question:") for line in block.out_of_place):
            problems.append(_heading_lost(f"c{int(id_[1:]) + 1:02}"))
            continue
        word = block.typed.lower()
        labels[id_] = word or None
        if block.label_lines != 1:
            problems.append(
                f'{id_}: it should have one line that starts with "Label:", and has '
                f"{block.label_lines}. Put back the missing line or delete the extra one."
            )
        elif word and word not in SUPPORTS:
            problems.append(
                f"{id_}: '{_short(block.typed)}' is not a label. After \"Label:\", type only "
                "supported, partial or unsupported."
            )
        problems += [f"{id_}: {_out_of_place(line)}" for line in block.out_of_place]
    if problems:
        raise ValueError("\n".join(problems))
    return labels


def _changes(text: str, items: list[LabelItem]) -> list[str]:
    """What was changed in a label file besides the labels, claim by claim, and how to put it
    right. A label under another claim's text would be compared with the wrong verdict."""
    rendered = render_label_file(items)
    drawn = {id_: block.given for id_, block in _read_blocks(rendered)[1]}
    found = {id_: block.given for id_, block in _read_blocks(text)[1]}
    problems, renamed = [], set()
    for id_, given in found.items():
        if given == drawn.get(id_):
            continue
        if belongs := next((i for i, d in drawn.items() if d == given), None):
            renamed.add(belongs)
            problems.append(f"{id_}: its heading should be '## {belongs}'. Correct it.")
        elif id_ not in drawn:
            problems.append(
                f"{id_}: this is not one of the claims drawn. Correct its heading, or delete it "
                "if you added it."
            )
        else:
            problems.append(f"{id_}: {_first_change(given, drawn[id_])}")
    for id_ in drawn.keys() - found.keys() - renamed:
        block = rendered.split(f"\n## {id_}\n")[1].split("\n## c")[0]
        original = textwrap.indent(f"## {id_}\n{block.strip()}", "    ")
        problems.append(
            f"{id_}: this claim is missing. Put these lines back, without the spaces before "
            f"them:\n{original}"
        )
    return sorted(problems)


def _first_change(found: list[str], drawn: list[str]) -> str:
    n = next(
        (n for n, (f, d) in enumerate(zip(found, drawn)) if f != d),
        min(len(found), len(drawn)),
    )
    if n < len(found) and found[n + 1 :] == drawn[n:]:
        return f"a line was added. Delete it:\n    {found[n]}"
    if n == len(drawn):
        return f"lines were added. Delete them, from this one on:\n    {found[n]}"
    return f"a line was changed or removed. It should be:\n    {drawn[n]}"


def has_labels(text: str) -> bool:
    """Whether someone has begun to fill in the label file. One that cannot be read counts: what
    was typed in it would be lost all the same."""
    try:
        return any(read_labels(text).values())
    except ValueError:
        return True


def render_agreement(
    labels: dict[str, Support | None],
    verdicts: dict[str, Support],
    items: list[LabelItem],
) -> str:
    """How often the labels agree with the judge, for each of its verdicts, then each
    disagreement."""
    labelled = [i for i in items if labels.get(i.id)]
    out = [
        f"{len(labelled)} of {len(items)} labelled. Claims without a label are left out.",
        "",
        "How often your label is the same as the judge's verdict, for each verdict it gave.",
        "There is no overall figure: doubtful claims were drawn on purpose, so it would mislead.",
        "",
    ]
    for support in SUPPORTS:
        judged = [i for i in labelled if verdicts[i.id] == support]
        agreed = sum(labels[i.id] == support for i in judged)
        figure = f"{agreed} of {len(judged)}" if judged else "none labelled"
        out.append(f"- {support}: {figure}")
    differ = [i for i in labelled if labels[i.id] != verdicts[i.id]]
    if differ:
        out += ["", "Where you and the judge differ:"]
    for i in differ:
        out += [
            "",
            f"{i.id}: the judge said {verdicts[i.id]}, your label is {labels[i.id]}",
            f"  Question: {_one_line(i.question)}",
            f"  Claim: {_one_line(i.claim)}",
        ]
    return "\n".join(out) + "\n"


def score_labels(text: str, judged: JudgedClaims) -> str:
    """The comparison of a filled-in label file with the verdicts kept beside it. Raises
    ValueError, saying what to do, when a label cannot be read, when the two are not of the same
    draw, or when anything but the labels was changed."""
    labels = read_labels(text)
    if f"{_DRAW}{_draw_code(judged.items)}" not in map(str.strip, text.splitlines()):
        raise ValueError(
            "The label file and claims_judged.json come from different runs: the code after "
            "'Draw:' in the label file is not that of the verdicts. Put the two files of the same "
            "run together in one folder. If you changed the 'Draw:' line, undo that."
        )
    if changes := _changes(text, judged.items):
        raise ValueError("\n".join(changes))
    verdicts = {i.id: i.support for i in judged.items}
    return (
        f"Judge: {judged.gemini_model}, run of {judged.run_date}\n"
        + render_agreement(labels, verdicts, judged.items)
    )
