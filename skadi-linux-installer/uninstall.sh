#!/usr/bin/env bash
set -euo pipefail

cat <<'ART'
w0fly :: Skadi Round 240 Linux service uninstaller
ART

if [[ "${EUID}" -ne 0 ]]; then
  echo "Root olarak calistir / Please run as root: sudo ./uninstall.sh"
  exit 1
fi

systemctl disable --now skadi-round.service 2>/dev/null || true
rm -f /etc/systemd/system/skadi-round.service
rm -f /etc/udev/rules.d/99-skadi-round.rules
rm -rf /opt/skadi-round
systemctl daemon-reload
udevadm control --reload-rules 2>/dev/null || true

echo "Skadi Round servisi kaldirildi. / Skadi Round service removed."
