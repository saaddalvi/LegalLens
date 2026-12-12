"""The features' tables and queries, composed into the one `Database`.

Core owns the engine, the users and usage tables and the queries tied to no feature
(`core.database`). Contracts and Law conversations each add their tables and queries as a
mixin in their own package; `Database` is the three together, with one constructor and one set
of methods.
"""

from __future__ import annotations

from .ask.database import (
    LawConversationQueries,
    conversation_title,
)
from .contracts.database import ContractQueries
from .core.database import Base, CoreDatabase

__all__ = ["Base", "Database", "conversation_title"]


class Database(ContractQueries, LawConversationQueries, CoreDatabase):
    """One object for every query, built the same way as before the split: `Database(url)` or
    `Database.from_env()`."""
