from legallens.core.database import Base
from legallens.main import Database  # noqa: F401  importing it defines every table


def test_declarative_base_holds_exactly_the_three_tables():
    assert set(Base.metadata.tables) == {
        "users",
        "law_conversations",
        "law_messages",
    }
