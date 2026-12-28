"""Recorded fixes to a source's section records, for defects found by checking it against others.

A patch set is `{"replacements": [...], "texts": [...], "insertions": [...], "endings": [...]}`,
applied in that order. A replacement names a section and a `find` text that must occur once in
the section's text; a text patch fills in a section the source printed with no text; an
insertion adds a whole section the source lost, after the section named in `after`; an ending
removes words from the end of a section's text, such as the next one's heading. Each patch
carries a `reason` (unused here) saying what the other source showed. A patch that no longer
fits is an error: the source changed or the patch was wrong. So is a key other than these four
and `source`, or the list under a misspelt one would be skipped.
"""

import re

_KEYS = {"source", "replacements", "texts", "insertions", "endings"}


def _flexible(find: str) -> str:
    # the source wraps lines mid-phrase, so any run of whitespace matches a space
    return r"\s+".join(map(re.escape, find.split()))


def replace_once(text: str, find: str, new: str, where: str) -> str:
    """`text` with its one occurrence of `find` replaced; `where` opens the error otherwise."""
    found = re.compile(_flexible(find))
    n = len(found.findall(text))
    if n != 1:
        raise ValueError(f"{where}: patch text {find!r} found {n} times, expected 1")
    return found.sub(lambda _: new, text)


def apply_record_patches(
    records: list[dict], patches: dict, act: str = ""
) -> list[dict]:
    """`records` with `patches` applied; `act` is named in the errors."""

    def where(section: str) -> str:
        return f"{act} section {section}".lstrip()

    unknown = sorted(set(patches) - _KEYS)
    if unknown:
        raise ValueError(f"{act} patches have unknown keys: {unknown}".lstrip())
    out = [dict(r) for r in records]
    by_section = {r["section"]: r for r in out}

    def named(p: dict) -> dict:
        if p["section"] not in by_section:
            raise ValueError(f"{where(p['section'])}: patched, but not in the source")
        return by_section[p["section"]]

    for p in patches.get("replacements", []):
        rec = named(p)
        rec["text"] = replace_once(
            rec["text"], p["find"], p["replace"], where(p["section"])
        )
    for p in patches.get("texts", []):
        rec = by_section.get(p["section"])
        if rec is None or rec["text"].strip():
            raise ValueError(
                f"{where(p['section'])}: text patch needs a section with no text"
            )
        rec["text"] = p["text"]
    for p in patches.get("insertions", []):
        if p["section"] in by_section:
            raise ValueError(
                f"{where(p['section'])} is in the source already; drop its insertion"
            )
        after = next((i for i, r in enumerate(out) if r["section"] == p["after"]), None)
        if after is None:
            raise ValueError(
                f"{where(p['section'])}: inserted after {p['after']},"
                " which is not in the source"
            )
        rec = {k: p[k] for k in ("section", "chapter", "title", "text")}
        out.insert(after + 1, rec)
        by_section[p["section"]] = rec
    for p in patches.get("endings", []):
        rec = named(p)
        found = re.search(rf"\s*(?<!\w){_flexible(p['text'])}\s*\Z", rec["text"])
        if found is None or found.start() == 0:
            raise ValueError(
                f"{where(p['section'])}: ending {p['text']!r} must end the text,"
                " not inside a word, and leave some of it"
            )
        rec["text"] = rec["text"][: found.start()]
    return out
