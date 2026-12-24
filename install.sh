#!/usr/bin/env bash
# Installs user-level systemd units for this folder. Usage: ./install.sh [interval]
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
INTERVAL="${1:-15min}"
UNITS="$HOME/.config/systemd/user"
UV="$(command -v uv)"
[ -f "$DIR/.env" ] || cp "$DIR/.env.example" "$DIR/.env"
(cd "$DIR" && "$UV" sync)
mkdir -p "$UNITS"

cat > "$UNITS/gshock-collect.service" <<UNIT
[Unit]
Description=Read health data from the G-Shock
[Service]
Type=oneshot
WorkingDirectory=$DIR
EnvironmentFile=$DIR/.env
ExecStart="$DIR/.venv/bin/python" collector.py
TimeoutStartSec=600
UNIT

cat > "$UNITS/gshock-collect.timer" <<UNIT
[Timer]
OnStartupSec=1min
OnUnitInactiveSec=$INTERVAL
[Install]
WantedBy=timers.target
UNIT

cat > "$UNITS/gshock-web.service" <<UNIT
[Unit]
Description=G-Shock health dashboard
[Service]
WorkingDirectory=$DIR
EnvironmentFile=$DIR/.env
ExecStart="$DIR/.venv/bin/streamlit" run app.py --server.address \${BIND} --server.port \${PORT}
Restart=on-failure
RestartSec=10
[Install]
WantedBy=default.target
UNIT

systemctl --user daemon-reload
systemctl --user enable --now gshock-collect.timer gshock-web.service
echo "Done. To keep running after logout: sudo loginctl enable-linger $USER"
