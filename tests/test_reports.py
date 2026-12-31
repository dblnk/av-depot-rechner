from dataclasses import replace
import json
from pathlib import Path
import shutil
import subprocess

from fastapi.testclient import TestClient
import pytest

from app import main


@pytest.mark.parametrize("mode,nominal", [("plan", False), ("annuity", True), ("break", False)])
def test_pdf_reports_use_completed_results_and_restore_chart_state(monkeypatch, mode, nominal):
    if not shutil.which("node"):
        pytest.skip("Node.js is required for the report checks")
    # Exercise the response schema without paying for 10,000 paths per fixture.
    original_simulate = main.simulate
    monkeypatch.setattr(main, "simulate", lambda p, *args, **kwargs: original_simulate(replace(p, paths=30), *args, **kwargs))
    client = TestClient(main.app)
    query = main.Query(age=60, mode=mode, nominal=nominal, gig=500, health="pkv", has_children=True)
    response = client.post("/api/simulate", json=query.model_dump())
    assert response.status_code == 200
    explore = client.post("/api/explore", json=query.model_dump())
    assert explore.status_code == 200
    payload = dict(params=query.model_dump(), simulation=response.json(), exploration=explore.json(),
                   version=client.get("/api/defaults").json()["calculator_version"])
    checked = subprocess.run(["node", str(Path(__file__).with_name("check_reports.cjs"))],
                             input=json.dumps(payload), text=True, capture_output=True)
    assert checked.returncode == 0, checked.stdout + checked.stderr


def test_report_script_is_served():
    response = TestClient(main.app).get("/reports.js")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert "const ReportDocument=" in response.text
