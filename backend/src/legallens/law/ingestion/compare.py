"""Word-by-word comparison of our text with an official copy, for the verify scripts."""

import difflib
import re

_MARK = re.compile(r"\d{1,2}[a-z]?|[a-z]")


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def recall(ours: str, official: str) -> float:
    """The share of our words that the official text has, in the same order."""
    a, b = words(ours), words(official)
    if not a:
        return 0.0
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return sum(m.size for m in sm.get_matching_blocks()) / len(a)


def _only_marks(run: list[str]) -> bool:
    return all(_MARK.fullmatch(w) for w in run)


def _differences(ours: str, official: str) -> list[tuple[list[str], list[str]]]:
    """Each run of official words that ours lacks, after the run of ours it stands in place of."""
    a, b = words(ours), words(official)
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    # before our first word is the section's title, after our last the next one's
    return [
        (a[i:j], b[lo:hi])
        for op, i, j, lo, hi in ops
        if op in ("insert", "replace") and 0 < i < len(a)
    ]


def lost_words(ours: str, official: str) -> list[str]:
    """Runs of words the official copy prints between two of ours. Words that only differ, such
    as "rumour" for "rumor" or a word one PDF splits, are not lost."""
    return [" ".join(b) for a, b in _differences(ours, official) if not a]


def lost_text(ours: str, official: str) -> list[str]:
    """`lost_words` without the runs made only of footnote marks and clause letters. Words that
    stand where ours has only such a mark are lost too."""
    return [
        " ".join(b)
        for a, b in _differences(ours, official)
        if _only_marks(a) and not _only_marks(b)
    ]
