#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/skadi-round"
SERVICE_FILE="/etc/systemd/system/skadi-round.service"
UDEV_FILE="/etc/udev/rules.d/99-skadi-round.rules"
LANGUAGE="${SKADI_LANG:-}"

banner() {
  cat <<'ART'
        _______   _____.__         
__  _  _\   _  \_/ ____\  | ___.__.
\ \/ \/ /  /_\  \   __\|  |<   |  |
 \     /\  \_/   \  |  |  |_\___  |
  \/\_/  \_____  /__|  |____/ ____|
               \/           \/     

        Skadi Round 240 Linux service installer
ART
}

choose_language() {
  if [[ -n "${LANGUAGE}" ]]; then
    return
  fi

  echo
  echo "Dil / Language"
  echo "  1) Turkce"
  echo "  2) English"
  read -r -p "Secim / Choice [1]: " choice
  case "${choice:-1}" in
    2|en|EN|english|English) LANGUAGE="en" ;;
    *) LANGUAGE="tr" ;;
  esac
}

msg() {
  local tr="$1"
  local en="$2"
  if [[ "${LANGUAGE}" == "en" ]]; then
    echo "${en}"
  else
    echo "${tr}"
  fi
}

die() {
  msg "$1" "$2" >&2
  exit 1
}

banner
choose_language

if [[ "${EUID}" -ne 0 ]]; then
  die "Root olarak calistir: sudo ./install.sh" "Please run as root: sudo ./install.sh"
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

install_packages() {
  if command -v apt-get >/dev/null 2>&1; then
    apt-get update
    apt-get install -y python3 python3-venv python3-pip lm-sensors libhidapi-hidraw0 libhidapi-libusb0
  elif command -v dnf >/dev/null 2>&1; then
    dnf install -y python3 python3-pip lm_sensors hidapi
  elif command -v pacman >/dev/null 2>&1; then
    pacman -Sy --needed --noconfirm python python-pip lm_sensors hidapi
  elif command -v zypper >/dev/null 2>&1; then
    zypper --non-interactive install python3 python3-pip sensors hidapi
  else
    die "Paket yoneticisi desteklenmiyor. python3, pip, lm-sensors ve hidapi kurup tekrar calistir." "Unsupported package manager. Install python3, pip, lm-sensors, and hidapi manually, then rerun."
  fi
}

msg "Sistem paketleri kuruluyor..." "Installing system packages..."
install_packages

msg "Skadi Round servis dosyalari kuruluyor..." "Installing Skadi Round service files..."
install -d -m 0755 "${APP_DIR}"
install -m 0755 "${SCRIPT_DIR}/skadi-round.py" "${APP_DIR}/skadi-round.py"
install -m 0644 "${SCRIPT_DIR}/requirements.txt" "${APP_DIR}/requirements.txt"

python3 -m venv "${APP_DIR}/venv"
"${APP_DIR}/venv/bin/python" -m pip install --upgrade pip
"${APP_DIR}/venv/bin/python" -m pip install -r "${APP_DIR}/requirements.txt"

install -m 0644 "${SCRIPT_DIR}/skadi-round.service" "${SERVICE_FILE}"

cat > "${UDEV_FILE}" <<'RULE'
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="aa88", ATTRS{idProduct}=="8666", MODE="0660", TAG+="uaccess"
RULE

msg "udev ve systemd yenileniyor..." "Reloading udev and systemd..."
udevadm control --reload-rules || true
udevadm trigger || true
systemctl daemon-reload

msg "Sensor modulleri yuklenmeye calisiliyor..." "Trying sensor module auto-load..."
modprobe k10temp 2>/dev/null || true
modprobe amdgpu 2>/dev/null || true
modprobe nct6683 2>/dev/null || true
modprobe nct6687 2>/dev/null || true

if command -v sensors-detect >/dev/null 2>&1; then
  yes | sensors-detect --auto >/dev/null 2>&1 || true
fi

msg "Servis etkinlestiriliyor ve baslatiliyor..." "Enabling and starting service..."
systemctl enable --now skadi-round.service

echo
msg "Kurulum tamam. Kullanabilecegin komutlar:" "Installed. Useful commands:"
echo "  sudo systemctl status skadi-round.service"
echo "  sudo journalctl -u skadi-round.service -f"
echo "  sudo systemctl restart skadi-round.service"
echo
msg "Skadi Round artik acilista otomatik calisacak." "Skadi Round will now start automatically on boot."
