#!/bin/zsh
# Instala (ou remove com --uninstall) a recolha diária no macOS via launchd.
# Corre todos os dias às 09:00 (e, se o Mac estiver desligado a essa hora, assim que acordar).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
LABEL="pt.rigyourself.collector"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
HOUR="${PCB_HOUR:-9}"

if [[ "${1:-}" == "--uninstall" ]]; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  rm -f "$PLIST"
  echo "Removido."
  exit 0
fi

mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/data"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$ROOT/.venv/bin/python</string>
    <string>-m</string>
    <string>pcbuilder.collector</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>$HOUR</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>$ROOT/data/collector.log</string>
  <key>StandardErrorPath</key><string>$ROOT/data/collector.log</string>
</dict>
</plist>
EOF
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Instalado: recolha diária às ${HOUR}:00. Log em $ROOT/data/collector.log"
echo "Testar já:  launchctl kickstart gui/$(id -u)/$LABEL"
