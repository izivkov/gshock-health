"""Offline check with a made-up reading: uv run python test_app.py"""
import os
import tempfile
from datetime import date, datetime

os.environ["HEALTH_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")

from gshock_api.model.h5600_health_data import (H5600HealthData, HeartRateSlot,
                                                SleepNight, SleepStage)
from gshock_api.model.step_counter_data import StepCounterData
from streamlit.testing.v1 import AppTest

from db import writer
from rows import to_rows

now = datetime.now().replace(microsecond=0)
night = SleepNight(date.today(), 80, 1, 2, now.replace(hour=0), now.replace(hour=7),
                   400, 90, 220, 90, 20, 55, 57, 40, 14.0, 14.2)
health = H5600HealthData(step_goal=8000, heart_rate_slots=[HeartRateSlot(now, 70)])
health.sleep.nights.append(night)
health.sleep.stages_by_night[night.date] = [SleepStage(night.fell_asleep, "light")]
rows = to_rows(StepCounterData(timestamp=now, current_day_steps=4321,
                                hourly_by_hour=[0, 120], h5600=health))
con = writer()
with con:
    con.executemany("INSERT INTO samples VALUES(?,?,?)", rows)
    con.execute("INSERT INTO polls(ok, message) VALUES(1, '')")
    con.execute("INSERT INTO workouts VALUES(?, 'Walking', 30, '{}')", (now.isoformat(),))
con.close()

app = AppTest.from_file("app.py", default_timeout=30).run()
assert not app.exception, app.exception
assert any(m.value == "4,321" for m in app.metric)

from collector import allowed, store_steps  # noqa: E402
from gshock_api.watch_info import watch_info  # noqa: E402

assert all(map(allowed, ["CASIO DW-H5600", "CASIO ABL-100WE", "CASIO F-B100W"]))
assert not any(map(allowed, ["CASIO GW-B5600", "CASIO GBD-H2000", ""]))
watch_info.set_name_and_model("CASIO ABL-100WE")
store_steps(StepCounterData(timestamp=now, current_day_steps=999,
                            daily_history_list=[{"days_ago": 1, "steps": 500}]))
app = AppTest.from_file("app.py", default_timeout=30).run()
app.selectbox[0].select_index(1).run()
assert not app.exception, app.exception
assert any(m.value == "999" for m in app.metric)
print("OK", len(rows), "rows")
