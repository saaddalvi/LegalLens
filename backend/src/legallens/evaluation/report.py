"""The evaluation report file: the `/ask` results, then a delimited section for each other kind
of run, so that a run replaces only what it measured."""

import re
from pathlib import Path
from typing import NamedTuple


class Section(NamedTuple):
    title: str  # the heading the section begins with, on a line of its own
    end: str  # the marker it ends with, on a line of its own


CONTRACT = Section("## Contract evaluation", "<!-- end contract evaluation -->")
RETRIEVAL = Section("## Retrieval evaluation", "<!-- end retrieval evaluation -->")
GRADER = Section("## Grader evaluation", "<!-- end grader evaluation -->")
FOLLOW_UP = Section("## Follow-up evaluation", "<!-- end follow-up evaluation -->")
# In the order they follow the `/ask` results.
_DELIMITED = (CONTRACT, RETRIEVAL, GRADER, FOLLOW_UP)


def _split(report: str) -> tuple[str, dict[Section, str]]:
    """The `/ask` results (whatever no delimited section claims) and the delimited sections."""
    found = {}
    for section in _DELIMITED:
        match = re.search(
            rf"^{re.escape(section.title)}$.*?(?:^{re.escape(section.end)}$|\Z)",
            report,
            re.MULTILINE | re.DOTALL,
        )
        if match:
            found[section] = match.group()
            report = report[: match.start()] + report[match.end() :]
    return report, found


def write_report(path: Path, new: str) -> None:
    """Puts `new`, the `/ask` results or delimited sections, into the report at `path` in
    place of the earlier ones, leaving the others as they are. Creates the file when there is
    none."""
    ask, sections = _split(path.read_text() if path.exists() else "")
    new_ask, new_sections = _split(new)
    sections.update(new_sections)
    parts = [new_ask if new_ask.strip() else ask]
    parts += [sections[s] for s in _DELIMITED if s in sections]
    path.write_text("\n\n".join(p.strip("\n") for p in parts if p.strip()) + "\n")
