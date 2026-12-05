import json
from types import SimpleNamespace

import anthropic
import httpx2 as httpx
import pytest

from carbon import reader
from carbon.reader import Bill, ReaderError
from carbon.samples import example, sample_bill
from carbon.schema import BillExtraction, SwapPlan


class FakeStream:
    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.message


class FakeClient:
    """Returns canned messages in order, so tests need no API key."""

    def __init__(self, *messages):
        self.calls = []
        queue = list(messages)
        outer = self

        class Messages:
            def stream(self, **kwargs):
                outer.calls.append(kwargs)
                return FakeStream(queue.pop(0))

        self.beta = SimpleNamespace(messages=Messages())


def message(parsed=None, stop_reason="end_turn"):
    return SimpleNamespace(parsed_output=parsed, content=[], stop_reason=stop_reason, stop_details=None)


def test_analyze_reads_then_suggests_and_computes():
    extraction, plan = example("kirana_receipt")
    client = FakeClient(message(extraction), message(plan))
    fp = reader.analyze(sample_bill("kirana_receipt"), "hi", client=client)

    read_call, swap_call = client.calls
    assert read_call["output_format"] is BillExtraction
    assert read_call["model"] == "claude-opus-5-5"
    assert read_call["thinking"] == {"type": "adaptive"}
    assert read_call["fallbacks"] == "default"
    assert read_call["messages"][0]["content"][0]["type"] == "document"
    assert swap_call["output_format"] is SwapPlan
    assert "Hindi" in swap_call["messages"][0]["content"][0]["text"]
    assert fp.total_kg_co2e > 0 and fp.swaps


def test_no_lines_skips_swap_step():
    extraction, _ = example("kirana_receipt")
    empty = extraction.model_copy(update={"lines": [], "unreadable": ["Not a bill"]})
    client = FakeClient(message(empty))
    fp = reader.analyze(Bill.from_text("a photo of a cat"), client=client)
    assert len(client.calls) == 1 and fp.total_kg_co2e == 0


def test_image_and_pdf_blocks():
    img = Bill("image/jpeg", b"\xff\xd8fake", "bill.jpg").to_block()
    assert img["type"] == "image" and img["source"]["media_type"] == "image/jpeg"
    pdf = Bill("application/pdf", b"%PDF-1.4", "bill.pdf").to_block()
    assert pdf["type"] == "document" and pdf["source"]["media_type"] == "application/pdf"


def test_refusal_and_bad_files():
    with pytest.raises(ReaderError):
        reader.read_bill(Bill.from_text("x"), client=FakeClient(message(stop_reason="refusal")))
    with pytest.raises(ReaderError):
        Bill("application/zip", b"PK", "x.zip").validate()
    with pytest.raises(ReaderError):
        Bill("image/png", b"", "x.png").validate()


def test_real_sdk_builds_a_valid_request(monkeypatch):
    """Send one request through the real SDK to a fake server and check the JSON it builds."""
    seen = {}

    def handler(request: httpx.Request):
        seen["body"] = json.loads(request.content)
        seen["beta"] = request.headers.get("anthropic-beta", "")
        return httpx.Response(400, json={"type": "error", "error": {"type": "invalid_request_error", "message": "stop"}})

    client = anthropic.Anthropic(api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler)), max_retries=0)
    with pytest.raises(anthropic.BadRequestError):
        reader.read_bill(Bill("image/png", b"\x89PNGfake", "bill.png"), client=client)

    body = seen["body"]
    assert body["model"] == "claude-opus-5-5"
    assert body["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in seen["beta"]
    schema = body["output_config"]["format"]["schema"]
    assert "factor_key" in json.dumps(schema) and "grid_electricity" in json.dumps(schema)
    assert body["messages"][0]["content"][0]["type"] == "image"
