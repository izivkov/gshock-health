"""Turns the library's health objects into (metric, timestamp, value) rows."""
from dataclasses import asdict
from datetime import date, datetime, time, timedelta


def _at(day: date, hour: int = 0) -> str:
    return datetime.combine(day, time(hour)).isoformat()


def _iso(moment: datetime) -> str:
    return moment.replace(tzinfo=None).isoformat()


def to_rows(data) -> list[tuple]:
    health = data.h5600
    today = data.timestamp.date() if data.timestamp else date.today()
    rows = []

    def add(metric, ts, value):
        if value is not None:
            rows.append((metric, ts, value))

    def day_values(day, steps, kcal, goal, heart, activity):
        ts = _at(day)
        add("steps", ts, steps)
        add("kcal", ts, kcal)
        add("step_goal", ts, goal)
        if heart:
            add("hr_max", ts, heart.max_bpm)
            add("hr_min", ts, heart.min_bpm)
            add("hr_resting", ts, heart.resting_bpm)
        if activity:
            add("active_minutes", ts, activity.active // 60)

    day_values(today, data.current_day_steps, health.energy_kcal, health.step_goal,
               health.heart_rate, health.activity)
    for d in health.closed_days:
        day_values(d.date, d.steps, d.energy_kcal, d.step_goal, d.heart_rate, d.activity)

    for hour, steps in enumerate(data.hourly_by_hour):
        add("steps_hour", _at(today, hour), steps)
    for h in health.earlier_hours:
        add("steps_hour", _at(h.date, h.hour), h.steps)
    for slot in health.heart_rate_slots:
        add("heart_rate", _iso(slot.time), slot.bpm)
    for reading in health.spo2:
        add("spo2", _iso(reading.time), reading.percent)

    for night in health.sleep.nights:
        for name, value in asdict(night).items():
            if name == "date":
                continue
            if isinstance(value, datetime):
                value = _iso(value)
            add(f"night_{name}", _at(night.date), value)
    for stages in health.sleep.stages_by_night.values():
        for s in stages:
            add("sleep_stage", _iso(s.time), s.stage)

    if health.cardio:
        ts = _at(health.cardio.date)
        add("strain", ts, health.cardio.strain)
        add("tolerance", ts, health.cardio.tolerance)
        add("load_ratio", ts, health.cardio.load_ratio)
    return rows


def step_rows(data) -> list[tuple]:
    """Rows for watches that only count steps (ABL-100, F-B100)."""
    now = data.timestamp or datetime.now()
    today = now.date()
    rows = [("steps", _at(today), data.current_day_steps)]
    for entry in data.daily_history_list:
        rows.append(("steps", _at(today - timedelta(days=entry["days_ago"])), entry["steps"]))
    # Hourly slots are placed relative to the watch's clock, so need its timestamp.
    if data.timestamp:
        for hour, steps in enumerate(data.hourly_by_hour):
            day = today if hour <= now.hour else today - timedelta(days=1)
            rows.append(("steps_hour", _at(day, hour), steps))
    return [row for row in rows if row[2] is not None]
