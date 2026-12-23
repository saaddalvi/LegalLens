"""Labels made by hand, to check the faithfulness judge: claims are drawn from a run into a file
for a person to label, and the labels are then compared with the judge's verdicts.

The person must not be swayed, so nothing in the label file may give a verdict away: the claims
are shuffled, and the verdicts are kept in a file of their own.
"""

import hashlib
import random
import re
from datetime import date
from typing import get_args

from pydantic import BaseModel

from ..core.models import Citation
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
    kind = "Article" if c.act == "Constitution of India" else "Section"
    return f"{c.act}, {kind} {c.number}\n{provision_evidence(c)}"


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


_INTRODUCTION = """# Claims to label

Each claim below was made by LegalLens in an answer. Please decide whether the law shown under it
says so.

After "Label:", type one of these words:

- supported: the law below states the claim
- partial: the law below states only part of the claim
- unsupported: the law below does not state the claim

Use only the law shown, including the line under its name, which says whether that law is in force.
Do not use what you know of the law: a claim can be true and still be unsupported here.
Change nothing but the labels. You may leave a label empty: that claim is then not counted.

Until you have finished, do not open claims_judged.json or report.md, or read what the evaluation
printed. They show what the AI judge decided, which could sway you.

When you have finished, save this file, open a terminal in the backend folder and run:

    .venv/bin/python -m legallens.evaluate --score-labels
"""
# Ties the labels to the run they were drawn from.
_DRAW = "Draw: "


def _draw_code(items: list[LabelItem]) -> str:
    """A code for this set of claims. It is made without the verdicts, which it could tell."""
    shown = "".join(i.model_dump_json(exclude={"support"}) for i in items)
    return hashlib.sha256(shown.encode()).hexdigest()[:12]


def _one_line(text: str) -> str:
    return " ".join(text.split())


def render_label_file(items: list[LabelItem]) -> str:
    """The Markdown file for a person to fill in. The law is quoted on every line, so that
    nothing in it is read as a label."""
    out = [_INTRODUCTION, f"{_DRAW}{_draw_code(items)}"]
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


def read_labels(text: str) -> dict[str, Support | None]:
    """The label of each claim, None where there is none yet. Raises ValueError, naming each
    claim whose label cannot be read."""
    _, *parts = _HEADING.split(text)
    if not parts:
        raise ValueError("there are no claims in the label file")
    labels: dict[str, Support | None] = {}
    problems = []
    for id_, body in zip(parts[::2], parts[1::2]):
        lines = [l for l in body.splitlines() if l.strip() and not l.startswith(">")]
        found = [n for n, line in enumerate(lines) if _LABEL.match(line)]
        if id_ in labels:
            problems.append(f"{id_}: there is more than one claim with this id")
        elif len(found) != 1:
            problems.append(f"{id_}: it must have one line that starts with 'Label:'")
        elif stray := [l for l in lines[: found[0]] if not l.startswith(_GIVEN)]:
            problems.append(
                f"{id_}: '{_one_line(stray[0])}' must be on the line that starts with 'Label:'"
            )
        else:
            # A label typed below its line, not on it, must not pass for an empty one.
            typed = [_LABEL.match(lines[found[0]])[1], *lines[found[0] + 1 :]]
            word = _one_line(" ".join(typed))
            labels[id_] = word.lower() or None
            if word and word.lower() not in SUPPORTS:
                problems.append(
                    f"{id_}: '{word}' is not a label (use {', '.join(SUPPORTS)})"
                )
    if problems:
        raise ValueError("\n".join(problems))
    return labels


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
    ValueError when a label cannot be read, or when the two are not of the same draw."""
    labels = read_labels(text)
    if f"{_DRAW}{_draw_code(judged.items)}" not in text.splitlines():
        raise ValueError(
            "the label file and the judge's verdicts come from different runs (their 'Draw:' "
            "codes differ), so they cannot be compared"
        )
    verdicts = {i.id: i.support for i in judged.items}
    if changed := sorted(labels.keys() ^ verdicts.keys()):
        raise ValueError(
            f"the claims in the label file are not those drawn: see {', '.join(changed)}"
        )
    return (
        f"Judge: {judged.gemini_model}, run of {judged.run_date}\n"
        + render_agreement(labels, verdicts, judged.items)
    )
