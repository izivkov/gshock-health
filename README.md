# G-Shock health dashboard

A self-hosted dashboard for health data from Casio DW-H5600 family watches. It reads the watch
over Bluetooth on a schedule, keeps the history in SQLite and shows it in a web browser.
No phone app or cloud service is needed. Built on
[gshock_api](https://github.com/izivkov/gshock_api) and [Streamlit](https://streamlit.io).

## What it shows

- **Today:** steps against your goal, energy, active minutes, heart rate, blood oxygen and strain
- **Sleep:** last recorded night, score, stages and nightly history
- **Workouts:** a table of recorded workouts (experimental, see below)
- **History:** steps, energy, resting heart rate and blood oxygen over 7 to 365 days

What appears depends on what the watch has recorded.

## Supported watches

| Watch | Data |
|---|---|
| DW-H5600, GM-H5600 | Health, sleep, steps, workouts |
| ABL-100WE, F-B100W | Steps only |

The collector connects to no other watch. Each poll reads the first supported watch it
finds. Step-only watches are stored in `health-<model>.db`, and the dashboard has a watch
selector. GBX-H5600 is not supported, because `gshock_api` does not treat it as an H5600.
ABL-100WE and F-B100W have not been tested with this dashboard.

## How it works

    watch --BLE--> collector.py --> health.db --> app.py --> browser

`collector.py` connects, reads, saves and disconnects. A systemd timer runs it.
`app.py` is a separate web server that only reads the database.

| File | Purpose |
|---|---|
| `collector.py` | One poll of the watch |
| `rows.py` | Converts health data to database rows |
| `db.py` | Database schema and connections |
| `app.py` | Streamlit dashboard |
| `install.sh` | Installs the systemd user units |
| `test_app.py` | Offline test with made-up data |

## Requirements

- Linux with Bluetooth LE and systemd, 64-bit
- [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer
- A supported watch in range (tested so far with a DW-H5600)

## Setup

    git clone https://github.com/izivkov/gshock-health.git
    cd gshock-health
    cp .env.example .env
    uv sync
    uv run python test_app.py    # no watch needed
    uv run collector.py          # first real read
    ./install.sh 15min           # timer and web server

Before the first read, disconnect the watch from your phone. If the watch is not found,
hold its lower-left button for about 3 seconds while the collector is scanning.

To keep the services running after you log out:

    sudo loginctl enable-linger $USER

Open `http://127.0.0.1:8501`. To reach it from other devices, set `BIND` in `.env` to the
server's private address (for example its Tailscale IP) and run
`systemctl --user restart gshock-web`.

## Settings

Set these in `.env`. The systemd services read it; manual runs do not, so prefix the
command instead, for example `READ_WORKOUTS=0 uv run collector.py`.

| Variable | Default | Meaning |
|---|---|---|
| `BIND` | `127.0.0.1` | Web server address |
| `PORT` | `8501` | Web server port |
| `SCAN_SECONDS` | `60` | How long to look for the watch |
| `READ_WORKOUTS` | `1` | Set to `0` to skip workouts |
| `POLL_TIMEOUT` | `420` | Maximum seconds for one poll |
| `HEALTH_DB` | `health.db` in the project | Database path |

## Everyday use

    systemctl --user list-timers gshock-collect.timer   # next poll
    systemctl --user start gshock-collect.service       # poll now
    journalctl --user -u gshock-collect -n 50           # poll log
    systemctl --user status gshock-web                  # web server

To change the interval, run `./install.sh 30min`, then
`systemctl --user restart gshock-collect.timer`.

To update the watch library, run `uv lock -U -P gshock_api && uv sync`.

## Troubleshooting

- **Watch not found:** check that Bluetooth is on (`bluetoothctl show`), the watch is near the
  server and no phone is connected to it.
- **`the transfer stalled`:** the library retries. Investigate only if every attempt fails.
- **`the watch refused the transfer (reason 1)` for workouts:** seen on a DW-H5600 even though
  the health read succeeded. The cause is unknown. Set `READ_WORKOUTS=0`.

## Good to know

- Unattended polling, without pressing a watch button, has not been verified yet.
- Connecting sets the watch's time from the server, so keep the server's clock synced.
- The dashboard has no login. Do not expose it to the internet.
- `health.db` holds personal health data and is excluded from Git.
- This is not a medical device.