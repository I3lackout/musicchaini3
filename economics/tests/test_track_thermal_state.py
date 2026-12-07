from datetime import date

from musicchain.core.track_field_pressure import (
    compute_track_field_pressure_state,
    thermal_badge_fields,
    thermal_state_from_heat_state,
)
from musicchain.core.track_field_pressure_loader import resolve_track_thermal_state


def _quiet_state():
    return compute_track_field_pressure_state(track_id=1, day_events=[], day_index=0)


def test_thermal_state_labels_expose_the_public_five_states():
    assert thermal_state_from_heat_state("saturated") == "hot"
    assert thermal_state_from_heat_state("resonating") == "neutral"
    assert thermal_state_from_heat_state("emerging") == "rising"
    assert thermal_state_from_heat_state("dormant") == "cold"
    assert [thermal_badge_fields(state)["thermal_state"] for state in (
        "hot", "neutral", "rising", "cold", "frozen",
    )] == ["hot", "neutral", "rising", "cold", "frozen"]


def test_quiet_track_freezes_only_after_103_days():
    state = _quiet_state()
    assert resolve_track_thermal_state(
        state, uploaded_at=date(2025, 4, 1), as_of=date(2025, 4, 15),
    ) == "cold"
    assert resolve_track_thermal_state(
        state, uploaded_at=date(2025, 1, 1), as_of=date(2025, 4, 15),
    ) == "frozen"
