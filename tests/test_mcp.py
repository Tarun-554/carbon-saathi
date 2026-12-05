import asyncio

import pytest

import mcp_server
from carbon.reader import ReaderError


def test_tools_registered():
    names = {t.name for t in asyncio.run(mcp_server.server.list_tools())}
    assert {"analyze_bill", "estimate_footprint", "list_emission_factors"} <= names


def test_estimate_footprint_needs_no_model():
    out = mcp_server.estimate_footprint("lpg", 14.2)
    assert "42.39 kg CO2e" in out and "IPCC" in out
    assert "Unknown factor" in mcp_server.estimate_footprint("unobtainium", 1)


def test_load():
    assert mcp_server._load(text="Rice 5 kg").text == "Rice 5 kg"
    with pytest.raises(ReaderError):
        mcp_server._load(path="/no/such/bill.jpg")
