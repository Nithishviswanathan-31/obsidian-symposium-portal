import pytest

from app.services.registrations import calculate_registration_amount_paise

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("rosters", "expected"),
    [
        ([["a"]], 20000),
        ([["a", "b"]], 40000),
        ([["a", "b", "c"]], 60000),
        ([["a", "b", "c", "d"]], 80000),
        ([["a", "b"], ["a", "b"]], 80000),
        ([["a", "b"], ["a", "b", "c"]], 100000),
    ],
)
def test_amount_is_based_on_each_event_roster(rosters, expected):
    assert calculate_registration_amount_paise(rosters) == expected
