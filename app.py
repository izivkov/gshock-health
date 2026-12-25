import json
from contextlib import closing
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from db import DB, databases, reader

st.set_page_config(page_title="G-Shock health", page_icon="⌚", layout="centered")

STAGES = ["awake", "rem", "light", "deep"]


selected = DB  # database of the watch being shown


def query(sql, *args, path=None):
    with closing(reader(path or selected)) as con:
        return pd.read_sql(sql, con, params=args)


def series(metric, since):
    df = query("SELECT ts, value FROM samples WHERE metric=? AND ts>=? ORDER BY ts",
               metric, since.isoformat())
    df["ts"] = pd.to_datetime(df.ts, format="ISO8601")
    return df


def latest(metric, day=None):
    """Newest value; with `day`, only a value from that day."""
    df = query("SELECT ts, value FROM samples WHERE metric=? ORDER BY ts DESC LIMIT 1", metric)
    if df.empty or (day and not df.ts[0].startswith(day.isoformat())):
        return None
    return df.value[0]


def tiles(items):
    for col, (label, value, unit) in zip(st.columns(len(items)), items):
        col.metric(label, "–" if value is None else f"{value:g} {unit}".strip(), border=True)


def chart(title, metric, since, mark="line"):
    df = series(metric, since)
    if df.empty:
        return
    st.subheader(title)
    base = alt.Chart(df)
    base = base.mark_bar() if mark == "bar" else base.mark_line(point=True)
    st.altair_chart(base.encode(x=alt.X("ts:T", title=None), y=alt.Y("value:Q", title=None)),
                    width="stretch")


def today_tab():
    today = date.today()
    steps_today()
    tiles([("Energy", latest("kcal", today), "kcal"),
           ("Active", latest("active_minutes", today), "min"),
           ("Resting HR", latest("hr_resting", today), "bpm")])
    tiles([("Heart rate", latest("heart_rate", today), "bpm"),
           ("Blood oxygen", latest("spo2", today), "%"),
           ("Strain", latest("strain", today), "")])
    chart("Steps by hour", "steps_hour", today, "bar")
    chart("Heart rate", "heart_rate", today)


def sleep_tab(since):
    minutes = latest("night_total_sleep_minutes")
    if minutes is None:
        st.info("No sleep recorded yet.")
        return
    st.metric("Last recorded night", f"{int(minutes) // 60} h {int(minutes) % 60} min")
    tiles([("Score", latest("night_sleep_score"), ""),
           ("Deep", latest("night_deep_minutes"), "min"),
           ("REM", latest("night_rem_minutes"), "min"),
           ("HRV", latest("night_heart_rate_variability"), "")])
    woke = latest("night_woke_up")
    fell = latest("night_fell_asleep")
    if fell and woke:
        df = query("SELECT ts, value AS stage FROM samples WHERE metric='sleep_stage' "
                   "AND ts>=? AND ts<=? ORDER BY ts", fell, woke)
        if not df.empty:
            df["ts"] = pd.to_datetime(df.ts, format="ISO8601")
            df["end"] = df.ts.shift(-1).fillna(pd.Timestamp(woke))
            st.altair_chart(alt.Chart(df).mark_bar().encode(
                x=alt.X("ts:T", title=None), x2="end:T",
                y=alt.Y("stage:N", sort=STAGES, title=None),
                color=alt.Color("stage:N", sort=STAGES, legend=None)),
                width="stretch")
    chart("Sleep minutes per night", "night_total_sleep_minutes", since, "bar")


def workouts_tab(since):
    df = query("SELECT start, sport, minutes, summary FROM workouts WHERE start>=? "
               "ORDER BY start DESC", since.isoformat())
    if df.empty:
        st.info("No workouts in this period.")
        return
    extra = pd.DataFrame([json.loads(s) for s in df.pop("summary")])
    st.dataframe(pd.concat([df, extra], axis=1), hide_index=True)


def history_tab(since):
    chart("Daily steps", "steps", since, "bar")
    chart("Energy, kcal", "kcal", since, "bar")
    chart("Resting heart rate", "hr_resting", since)
    chart("Blood oxygen, %", "spo2", since)


def steps_today():
    today = date.today()
    steps, goal = latest("steps", today), latest("step_goal")
    st.metric("Steps today", "–" if steps is None else f"{steps:,.0f}")
    if steps is not None and goal:
        st.progress(min(steps / goal, 1.0), text=f"Goal {goal:,.0f}")


def has_data(path):
    return not query("SELECT 1 FROM samples LIMIT 1", path=path).empty


@st.fragment(run_every="60s")
def dashboard():
    global selected
    found = databases()
    if not found:
        st.info("No database yet. Run `uv run collector.py` to read a watch.")
        return
    choices = [p for p in found if has_data(p)] or found
    label = lambda p: "H5600" if p == DB else p.stem.removeprefix(f"{DB.stem}-")
    selected = choices[0]
    if len(choices) > 1:
        selected = st.selectbox("Watch", choices, format_func=label)

    good = query("SELECT max(ts) AS ts FROM polls WHERE ok=1").ts[0]
    st.caption(f"Last successful read: {good or 'never'}")
    # Failed reads are logged in the main database: the watch is not known then.
    if DB.exists():
        last = query("SELECT ts, ok, message FROM polls ORDER BY rowid DESC LIMIT 1", path=DB)
        if not last.empty and not last.ok[0] and (not good or last.ts[0] > good):
            st.warning(f"The read at {last.ts[0]} failed: {last.message[0]}")
    days = st.segmented_control("History, days", [7, 30, 90, 365], default=7) or 7
    since = date.today() - timedelta(days=days - 1)
    if selected != DB:  # step-only watch
        steps_today()
        chart("Steps by hour", "steps_hour", date.today(), "bar")
        chart("Daily steps", "steps", since, "bar")
        return
    today, sleep, workouts, history = st.tabs(["Today", "Sleep", "Workouts", "History"])
    with today:
        today_tab()
    with sleep:
        sleep_tab(since)
    with workouts:
        workouts_tab(since)
    with history:
        history_tab(since)


dashboard()
