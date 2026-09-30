import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from housemc.app import create_app
from housemc.core.device import Context
from housemc.devices.sdcp_printer import SdcpPrinter, normalise
from housemc.sim.sdcp_sim import serve


async def wait_for(cond, timeout=10):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("timeout")


def test_normalise_maps_status_codes():
    s = normalise({"TempOfNozzle": 200.4, "PrintInfo": {"Status": 13, "CurrentLayer": 10,
                                                        "TotalLayer": 100, "Progress": 10}})
    assert s["print_state"] == "printing" and s["nozzle"] == 200.4 and s["total_layers"] == 100


async def test_printer_full_cycle(tmp_path):
    srv = await serve("127.0.0.1", 13031, speed=20)
    ctx = Context(asyncio.get_running_loop(), tmp_path, lambda n, s: None)
    dev = SdcpPrinter("p", {"host": "127.0.0.1", "port": 13031, "poll": 1}, ctx)
    await dev.start()
    try:
        await wait_for(lambda: dev.state.get("print_state") == "idle")
        assert dev.state["model"].startswith("Centauri")
        files = await dev.command("list_files", {})
        assert files[0]["name"].endswith(".gcode")
        await dev.command("start", {"filename": "/local/benchy.gcode"})
        await wait_for(lambda: dev.state["print_state"] == "printing")
        await dev.command("pause", {})
        await wait_for(lambda: dev.state["print_state"] == "paused")
        await dev.command("resume", {})
        await wait_for(lambda: dev.state["print_state"] == "printing" and dev.state["nozzle"] > 30)
        await dev.command("cancel", {})
        await wait_for(lambda: dev.state["print_state"] == "idle")
    finally:
        await dev.stop()
        await srv.aclose()


async def test_printer_reconnects(tmp_path):
    ctx = Context(asyncio.get_running_loop(), tmp_path, lambda n, s: None)
    dev = SdcpPrinter("p", {"host": "127.0.0.1", "port": 13032}, ctx)
    await dev.start()
    try:
        await asyncio.sleep(0.3)
        assert dev.state["print_state"] == "offline"          # printer switched off
        srv = await serve("127.0.0.1", 13032)
        await wait_for(lambda: dev.state.get("print_state") == "idle", timeout=6)
        await srv.aclose()
    finally:
        await dev.stop()


def test_api_end_to_end(tmp_path):
    cfg = {"data_dir": str(tmp_path),
           "simulators": [{"kind": "grbl", "port": 18024, "options": {"speed": 200}}],
           "devices": [{"name": "laser", "kind": "grbl", "port": "socket://127.0.0.1:18024"},
                       {"name": "lamp", "kind": "switch", "pin": 1},
                       {"name": "pi", "kind": "system"}]}
    with TestClient(create_app(config=cfg)) as c:
        with c.websocket_connect("/ws") as ws:
            snap = ws.receive_json()
            assert snap["type"] == "snapshot" and set(snap["devices"]) == {"laser", "lamp", "pi"}
            assert c.post("/api/devices/lamp/command", json={"action": "toggle"}).status_code == 200
            got = []
            for _ in range(20):
                m = ws.receive_json()
                if m["device"] == "lamp":
                    got.append(m["state"]["on"]); break
            assert got == [True]
        assert c.post("/api/devices/lamp/command", json={"action": "explode"}).status_code == 400
        assert c.post("/api/devices/nope/command", json={"action": "on"}).status_code == 404
        # upload a program and run it through the whole stack
        for _ in range(100):
            if c.get("/api/devices").json()["laser"]["state"].get("machine", {}).get("state") == "Idle":
                break
            time.sleep(0.05)
        gcode = "G21\nG90\nM4\nG0X0Y0\n" + "\n".join(f"G1X{i}Y{i}F3000S300" for i in range(1, 30)) + "\nM5\n"
        r = c.post("/api/devices/laser/upload?filename=t.gcode", content=gcode)
        assert r.status_code == 200
        job = r.json()["result"]
        assert c.post("/api/devices/laser/command",
                      json={"action": "job_start", "params": {"job_id": job["id"]}}).status_code == 200
        for _ in range(200):
            j = c.get("/api/devices").json()["laser"]["state"]["job"]
            if j["state"] == "done":
                break
            time.sleep(0.05)
        assert j["state"] == "done" and j["percent"] == 100.0
        assert c.post("/api/devices/laser/upload?filename=bad.gcode", content="G1" + "X1" * 60
                      ).status_code == 400


async def _rig(tmp_path, gport, pport):
    from housemc.core.manager import Manager
    cfg = {"data_dir": str(tmp_path),
           "simulators": [{"kind": "grbl", "port": gport, "options": {"speed": 3}},
                          {"kind": "sdcp", "port": pport, "options": {"speed": 5}}],
           "safety_rules": [{"name": "usb", "when": {"device": "laser", "event": "disconnected"},
                             "then": [{"device": "printer", "action": "cancel"}]}],
           "devices": [{"name": "laser", "kind": "grbl", "port": f"socket://127.0.0.1:{gport}"},
                       {"name": "printer", "kind": "sdcp", "host": "127.0.0.1", "port": pport}]}
    mgr = Manager(cfg, asyncio.get_running_loop())
    await mgr.start()
    await wait_for(lambda: mgr.devices["laser"].state.get("machine", {}).get("state") == "Idle"
                   and mgr.devices["printer"].state.get("print_state") == "idle")
    return mgr


async def test_usb_drop_during_job_cancels_print(tmp_path):
    mgr = await _rig(tmp_path, 18025, 13033)
    try:
        laser, printer = mgr.devices["laser"], mgr.devices["printer"]
        await printer.command("start", {"filename": "/local/benchy.gcode"})
        await wait_for(lambda: printer.state["print_state"] == "printing")
        job = await laser.upload("a.gcode", ("G21\nG90\nM4\n" + "\n".join(
            f"G1X{i}Y0F300S100" for i in range(1, 200)) + "\nM5\n").encode())
        await laser.command("job_start", {"job_id": job["id"]})
        await wait_for(lambda: laser.state["job"]["state"] == "running")
        mgr._sim_servers[0].sim.drop_clients()                    # USB cable pulled
        await wait_for(lambda: printer.state["print_state"] == "idle", timeout=8)
        assert any("safety rule" in a["text"].lower() for a in mgr.alerts)
    finally:
        await mgr.stop()


async def test_usb_drop_while_idle_does_not_cancel_print(tmp_path):
    mgr = await _rig(tmp_path, 18026, 13034)
    try:
        printer = mgr.devices["printer"]
        await printer.command("start", {"filename": "/local/benchy.gcode"})
        await wait_for(lambda: printer.state["print_state"] == "printing")
        mgr._sim_servers[0].sim.drop_clients()                    # laser idle -> ignore
        await asyncio.sleep(2.5)
        assert printer.state["print_state"] == "printing" and not mgr.alerts
    finally:
        await mgr.stop()


async def test_debug_trace_records_commands_and_raw_traffic(tmp_path):
    mgr = await _rig(tmp_path, 18027, 13035)
    try:
        await mgr.execute("laser", "send_line", {"line": "g4 p0"})
        with pytest.raises(Exception):
            await mgr.execute("printer", "start", {})               # missing filename -> error traced
        await wait_for(lambda: any(e["kind"] == "rx" and e["text"] == "ok" for e in mgr.debug.entries()))
        ents = mgr.debug.entries()
        texts = [(e["dev"], e["kind"], e["text"]) for e in ents]
        assert ("laser", "tx", "G4 P0") in texts, [t for t in texts if t[0] == "laser" and t[1] != "poll"]
        assert any(d == "laser" and k == "cmd" and "send_line" in t for d, k, t in texts)
        assert any(d == "printer" and k == "error" and "filename required" in t for d, k, t in texts)
        assert any(k == "poll" for _, k, _ in texts)                  # status polling is traced as 'poll'
        assert any(d == "printer" and k == "poll" and "TempOfNozzle" in t for d, k, t in texts)
        assert "G4 P0" in mgr.debug.as_text()
        assert "G4 P0" in (tmp_path / "debug.log").read_text()          # persisted for later sessions
    finally:
        await mgr.stop()
