"""The consumer, tenancy, labour and family Acts: one Chunk per Section (ADR 0002).

They use the same section-record format as the criminal-law Acts, `{"section", "chapter",
"text"}`, so `parse_section_records` serves them. The Acts were chosen with the user (ticket 09).
"""

from ...core.models import Provision
from .criminal_codes import CriminalAct, parse_section_records

# Marriage, divorce, violence at home, dowry, and the maintenance of parents. The counts are the
# sections with text left: the Hindu Marriage Act's 6 and 30, the Shariat Act's 5 and the
# Dissolution of Muslim Marriages Act's 6 are repealed or omitted.
FAMILY_ACTS: dict[str, CriminalAct] = {
    "hma": CriminalAct("Hindu Marriage Act", "in_force", (35, 35)),
    "sma": CriminalAct("Special Marriage Act", "in_force", (57, 57)),
    "dv": CriminalAct(
        "Protection of Women from Domestic Violence Act", "in_force", (37, 37)
    ),
    "dpa": CriminalAct("Dowry Prohibition Act", "in_force", (13, 13)),
    "sca": CriminalAct(
        "Maintenance and Welfare of Parents and Senior Citizens Act",
        "in_force",
        (32, 32),
    ),
    "shariat": CriminalAct(
        "Muslim Personal Law (Shariat) Application Act", "in_force", (5, 5)
    ),
    "dmma": CriminalAct("Dissolution of Muslim Marriages Act", "in_force", (5, 5)),
    "mw86": CriminalAct(
        "Muslim Women (Protection of Rights on Divorce) Act", "in_force", (7, 7)
    ),
    "mw19": CriminalAct(
        "Muslim Women (Protection of Rights on Marriage) Act", "in_force", (8, 8)
    ),
}

# Exact counts: the section totals of the pinned texts, checked against the Acts' own numbering
# by scripts/verify_everyday_acts.py. The Transfer of Property Act is Chapter V only (leases,
# sections 105-117 and the inserted 114A). The Indian Contract Act is the 192 sections in the
# Legislative Department print: 1-75 and 124-238 with the inserted 19A and 178A (Chapter VII,
# sale of goods, and Chapter XI, partnership, were repealed and have no text). All are stored as
# in force except the Model Tenancy Act ("model"). The four Labour Codes came into force on 21
# November 2025, but parts of the Code on Social Security started on 3 May 2021 and 3 May 2023,
# and parts of the Code on Wages on 18 December 2020.
EVERYDAY_ACTS: dict[str, CriminalAct] = {
    **FAMILY_ACTS,
    "contract": CriminalAct("Indian Contract Act", "in_force", (192, 192)),
    "cpa": CriminalAct("Consumer Protection Act", "in_force", (107, 107)),
    "tpa": CriminalAct("Transfer of Property Act", "in_force", (14, 14)),
    # A template for States to adopt, not law in force by itself (see sources/everyday_acts.json),
    # so it has its own Status.
    "mta": CriminalAct("Model Tenancy Act", "model", (47, 47)),
    "wages": CriminalAct("Code on Wages", "in_force", (69, 69)),
    "ir": CriminalAct("Industrial Relations Code", "in_force", (104, 104)),
    "ss": CriminalAct("Code on Social Security", "in_force", (164, 164)),
    "osh": CriminalAct(
        "Occupational Safety, Health and Working Conditions Code",
        "in_force",
        (143, 143),
    ),
}


def parse_everyday_act(act_key: str, records: list[dict]) -> list[Provision]:
    return parse_section_records(EVERYDAY_ACTS[act_key], records)
