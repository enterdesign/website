import json

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import info


def test_ui_gets_snapshot_and_select(sess):
    app = create_app(sess)
    with TestClient(app) as c:
        assert c.get("/health").json()["source"] == "demo"
        with c.websocket_connect("/ui") as ui:
            first = json.loads(ui.receive_text())
            assert first["type"] == "snapshot" and first["active"] is None and first["provisional"] is True
            ui.send_text(json.dumps({"type": "select_comp", "id": "encore-fast8"}))
            snap = json.loads(ui.receive_text())
            assert snap["active"] == "encore-fast8" and snap["provisional"] is False
            with c.websocket_connect("/ingest") as ing:
                ing.send_text(json.dumps(info("gold", "33")))
                while True:
                    snap = json.loads(ui.receive_text())
                    if snap["match"]["gold"] == 33:
                        break
            ui.send_text(json.dumps({"type": "select_comp", "id": "nope"}))  # ignorowane
