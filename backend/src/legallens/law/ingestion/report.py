import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from ...core.models import Provision
from .constitution import ACT
from .criminal_codes import CRIMINAL_ACTS
from .everyday_acts import EVERYDAY_ACTS

# Plausible Chunk counts per Act (inclusive). A count outside the range usually means a
# parser boundary bug. Each ingested Act adds its range here.
EXPECTED_COUNTS: dict[str, tuple[int, int]] = {
    ACT: (
        480,
        520,
    ),  # 395 original Articles plus lettered insertions; the built Corpus has 499
    **{a.name: a.expected_count for a in CRIMINAL_ACTS.values()},
    **{a.name: a.expected_count for a in EVERYDAY_ACTS.values()},
}


_SENTENCE_END = re.compile(r"[.:;?—–”\"')\]]$")


def ends_a_sentence(text: str) -> bool:
    """Whether a Chunk stops where a sentence or a limb of one does. One that does not may have
    lost its last words. Used by the verify scripts for the statutes only: some complete
    Articles of the Constitution dataset have no full stop."""
    return bool(_SENTENCE_END.search(text.strip()))


# State amendments and footnote marks: some sources print them among the Act's own words.
_NOT_THE_ACTS = re.compile(r"STATE AMENDMENT|\[Vide|\b\d{1,2} ?\[")
_SUB_SECTION = re.compile(r"\((\d+)\)")
_LINE_END = tuple(".;:—–-")  # after one of these a line can open a sub-section


def _unpaired_bracket(text: str) -> bool:
    depth = 0
    for bracket in re.findall(r"[\[\]]", text):
        depth += 1 if bracket == "[" else -1
        if depth < 0:
            return True
    return depth != 0


def out_of_order(text: str) -> bool:
    """Whether a sub-section's number is lower than the one before it and is not 1, which
    would start a list of its own. A wrapped "sub-section / (2)" is not counted."""
    last, before = 0, ""
    for line in filter(None, map(str.strip, text.split("\n"))):
        m = _SUB_SECTION.match(line)
        if m and (not before or before.endswith(_LINE_END)):
            number = int(m[1])
            if 1 < number < last:
                return True
            last = number
        before = line
    return False


@dataclass
class Report:
    counts: dict[str, int]
    warnings: list[str] = field(default_factory=list)


def build_report(provisions: list[Provision], required: Sequence[str] = ()) -> Report:
    counts = dict(Counter(p.act for p in provisions))
    warnings: list[str] = []
    for act, n in counts.items():
        if act in EXPECTED_COUNTS:
            lo, hi = EXPECTED_COUNTS[act]
            if not lo <= n <= hi:
                warnings.append(f"{act}: {n} Chunks, expected {lo}-{hi}")
        else:
            warnings.append(f"{act}: {n} Chunks but no expected range is configured")
    for act in required:  # a build that silently lost a whole Act is wrong
        if act not in counts:
            lo, hi = EXPECTED_COUNTS[act]
            warnings.append(f"{act}: no Chunks, expected {lo}-{hi}")
    seen = Counter((p.act, p.number) for p in provisions)
    for (act, number), n in seen.items():
        if n > 1:
            warnings.append(f"{act}: duplicate number {number} ({n} Chunks)")
    for p in provisions:
        if not p.text.strip():
            warnings.append(f"{p.act}: empty text for {p.number}")
        where = f"{p.act} {p.number}:"
        for m in _NOT_THE_ACTS.finditer(p.text):
            near = p.text[max(0, m.start() - 40) : m.end() + 40]
            warnings.append(f"{where} {m[0]!r} is not the Act's own text, in {near!r}")
        if _unpaired_bracket(p.text):
            warnings.append(f"{where} a square bracket without its pair")
        if out_of_order(p.text):
            warnings.append(f"{where} sub-sections out of order")
    return Report(counts, warnings)
