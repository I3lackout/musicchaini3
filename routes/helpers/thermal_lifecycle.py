"""Compute a track's thermal status from dated listening and feedback events."""

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date, timedelta

from musicchain.core.thermal_status_labels import STATUS


WINDOW_DAYS = 7
FROST_DAYS = 103
REACTIVATION_LISTENERS = 3
REACTIVATION_RESPONDERS = 2


@dataclass(frozen=True)
class ThermalReading:
    level: int
    pressure: int
    previous_pressure: int
    velocity: int

    @property
    def badge(self):
        return STATUS[self.level]


@dataclass(frozen=True)
class ThermalStatus(ThermalReading):
    history: tuple[tuple[date, ThermalReading], ...] = ()


def _by_day(events, uploaded, today):
    days = defaultdict(set)
    for day, user_id in events:
        if uploaded <= day <= today:
            days[day].add(user_id)
    return days


def _participants(days, end):
    return set().union(*(days.get(end - timedelta(days=offset), set())
                         for offset in range(WINDOW_DAYS)))


def _frost_history(listens, feedback, uploaded, dates):
    last_active = uploaded
    frozen = False
    recent = deque()
    event_days = iter(sorted(listens.keys() | feedback.keys()))
    day = next(event_days, None)

    for sample_date in dates:
        while day is not None and day <= sample_date:
            if not frozen and (day - last_active).days >= FROST_DAYS:
                frozen = True
                recent.clear()
            if listens.get(day):
                last_active = day
            if frozen:
                recent.append(day)
                while (day - recent[0]).days >= WINDOW_DAYS:
                    recent.popleft()
                listeners = set().union(*(listens.get(event_day, set()) for event_day in recent))
                responders = set().union(*(feedback.get(event_day, set()) for event_day in recent))
                frozen = not (
                    len(listeners) >= REACTIVATION_LISTENERS
                    and len(listeners & responders) >= REACTIVATION_RESPONDERS
                )
            day = next(event_days, None)
        yield frozen or (sample_date - last_active).days >= FROST_DAYS


def _level(frozen, pressure, velocity):
    if frozen:
        return -3
    if velocity >= 10 and pressure >= 20:
        return 3
    if velocity >= 5 and pressure >= 10:
        return 2
    if velocity > 0:
        return 1
    if velocity <= -5:
        return -2
    if velocity < 0:
        return -1
    return 0


def calculate_thermal_status(
    uploaded: date | None,
    today: date,
    listening_events,
    feedback_events,
    *,
    history_days: int = 0,
) -> ThermalStatus:
    listens = _by_day(listening_events, uploaded or date.min, today)
    feedback = _by_day(feedback_events, uploaded or date.min, today)
    activity_start = uploaded or min(listens, default=today)
    first_sample = today - timedelta(days=max(0, history_days - 1))
    if uploaded:
        first_sample = min(today, max(uploaded, first_sample))
    dates = [first_sample + timedelta(days=offset) for offset in range((today - first_sample).days + 1)]

    def pressure_at(end):
        listeners = _participants(listens, end)
        return len(listeners) + len(listeners & _participants(feedback, end))

    history = []
    for sample_date, frozen in zip(dates, _frost_history(listens, feedback, activity_start, dates)):
        pressure = pressure_at(sample_date)
        previous = pressure_at(sample_date - timedelta(days=WINDOW_DAYS))
        velocity = pressure - previous
        reading = ThermalReading(_level(frozen, pressure, velocity), pressure, previous, velocity)
        history.append((sample_date, reading))

    current = history[-1][1]
    return ThermalStatus(
        current.level, current.pressure, current.previous_pressure, current.velocity,
        tuple(history) if history_days else (),
    )
