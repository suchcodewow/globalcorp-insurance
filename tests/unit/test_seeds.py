import pytest

from insurance import seeds


# Reference values from Java: UUID.nameUUIDFromBytes("insurance:<user>").getMostSignificantBits()
@pytest.mark.parametrize(("username", "expected"), [
    ("jdoe", -1381217435203715840),
    ("alice", -4192859532365187056),
    ("webtester", 1314871088815423421),
])
def test_matches_the_java_derivation_used_by_every_globalcorp_service(username, expected):
    assert seeds.for_user(username) == expected


def test_domain_changes_the_seed():
    assert seeds.for_user("jdoe", "finance") != seeds.for_user("jdoe", "insurance")


def test_finance_domain_matches_java_too():
    assert seeds.for_user("jdoe", "finance") == 4513881073111416469
