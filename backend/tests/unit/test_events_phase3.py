from datetime import UTC, datetime

import pytest

from app.models.events import EventCapability, EventDocument, EventStatus


def base(**changes):
    now = datetime.now(UTC)
    value = dict(id="e1", code="demo", name="Demo", short_label="Demo", category_id="c1", capability=EventCapability.INDIVIDUAL, fee_paise=20000, status=EventStatus.DRAFT, created_at=now, updated_at=now)
    value.update(changes); return value

def test_fee_is_authoritative():
    with pytest.raises(ValueError): EventDocument(**base(fee_paise=100))

def test_byte_knight_cannot_be_team():
    with pytest.raises(ValueError): EventDocument(**base(code="byte-knight", capability=EventCapability.TEAM, min_team_size=2, max_team_size=4))

def test_team_bounds_are_required():
    with pytest.raises(ValueError): EventDocument(**base(capability=EventCapability.TEAM))

def test_individual_does_not_use_team_bounds():
    with pytest.raises(ValueError): EventDocument(**base(min_team_size=2, max_team_size=3))

def test_code_is_normalized():
    assert EventDocument(**base(code="byte-knight")).code == "BYTE-KNIGHT"
