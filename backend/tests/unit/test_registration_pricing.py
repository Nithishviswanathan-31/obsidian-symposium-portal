import pytest

from app.services.registrations import calculate_registration_amount_paise

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("rosters", "expected"),
    [
        ([["a"]], 15000),
        ([["a", "b"]], 30000),
        ([["a", "b", "c"]], 45000),
        ([["a", "b", "c", "d"]], 60000),
        ([["a", "b"], ["a", "b"]], 60000),
        ([["a", "b"], ["a", "b", "c"]], 75000),
    ],
)
def test_amount_is_based_on_each_event_roster(rosters, expected):
    assert calculate_registration_amount_paise(rosters) == expected
