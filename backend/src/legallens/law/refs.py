"""References to Provisions, as stored in `superseded_by` / `supersedes` and found in Queries."""

import re

CONSTITUTION = "Constitution of India"  # the only Act whose Provisions are Articles

# Aliases people use for each Act, longest first so "code of criminal procedure" beats "crpc".
ACT_ALIASES: dict[str, tuple[str, ...]] = {
    CONSTITUTION: ("constitution of india", "constitution"),
    "Indian Penal Code": ("indian penal code", "i.p.c.", "ipc"),
    "Code of Criminal Procedure": ("code of criminal procedure", "cr.p.c.", "crpc"),
    "Indian Evidence Act": ("indian evidence act", "evidence act", "iea"),
    "Bharatiya Nyaya Sanhita": ("bharatiya nyaya sanhita", "bns"),
    "Bharatiya Nagarik Suraksha Sanhita": (
        "bharatiya nagarik suraksha sanhita",
        "bnss",
    ),
    "Bharatiya Sakshya Adhiniyam": ("bharatiya sakshya adhiniyam", "bsa"),
    "Indian Contract Act": ("indian contract act", "contract act"),
    "Consumer Protection Act": ("consumer protection act",),
    "Transfer of Property Act": ("transfer of property act", "tpa"),
    "Model Tenancy Act": ("model tenancy act", "mta"),
    "Code on Wages": ("code on wages",),
    "Industrial Relations Code": ("industrial relations code",),
    "Code on Social Security": ("code on social security",),
    "Occupational Safety, Health and Working Conditions Code": (
        "occupational safety, health and working conditions code",
        "osh code",
    ),
}

_ALIAS_TO_ACT = {
    alias: act for act, aliases in ACT_ALIASES.items() for alias in aliases
}
_ALIAS = "|".join(re.escape(a) for a in sorted(_ALIAS_TO_ACT, key=len, reverse=True))
_NUMBER = r"(\d+[a-z]{0,3})"
_SECTION = r"(?:sections?|sec\.?|s\.|धारा)"
_ARTICLE = r"(?:articles?|art\.?|अनुच्छेद)"
_WORD = rf"(?:{_SECTION}|{_ARTICLE})"

# "IPC 302", "IPC section 302", "Constitution of India 21"
_ACT_FIRST = re.compile(
    rf"(?<!\w)({_ALIAS})\s*(?:{_WORD}\s*)?{_NUMBER}\b", re.IGNORECASE
)
# "section 302 of the IPC", "section 302 IPC". It needs the word, so that "100 BNS 101" is not
# read as BNS 100.
_NUMBER_FIRST = re.compile(
    rf"(?<!\w){_WORD}\s*{_NUMBER}\s+(?:of\s+(?:the\s+)?)?({_ALIAS})(?!\w)",
    re.IGNORECASE,
)
# "BNS, section 103", as the app writes it. "Under the BNS, 47 people" is not a name, and in
# "the IPC, section 66 of the IT Act" the section is another Act's.
_ACT_COMMA = re.compile(
    rf"(?<!\w)({_ALIAS})\s*,\s*{_SECTION}\s*{_NUMBER}\b(?!(?:\s*\([^)]*\))*\s+of\b)",
    re.IGNORECASE,
)
# What stands before an Act that belongs to an earlier number, so not to the one after its
# comma: "Section 376(2) " in "Section 376(2) IPC, Section 64 BNS". Four digits are a year.
_AFTER_NUMBER = re.compile(
    r"(?<!\d)\d{1,3}[a-z]{0,3}(?:\s*\([^)]*\))*\s+(?:of\s+(?:the\s+)?)?$", re.IGNORECASE
)
# An Article with no Act beside it is the Constitution's, unless it is "of" something else.
_BARE_ARTICLE = re.compile(
    rf"(?<!\w){_ARTICLE}\s*{_NUMBER}\b(?!(?:\s*\([^)]*\))*\s+(?:"
    r"of\s+(?!(?:the\s+|our\s+)?(?:indian\s+|india['’]s\s+)?constitution)"
    r"|(?:the\s+)?limitation\s+act))",
    re.IGNORECASE,
)
# "Article 300-A" is Article 300A, not 300. Sections keep the reading they have always had.
_ARTICLE_HYPHEN = re.compile(
    rf"(?<!\w)({_ARTICLE}\s*\d+)[-–]([a-z]{{1,2}})\b", re.IGNORECASE
)


def provision_name(act: str, number: str) -> str:
    """A Provision as a reader sees it: "Constitution of India, Article 21"."""
    kind = "Article" if act == CONSTITUTION else "Section"
    return f"{act}, {kind} {number}"


def format_ref(act: str, number: str) -> str:
    """A Provision as the Corpus stores a reference to it: "Constitution of India 21"."""
    return f"{act} {number}"


def join_refs(refs: list[str]) -> str | None:
    return "; ".join(refs) or None


def split_refs(value: str | None) -> list[tuple[str, str]]:
    """Parse a stored reference string into (act, number) pairs."""
    if not value:
        return []
    return [tuple(r.rsplit(" ", 1)) for r in value.split("; ")]  # type: ignore[misc]


def find_references(query: str) -> list[tuple[str, str]]:
    """(act, number) pairs a Query names explicitly, such as "IPC 302" or "Article 21", in order
    of appearance. Only the first of a list such as "Articles 14 and 21" is found."""
    query = _ARTICLE_HYPHEN.sub(r"\1\2", query)
    found: list[tuple[int, int, str, str]] = []  # start, end, act, number

    def overlaps(m: re.Match) -> bool:
        return any(m.start() < end and start < m.end() for start, end, *_ in found)

    def keep(m: re.Match, act: str, number: str) -> None:
        found.append((m.start(), m.end(), act, number.upper()))

    for m in _ACT_FIRST.finditer(query):
        keep(m, _ALIAS_TO_ACT[m.group(1).lower()], m.group(2))
    for m in _NUMBER_FIRST.finditer(query):
        keep(m, _ALIAS_TO_ACT[m.group(2).lower()], m.group(1))
    # These two read less from the text, so they give way to what is already found: in "section
    # 302 IPC, section 103 BNS" the comma does not make an IPC 103.
    for m in _ACT_COMMA.finditer(query):
        if not overlaps(m) and not _AFTER_NUMBER.search(query, 0, m.start()):
            keep(m, _ALIAS_TO_ACT[m.group(1).lower()], m.group(2))
    for m in _BARE_ARTICLE.finditer(query):
        if not overlaps(m):
            keep(m, CONSTITUTION, m.group(1))
    out: list[tuple[str, str]] = []
    for _, act, number in sorted(
        (start, act, number) for start, _, act, number in found
    ):
        if (act, number) not in out:
            out.append((act, number))
    return out
