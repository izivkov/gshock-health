# G-Shock health dashboard

Polls a DW-H5600 family watch, keeps history in SQLite and shows it with Streamlit.
`collector.py` writes `health.db`; `app.py` only reads it.

## Setup (Linux with Bluetooth, 64-bit, [uv](https://docs.astral.sh/uv/))

    cp .env.example .env        # set BIND to your Tailscale IP
    uv sync
    uv run python test_app.py   # offline check, no watch needed
    uv run collector.py         # one real read
    ./install.sh 15min          # timer and web server

Open `http://<BIND>:8501`. Logs: `journalctl --user -u gshock-collect -f`.
To change the interval, run `./install.sh 30min`, then
`systemctl --user restart gshock-collect.timer`.

## Notes

- Disconnect the watch from your phone, or the server may not get a connection.
- Connecting writes the server's time to the watch, so keep the server on NTP.
- Workouts are read without marking them as fetched. Set `READ_WORKOUTS=0` to skip.
- Update the library with `uv lock -U -P gshock_api && uv sync`.
- The dashboard has no login. Do not expose it to the internet.
