# Gamepower Skadi Round 240 Linux Installer

```text
              _     _ _   ____                       _
__      _____| |__ | | | / ___|  ___ __ _  __| (_) ___
\ \ /\ / / _ \ '_ \| | | \___ \ / __/ _` |/ _` | |/ _ \
 \ V  V /  __/ |_) | | |  ___) | (_| (_| | (_| | |  __/
  \_/\_/ \___|_.__/|_|_| |____/ \___\__,_|\__,_|_|\___|

        w0fly :: Skadi Round 240 Linux service installer
```

## Turkce

Gamepower Skadi Round 240'in USB HID ekrani icin Linux servisidir. Sistemden CPU/GPU sicakligi, CPU/GPU kullanim orani, RAM kullanim orani ve fan RPM degerlerini okuyup ekrana gonderir.

Desteklenen cihaz kimligi:

- `VID_AA88`
- `PID_8666`

### Kurulum

Bu klasoru USB bellege kopyala, Linux'ta ac ve calistir:

```bash
cd skadi-linux-installer
sudo chmod +x install.sh uninstall.sh skadi-round.py
sudo ./install.sh
```

Installer sunlari yapar:

- `/opt/skadi-round/` altina kurar
- Python sanal ortami olusturur
- `hidapi`, `lm-sensors` ve gerekli paketleri kurar
- `systemd` servisini olusturur
- PC acilisinda otomatik baslatir

### Kontrol

```bash
sudo systemctl status skadi-round.service
sudo journalctl -u skadi-round.service -f
```

### Elle Test

```bash
sudo /opt/skadi-round/venv/bin/python /opt/skadi-round/skadi-round.py --once --verbose
sudo /opt/skadi-round/venv/bin/python /opt/skadi-round/skadi-round.py --fixed 55 --once --verbose
```

### Kaldirma

```bash
sudo ./uninstall.sh
```

## English

Linux service for the Gamepower Skadi Round 240 USB HID display. It reads CPU/GPU temperature, CPU/GPU usage, RAM usage, and fan RPM from the system, then sends the live values to the cooler display.

Supported device ID:

- `VID_AA88`
- `PID_8666`

### Install

Copy this folder to a USB drive, open it on Linux, then run:

```bash
cd skadi-linux-installer
sudo chmod +x install.sh uninstall.sh skadi-round.py
sudo ./install.sh
```

The installer:

- installs into `/opt/skadi-round/`
- creates a Python virtual environment
- installs `hidapi`, `lm-sensors`, and required packages
- creates a `systemd` service
- enables automatic startup on boot

### Check

```bash
sudo systemctl status skadi-round.service
sudo journalctl -u skadi-round.service -f
```

### Manual Test

```bash
sudo /opt/skadi-round/venv/bin/python /opt/skadi-round/skadi-round.py --once --verbose
sudo /opt/skadi-round/venv/bin/python /opt/skadi-round/skadi-round.py --fixed 55 --once --verbose
```

### Uninstall

```bash
sudo ./uninstall.sh
```
