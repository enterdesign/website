import asyncio
import time

import pytest

from housemc.devices.grbl_jobs import JobStore, clean_gcode, resume_prelude, GcodeError
from housemc.devices.grbl_link import GrblController
from housemc.sim.grbl_sim import serve

PORT = 18023


def program(n=120):
    """A square-ish engraving with S/F modal state and comments."""
    lines = ["; test", "G21", "G90", "M4", "G0 X0 Y0", "G1 F6000 S0"]
    for i in range(n):
        x, y = (i % 20) * 2, (i // 20) * 2
        lines.append(f"G1 X{x} Y{y} S{500 + i % 3}")
    lines.append("M5")
    return "\n".join(lines)


async def wait_for(cond, timeout=15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("timeout")


@pytest.fixture
async def rig(tmp_path):
    srv = await serve("127.0.0.1", PORT, speed=200)
    ctl = GrblController(f"socket://127.0.0.1:{PORT}", JobStore(tmp_path), lambda s: None,
                         poll=0.05, reconnect=0.1)
    ctl.start()
    await wait_for(lambda: ctl.machine["state"] == "Idle")
    yield srv, ctl, tmp_path
    ctl.stop()
    await srv.aclose()


def test_clean_gcode():
    assert clean_gcode("; c\nG1 X1 Y2 (hi) S500\n\n%\n") == ["G1X1Y2S500"]
    with pytest.raises(GcodeError):
        clean_gcode("G1" + "X1" * 60)


def test_resume_prelude_restores_modal_state():
    cmds, warn = resume_prelude(["G21", "G90", "M4", "G1F6000S0", "G1X10Y4S800", "G1X12"])
    assert cmds == ["G21", "G90", "M5", "G0X12Y4", "G1F6000", "M4S800"] and not warn
    cmds, _ = resume_prelude(["G91", "G0X5Y5", "G0X5"])
    assert "G0X10Y5" in cmds


async def test_full_job_streams_within_rx_buffer(rig):
    srv, ctl, tmp = rig
    job = ctl.submit(ctl.add_job, "sq.gcode", program()).result()
    ctl.submit(ctl.cmd_job_start, job.id).result()
    await wait_for(lambda: ctl.job.state == "done")
    assert ctl.job.acked == job.total
    assert srv.sim.max_rx <= 127
    assert len([l for l in srv.sim.executed if l.startswith("G1X")]) == 120
    await wait_for(lambda: ctl.store.get(job.id).state == "done")


async def test_link_loss_then_resume_covers_every_line(rig):
    srv, ctl, tmp = rig
    sim = srv.sim
    job = ctl.submit(ctl.add_job, "sq.gcode", program(300)).result()
    ctl.submit(ctl.cmd_job_start, job.id).result()
    await wait_for(lambda: ctl.job.acked > 100)
    sim.drop_clients()                                   # cable pulled mid-job
    await wait_for(lambda: ctl.store.get(job.id).state == "interrupted")   # persisted, not just in memory
    saved = ctl.store.get(job.id)
    assert saved.state == "interrupted" and 0 < saved.acked < saved.total
    sim.planner.clear(); sim.mode = "Idle"              # worst case: buffered moves lost
    await wait_for(lambda: ctl.connected and ctl.machine["state"] == "Idle")
    res = ctl.submit(ctl.cmd_job_start, job.id, False, 20).result()   # rewind 20 lines
    assert res["start_line"] == saved.acked - 20 + 1
    await wait_for(lambda: ctl.job.state == "done")
    lines = ctl.store.lines(job.id)
    missing = [l for l in lines if l.startswith("G1X") and l not in sim.executed]
    assert not missing
    assert sim.pos[0] == 38 and sim.pos[1] == 28        # ends where the program ends


async def test_restart_marks_running_job_interrupted(tmp_path):
    store = JobStore(tmp_path)
    job = store.add("a", "G1X1")
    job.state, job.acked = "running", 0
    store.save(job)
    assert [j.id for j in JobStore(tmp_path).recover()] == [job.id]
    assert JobStore(tmp_path).get(job.id).state == "interrupted"


async def test_pause_resume_stop(rig):
    srv, ctl, _ = rig
    srv.sim.speed = 2
    job = ctl.submit(ctl.add_job, "p", program(200)).result()
    ctl.submit(ctl.cmd_job_start, job.id).result()
    await wait_for(lambda: ctl.job.acked > 5)
    ctl.submit(ctl.cmd_job_pause).result()
    await wait_for(lambda: ctl.machine["state"] == "Hold")
    ctl.submit(ctl.cmd_job_resume).result()
    await wait_for(lambda: ctl.machine["state"] == "Run")
    ctl.submit(ctl.cmd_job_stop).result()
    await wait_for(lambda: ctl.machine["state"] == "Idle")
    assert ctl.job.state == "cancelled"
