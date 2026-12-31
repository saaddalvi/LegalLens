"""Check the Constitution Chunks against the official Constitution of India PDF.

The PDF is the Ministry of Law and Justice text as on 1 May 2024, pinned below by its hash. It
is not needed to build the Corpus. The script fails when:

* an official Article is missing from the Corpus, or one of ours is not found in the PDF;
* less than 97% of an Article's words appear, in order, in the official Article, which catches
  stale or wrong text;
* the official Article has words between two of ours that we lack, which catches gaps;
* an exception for a gap or for the edition no longer applies, or gives no reason.

The sources file lists the exceptions, each with its reason: `excluded_from_corpus`,
`accepted_differences` (wrong words), `accepted_missing_words` (gaps), and `not_in_edition`,
Articles whose text is newer than the PDF or printed there only in a note. Those are not
compared at all.

Not checked: words missing before our first or after our last one, where the PDF has the
Article's title and the next heading; missing numbers below 100 and single letters with no other
word beside them, which look like footnote marks; and anything newer than the PDF. Official words
that stand in place of other words of ours are not reported as missing, however many they are;
the 97% counts only our own words, so it need not catch them either. Usage:

    python scripts/verify_constitution.py [PDF] [--raw PATH] [--patches PATH]
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from legallens.law.ingestion import parse_constitution
from legallens.law.ingestion.compare import lost_text, recall
from legallens.law.ingestion.pdf_text import pdf_pages
from legallens.law.ingestion.sources import fetch_constitution, load_patches

BACKEND_DIR = Path(__file__).resolve().parents[1]
PDF_URL = (
    "https://cdnbbsr.s3waas.gov.in/s380537a945c7aaa788ccfcdf1b99b5d8f/uploads/2024/07/"
    "20240716890312078.pdf"
)
PDF_SHA256 = "819ba7adc5e5ae4063f26c82472283ba682ddb662e5a7f864cf26984d99b26ed"
LAST_ARTICLE = 395
# "330.", "[31D. Saving", "243Z-I. Incorporation", "371B . Special"
_CONTENTS_ENTRY = re.compile(r"^\s*\[?(\d+(?:-?[A-Z]){0,3})\s*\.")


def contents_numbers(lines: list[str]) -> list[str]:
    """Article numbers in the contents list, in order, each once."""
    nums: list[str] = []
    for line in lines:
        m = _CONTENTS_ENTRY.match(line)
        n = m.group(1).replace("-", "") if m else None
        # a line can also begin with the year an Article was omitted
        if n and n not in nums and _key(n)[0] <= LAST_ARTICLE:
            nums.append(n)
    return nums


def _key(number: str) -> tuple[int, str]:
    digits = re.match(r"\d+", number).group()
    return int(digits), number[len(digits) :]


def body_lines(page: str) -> list[str]:
    """A page's lines without its header (title, Part and page number, or on a Part's first page
    the number alone) and the footnotes, which follow a rule."""
    lines = [l for l in page.splitlines() if l.strip()]
    if lines and re.match(r"\s*THE CONSTITUTION OF\s+INDIA", lines[0]):
        lines = lines[3:]
    elif lines and lines[0].strip().isdigit():
        lines = lines[1:]
    rule = next((i for i, l in enumerate(lines) if re.match(r"\s*_{10,}", l)), None)
    return lines[:rule]


def without_marks(text: str) -> str:
    """The text without amendment marks: "1[", "]" and the "5***" of words left out."""
    text = re.sub(r"\d+\*?\[", "", text).replace("]", "")
    return re.sub(r"\b\d{1,2}\s*\*+", "", text)


def _heading(number: str) -> re.Pattern[str]:
    # the footnote mark is printed against the number: "4268A. [", "3*[239A. ", "1[371-I. "
    digits, letters = _key(number)
    spelt = str(digits) + "".join(f"-?{c}" for c in letters)
    return re.compile(rf"^\s*\d*\*?\[?{spelt}\s*\.\s*(?:\d*\[)?[A-Z\[]")


def article_spans(lines: list[str], nums: list[str]) -> dict[str, str]:
    """Each Article's official text, from its heading to the next one's."""
    starts: dict[str, int] = {}
    pos = 0
    for n in nums:
        pat = _heading(n)
        # a heading far away is a mis-sync
        for i in range(pos, min(pos + 600, len(lines))):
            if pat.match(lines[i]):
                starts[n] = i
                pos = i + 1
                break
    ends = [*starts.values(), len(lines)][1:]
    return {
        n: without_marks("\n".join(lines[start:end]))
        for (n, start), end in zip(starts.items(), ends)
    }


def official_articles(pages: list[str], ours: list[str]) -> tuple[list[str], dict]:
    """The Article numbers of the contents list, and the text of each Article found."""
    first = next(
        i
        for i, p in enumerate(pages)
        if re.search(r"(?m)^1\. Name and territory.*—", p)
    )
    schedules = next(
        i
        for i, p in enumerate(pages)
        if i > first and re.search(r"(?m)^\d*\[?FIRST SCHEDULE\s*$", p)
    )
    nums = contents_numbers([l for p in pages[:first] for l in p.splitlines()])
    lines = [l for p in pages[first:schedules] for l in body_lines(p)]
    return nums, article_spans(lines, sorted({*nums, *ours}, key=_key))


def without_reason(exceptions: dict[str, str]) -> list[str]:
    """The Articles whose exception does not say why it is accepted."""
    return [n for n, reason in exceptions.items() if not reason.strip()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "pdf",
        type=Path,
        nargs="?",
        default=BACKEND_DIR / "data" / "raw" / "coi_2024.pdf",
    )
    ap.add_argument(
        "--raw",
        type=Path,
        default=BACKEND_DIR / "data" / "raw" / "constitution_of_india.json",
    )
    ap.add_argument(
        "--patches",
        type=Path,
        default=BACKEND_DIR / "sources" / "constitution_patches.json",
    )
    ap.add_argument("--threshold", type=float, default=0.97)
    args = ap.parse_args()

    if not args.pdf.exists():
        sys.exit(f"{args.pdf} is missing: download it from {PDF_URL}")
    digest = hashlib.sha256(args.pdf.read_bytes()).hexdigest()
    if digest != PDF_SHA256:
        sys.exit(f"{args.pdf} has sha256 {digest}, expected {PDF_SHA256}")

    raw = fetch_constitution(args.raw)
    ours = {p.number: p for p in parse_constitution(raw, load_patches(args.patches))}
    nums, spans = official_articles(pdf_pages(args.pdf), list(ours))

    notes = json.loads(args.patches.read_text(encoding="utf-8"))
    excluded = notes["excluded_from_corpus"]
    accepted = notes["accepted_differences"]
    accepted_missing = notes["accepted_missing_words"]
    not_in_edition = notes["not_in_edition"]
    compared = [n for n in ours if n not in not_in_edition]
    problems = 0

    def report(ok: bool, message: str) -> None:
        nonlocal problems
        print(("ok    " if ok else "FAIL  ") + message)
        problems += not ok

    print(f"official Articles: {len(nums)}  ours: {len(ours)}")
    missing = [n for n in nums if n not in ours and n not in excluded]
    report(not missing, f"official Articles missing from the Corpus: {missing}")
    unlocated = [n for n in compared if n not in spans]
    report(not unlocated, f"our Articles not found in the PDF: {unlocated}")

    found = [n for n in compared if n in spans]
    low = [(n, recall(ours[n].text, spans[n])) for n in found]
    low = [(n, r) for n, r in low if r < args.threshold]
    unexpected = [(n, r) for n, r in low if n not in accepted]
    report(
        not unexpected,
        f"{len(low)} Articles below {args.threshold:.2f} word recall"
        f" ({len(low) - len(unexpected)} accepted, see patches file)",
    )
    for n, r in sorted(unexpected, key=lambda x: x[1]):
        print(f"        {n}: {r:.3f}")

    lost = {n: runs for n in found if (runs := lost_text(ours[n].text, spans[n]))}
    unexpected_lost = {n: r for n, r in lost.items() if n not in accepted_missing}
    report(
        not unexpected_lost,
        f"{len(lost)} Articles without words the PDF prints"
        f" ({len(lost) - len(unexpected_lost)} accepted, see patches file)",
    )
    for n, runs in unexpected_lost.items():
        print(f"        {n}: {runs}")

    stale = [n for n in accepted_missing if n not in lost]
    report(not stale, f"accepted_missing_words that no longer apply: {stale}")
    absent = [n for n in not_in_edition if n not in ours]
    report(not absent, f"not_in_edition Articles the Corpus lacks: {absent}")
    unexplained = without_reason(accepted_missing) + without_reason(not_in_edition)
    report(not unexplained, f"exceptions without a reason: {unexplained}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
