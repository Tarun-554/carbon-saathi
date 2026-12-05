import pytest
from fastapi.testclient import TestClient

import app as webapp


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("CARBON_DEMO_MODE", "1")
    return TestClient(webapp.app)


def test_index_config_and_factors(client):
    assert "Carbon Saathi" in client.get("/").text
    cfg = client.get("/api/config").json()
    assert cfg["demo_mode"] is True
    assert {s["id"] for s in cfg["samples"]} == {"electricity_bill", "kirana_receipt", "restaurant_bill"}
    f = client.get("/api/factors").json()
    assert {"cea", "ipcc", "poore"} <= set(f["sources"])


@pytest.mark.parametrize("sample_id", ["electricity_bill", "kirana_receipt", "restaurant_bill"])
def test_demo_analyze(client, sample_id):
    r = client.post("/api/analyze", data={"sample_id": sample_id})
    assert r.status_code == 200, r.text
    fp = r.json()["footprint"]
    assert fp["total_kg_co2e"] > 0 and fp["swaps"]


def test_demo_mode_refuses_own_bills(client):
    assert client.post("/api/analyze", data={"text": "Rice 5 kg"}).status_code == 400


def test_missing_input_and_bad_file(client):
    assert client.post("/api/analyze", data={}).status_code == 400
    r = client.post("/api/analyze", files={"file": ("x.zip", b"PK", "application/zip")})
    assert r.status_code == 400
