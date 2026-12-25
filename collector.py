"""One poll: connect, read, store, disconnect. Run by a systemd timer."""
import asyncio
import json
import logging
import os
from dataclasses import asdict
from datetime import timezone

from gshock_api.connection import Connection
from gshock_api.gshock_api import GshockAPI
from gshock_api.watch_info import (WatchModel, derive_short_name, resolve_model,
                                   watch_info)

from db import path_for, writer
from rows import step_rows, to_rows

log = logging.getLogger("collector")
SCAN_SECONDS = float(os.getenv("SCAN_SECONDS", "60"))
READ_WORKOUTS = os.getenv("READ_WORKOUTS", "1") == "1"
STEP_ONLY = {WatchModel.ABL_100, WatchModel.F_B100}
UPSERT = ("INSERT INTO samples VALUES(?,?,?) "
          "ON CONFLICT(metric, ts) DO UPDATE SET value=excluded.value")


def allowed(name: str) -> bool:
    """Only H5600, ABL-100 and F-B100 watches are ever connected to."""
    model = resolve_model(name)
    if model == WatchModel.DW_H5600:  # the library also puts GBD-H2000 etc. here
        return "H5600" in derive_short_name(name)
    return model in STEP_ONLY


def store_steps(data) -> None:
    rows = step_rows(data)
    if data.current_day_steps is None:
        raise RuntimeError("; ".join(data.warnings) or "no step data")
    con = writer(path_for(watch_info.short_name))
    try:
        with con:
            con.executemany(UPSERT, rows)
            con.execute("INSERT INTO polls(ok, message) VALUES(1,?)",
                        ("; ".join(data.warnings),))
    finally:
        con.close()


async def poll(con) -> None:
    connection = Connection()
    # No fixed address: the library detects the watch model while scanning.
    if not await connection.connect(allowed, timeout=SCAN_SECONDS):
        raise ConnectionError("watch not found (out of range, or held by a phone?)")
    try:
        api = GshockAPI(connection)
        await api.get_pressed_button()  # also runs the H5600 connection setup
        data = await api.get_step_count()
        if watch_info.model in STEP_ONLY:
            store_steps(data)
            return
        if data.h5600 is None:
            raise RuntimeError("; ".join(data.warnings) or "no health data")

        snapshot = asdict(data.h5600)
        snapshot["sleep"].pop("stages_by_night")  # date keys; stored as samples
        with con:
            con.executemany(UPSERT, to_rows(data))
            note = "partial read" if data.stopped_early else "; ".join(data.warnings)
            con.execute("INSERT INTO polls(ok, message, data) VALUES(1,?,?)",
                        (note, json.dumps(snapshot, default=str)))

        if READ_WORKOUTS:
            await store_workouts(api, con)
    finally:
        await connection.disconnect()


async def store_workouts(api, con) -> None:
    """A failure here must not lose the health read."""
    try:
        for w in await api.get_workouts(mark_fetched=False, include_fetched=True):
            if not w.start_utc:
                continue
            minutes = (w.end_utc - w.start_utc).total_seconds() / 60 if w.end_utc else None
            utc = w.start_utc if w.start_utc.tzinfo else w.start_utc.replace(tzinfo=timezone.utc)
            start = utc.astimezone().replace(tzinfo=None)
            with con:
                con.execute("INSERT OR REPLACE INTO workouts VALUES(?,?,?,?)",
                            (start.isoformat(), w.sport_name, minutes, json.dumps(w.summary)))
    except Exception:
        log.exception("workouts not read")


async def main() -> None:
    con = writer()
    try:
        await asyncio.wait_for(poll(con), float(os.getenv("POLL_TIMEOUT", "420")))
    except Exception as error:
        with con:
            con.execute("INSERT INTO polls(ok, message) VALUES(0,?)", (repr(error),))
        raise
    finally:
        con.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
