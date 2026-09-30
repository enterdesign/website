# HouseMC – shed & house control centre

One small Python service that runs on a Raspberry Pi (or your PC) and gives you a web GUI on the local
network for:

| Device | How | Notes |
|---|---|---|
| **Sculpfun S9 laser** (GRBL) | USB serial → built-in streamer | Upload G-code from LaserGRBL; the Pi stores and streams it. **Interrupted jobs can be resumed.** |
| **Elegoo Centauri Carbon** | SDCP v3 over WebSocket (`ws://<ip>:3030/websocket`) | Status, temps, progress, pause/resume/cancel, start a file already on the printer. |
| Switches (lights, extractor…) | GPIO via `gpiozero` | Simulated on a PC. |
| The Pi itself | `/sys`, `/proc` | Temperature, load, disk, uptime. |

Adding something new = one file in `housemc/devices/` with a `@register("kind")` class plus a line in the
config (see `switch.py`, ~30 lines). The GUI gets a card by adding a builder to `web/index.html`
(unknown kinds fall back to a generic JSON card, so new devices show up immediately).

## Try it now, no hardware

```
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m housemc --config config.sim.yaml        # open http://localhost:8080
pytest                                             # full test suite
```
`config.sim.yaml` starts a **GRBL simulator** and an **Elegoo/SDCP printer simulator** inside the same
process and points the real drivers at them, so the same code path runs as on the Pi.
Try: upload a `.gcode`, Start, then Ctrl-C the app mid-job and start it again → the job shows
**interrupted**; press **Resume**.

## On the Raspberry Pi

```
git clone <repo> && cd housemc && python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt gpiozero lgpio
# edit config.pi.yaml: printer IP, serial port
python -m housemc --config config.pi.yaml         # http://<pi-ip>:8080
```
Run it as a service with systemd: `deploy/housemc.service`. See `docs/HARDWARE.md` for which Pi to buy.

## How laser jobs and resume work

LaserGRBL can't stream to the Pi over the network by itself. Workflow: prepare the job in LaserGRBL,
**File → Save G-code**, upload the file in the HouseMC GUI, press Start. From then on the Pi is in charge
(your PC can be switched off):

* The program is stored (cleaned) on disk; progress (lines acknowledged by GRBL) is checkpointed atomically
  every 0.5 s.
* Streaming uses GRBL's character-counting protocol (never more than 127 unacknowledged bytes), so the
  planner stays full and motion is smooth.
* If the USB link drops, GRBL alarms/resets, or the Pi restarts, the job becomes **interrupted**.
  *Resume* rebuilds the machine state from the lines already executed (units, absolute position, feed,
  laser mode/power), moves there with the laser off, and continues. *Rewind N lines* repeats the last N
  lines to cover moves that were buffered but not yet executed.
* **Before resuming, make sure the workpiece and the work origin haven't moved.** If the S9 was powered
  off, GRBL forgot its position: re-set the origin exactly as before (the S9 has no homing switches).

## Debug trace

Click **🐞 Debug** in the header for a live trace: every GUI command with its result and timing, the raw
G-code sent to / received from GRBL, the SDCP messages to / from the printer, connection up/down events and
safety-rule actions. Filter by device, kind or text; *Download* saves the trace. Status polling is hidden by
default (tick *polling* to see it). It is also written to `<data_dir>/debug.log` (rotating, 3 × 2 MB), so
you can inspect a session after the fact.

## Safety rules (abort on USB drop)

`safety_rules` in the config react to a device losing its connection while busy. Shipped rule: if the
laser's USB link drops during a job, the printer print is cancelled and a red alert appears in the GUI
(retried for ~7 s; if it still fails the alert says to do it manually). Unplugging an idle laser does nothing.
Limits: a dropped link can't stop the *laser* itself; GRBL finishes its buffered moves (about a second)
and the job is saved as interrupted. Only a physical e-stop cuts power instantly.

## Honest status / caveats

* GRBL streaming, job persistence/resume, the printer driver and the GUI are tested against the
  simulators only. The simulators follow the GRBL 1.1 and community SDCP docs, but **the real S9 and printer
  are untested**; expect small fixes on first contact (especially the SDCP start-print payload and file-list format).
* I assumed "Elegoo Carbon" = **Centauri Carbon**. Other Elegoo printers use different SDCP command codes.
* No login: keep it on your LAN (don't port-forward). Add auth / a reverse proxy before exposing it.
* Possible next step: a TCP "spool" port so LaserGRBL can connect directly (Telnet mode) and have its
  output captured as a job.
