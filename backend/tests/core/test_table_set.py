from legallens.core.database import Base

EXPECTED_TABLES = {
    "users",
    "contracts",
    "clauses",
    "contract_conversations",
    "contract_messages",
    "law_conversations",
    "law_messages",
    "usage",
}


def test_declarative_base_holds_exactly_the_eight_tables():
    assert set(Base.metadata.tables) == EXPECTED_TABLES
