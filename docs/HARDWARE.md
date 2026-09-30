# Which Raspberry Pi?

The workload is light: one USB-serial stream at 115200 baud, one WebSocket to the printer, a small web
server. CPU is never the constraint; **reliability, networking and headroom for future add-ons** are.

| Option | Verdict |
|---|---|
| **Raspberry Pi 5, 4 GB** (recommended) | Plenty of headroom for cameras (printer + laser view), Home Assistant / MQTT add-ons later. Add the official active cooler and a good 27 W PSU. |
| Raspberry Pi 4 Model B, 2 GB | Fully sufficient for everything in this repo and cheaper. Pick this if you don't plan cameras/AI. |
| Pi 3B+ / Zero 2 W | Would run it, but no headroom; Wi-Fi on a Zero is weak for a detached shed. Not recommended. |

## Shed-specific advice

* **Network:** the shed is detached, so this matters most. Best: an Ethernet run (outdoor-rated cable or
  powerline adapters). Otherwise put a Wi-Fi access point/mesh node near the shed. The Pi keeps working when the
  link drops (jobs live on the Pi), but you can't reach the GUI.
* **Storage:** SD cards wear out from constant writes. Use a *high-endurance* card or, better, boot from a
  small USB SSD. HouseMC checkpoints job progress about twice a second while a job runs.
* **Power:** give the Pi its own supply. A small UPS HAT is nice, not essential: jobs are checkpointed and resumable.
* **Dust/heat/fumes:** use a case, away from the engraver's fumes and the laser's line of sight.
* **Fix the printer's IP** (DHCP reservation in the router) and the laser's USB port
  (`/dev/serial/by-id/...`), so the config never breaks.
* **Safety is not software.** Wire a physical e-stop (cuts machine power), use a fume extractor and a
  smoke/flame detector. The GUI is a convenience, never the safety system. GPIO can switch lights/extractor/
  air-assist, but through a proper relay board, not a bare pin.

## Software prerequisites on the Pi

```
sudo apt install python3-venv git
sudo usermod -aG dialout $USER     # access to /dev/ttyUSB0 (CH340 chip on the S9)
```
