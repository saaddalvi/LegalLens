"""India Code's own prints of an Act -> section records, `{"section", "chapter", "text"}`.

These prints (used for the family Acts) share one layout: a cover, a contents list, then the
Act from its enacting words, with numbered footnotes at the foot of each page, amendment marks
in the text ("2[...]", "3***"), State amendments between the sections, and the Schedules or the
Bill's Statement of Objects and Reasons at the end.
"""

import re

from .pdf_text import follows

_STAMP = "IndiaCode"  # the site prints it at the foot of every page
_FOOTNOTES = re.compile(r"\s*1\s?\.\s*\S")  # each page's notes start again at 1
_STAR_NOTE = re.compile(r"\s*\*\.\s")
_ENACTED = re.compile(r"\b(?:it enacted by Parliament|hereby enacted)\b")
_END = re.compile(
    r"STATEMENT OF OBJECTS|THE (?:FIRST )?SCHEDULE\b|[—–―_-]{5,}$"
)  # what is printed after the Act's last section

_NUMBER = r"(?:\d{1,2}\s?\[)?\s?(\d{1,3})([A-Z]{0,2})\s?\."
_HEAD = re.compile(
    rf"{_NUMBER}\s+([A-Z].{{0,240}}?)\.\s*[—–―-]{{1,3}}\s*(.*)$"
)  # "3[13A. Alternate relief in divorce proceedings.—In any ..."
_REPEALED = re.compile(rf"{_NUMBER}\s+\[.*?\]\s*[—–―]?\s*(?:Rep\.|Omitted)\s+by\b")
_CHAPTER = re.compile(r"CHAPTER\s+([IVXL]+[A-Z]?)$")
_CAPITALS = re.compile(r"[A-Z][A-Z ,.’'&-]{4,}$")

_STARS = re.compile(r"[ \t]?\d{0,2}[ \t]?\*(?:[ \t]*\*)*")  # words an amendment removed
_MARK = re.compile(r"(?<!\d)\d{1,2} ?\[")  # opens words an amendment put in

_STATES = {
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat",
    "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha",
    "Orissa", "Pondicherry", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
}  # fmt: skip


def india_code_sections(pages: list[str]) -> list[dict]:
    """The Act's sections in order. A repealed or omitted section has no text left, so no record.

    A heading counts only if its number is the next one, so a numbered item is not taken for a
    section; if a section's heading is not recognised, those after it are lost too, which the
    build's exact count of sections catches.
    """
    lines = _without_state_amendments(_body([_page_lines(p) for p in pages]))
    records: list[dict] = []
    chapter, numbered_chapters = "", False
    in_heading = skipping = False
    prev: tuple[int, str] | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if prev and _END.match(line):
            break
        head, used = _next_match(_HEAD, lines, i, prev)
        repealed, _ = _next_match(_REPEALED, lines, i, prev)
        if head:
            prev = (int(head[1]), head[2])
            records.append(
                {"section": head[1] + head[2], "chapter": chapter, "text": head[4]}
            )
            in_heading = skipping = False
            i += used
            continue
        if repealed:
            prev, skipping = (int(repealed[1]), repealed[2]), True
        elif m := _CHAPTER.match(line):
            chapter, numbered_chapters, in_heading = f"Chapter {m[1]}", True, True
        elif not numbered_chapters and _CAPITALS.match(line):
            chapter, in_heading = line.capitalize(), True
        elif records and not in_heading and not skipping:
            records[-1]["text"] += "\n" + line
        i += 1
    return [{**r, "text": _clean(r["text"])} for r in records]


def _page_lines(page: str) -> list[str]:
    """A page's own lines, without its number, the site's stamp and its footnotes."""
    lines = page.splitlines()
    while lines and lines[-1].strip() in ("", _STAMP):
        lines.pop()
    if lines and lines[0].strip().isdigit():
        lines = lines[1:]
    for i in reversed(range(len(lines))):
        after_blank = i > 0 and not lines[i - 1].strip()
        if _STAR_NOTE.match(lines[i]) or (after_blank and _FOOTNOTES.match(lines[i])):
            lines = lines[:i]
            break
    return [stripped for line in lines if (stripped := line.strip())]


def _body(pages: list[list[str]]) -> list[str]:
    """The lines after the enacting words, which end in a dash: "... as follows:—"."""
    lines = [line for page in pages for line in page]
    start = next((i for i, line in enumerate(lines) if _ENACTED.search(line)), None)
    if start is None:
        raise ValueError("no enacting words: this is not an India Code print of an Act")
    while not re.search(r"[—–―-]$", lines[start]):
        start += 1
    return lines[start + 1 :]


def _without_state_amendments(lines: list[str]) -> list[str]:
    """`lines` without what a State changed: from its heading, or the State's name alone on a
    line, to the "[Vide ... Act ...]" that closes it. One that does not close is an error: the
    Act's own text after it would go too."""
    out: list[str] = []
    opened: str | None = None
    for line in lines:
        if opened is None:
            if line.startswith("STATE AMENDMENT") or line.rstrip(".") in _STATES:
                opened = line
            else:
                out.append(line)
        elif line.startswith("[Vide") and line.endswith("]"):
            opened = None
    if opened is not None:
        raise ValueError(f"a State amendment ({opened!r}) has no [Vide ...] line")
    return out


def _next_match(
    pattern: re.Pattern, lines: list[str], i: int, prev: tuple[int, str] | None
) -> tuple[re.Match | None, int]:
    """The heading of the next section at line `i`, and how many lines it takes: a long title
    wraps onto a second."""
    for used in (1, 2):
        m = pattern.match(" ".join(lines[i : i + used]))
        if m and follows(prev, int(m[1]), m[2]):
            return m, used
    return None, 0


def _clean(text: str) -> str:
    text = _STARS.sub(" ", text)
    text = _MARK.sub(" ", text)
    text = text.replace("[", "").replace("]", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" (?=[,;:.)])|(?<=[(“—]) ", "", text)
    return "\n".join(s for line in text.split("\n") if (s := line.strip()))
