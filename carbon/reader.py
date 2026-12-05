"""Talks to the Claude API: read a bill (vision + structured outputs), then suggest swaps."""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from typing import List, Optional

import anthropic

from . import calculator
from .prompts import READ_SYSTEM, SWAP_SYSTEM, language_instruction
from .schema import BillExtraction, Footprint, SwapPlan

MODEL = os.environ.get("CARBON_MODEL", "claude-opus-5-5")
# If a safety classifier declines a request, the API retries it on a
# suitable fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

PDF_TYPES = {"application/pdf"}
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
TEXT_TYPES = {"text/plain", "text/markdown"}
MAX_BYTES = 30 * 1024 * 1024  # the API accepts requests up to 32 MB


class ReaderError(Exception):
    """A problem worth showing to the user as-is."""


@dataclass
class Bill:
    """A bill the user gave us: a photo, a PDF, or pasted text."""

    media_type: str
    data: bytes
    name: str = "bill"

    @classmethod
    def from_text(cls, text: str, name: str = "pasted bill") -> "Bill":
        return cls("text/plain", text.encode("utf-8"), name)

    @property
    def text(self) -> Optional[str]:
        if self.media_type in TEXT_TYPES:
            return self.data.decode("utf-8", errors="replace")
        return None

    def validate(self) -> None:
        if not self.data:
            raise ReaderError("The bill is empty.")
        if len(self.data) > MAX_BYTES:
            raise ReaderError("The file is larger than 30 MB. Try a smaller photo.")
        if self.media_type not in PDF_TYPES | IMAGE_TYPES | TEXT_TYPES:
            raise ReaderError(
                f"Unsupported file type {self.media_type!r}. Upload a photo (JPG, PNG, WEBP), a PDF or paste the text."
            )

    def to_block(self) -> dict:
        if self.media_type in PDF_TYPES:
            return {"type": "document", "title": self.name, "source": {
                "type": "base64", "media_type": "application/pdf",
                "data": base64.standard_b64encode(self.data).decode("ascii")}}
        if self.media_type in IMAGE_TYPES:
            return {"type": "image", "source": {
                "type": "base64", "media_type": self.media_type,
                "data": base64.standard_b64encode(self.data).decode("ascii")}}
        return {"type": "document", "title": self.name,
                "source": {"type": "text", "media_type": "text/plain", "data": self.text or ""}}


def _client() -> anthropic.Anthropic:
    # Credentials come from ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic()


def _check_stop(message) -> None:
    if message.stop_reason == "refusal":
        raise ReaderError("Claude could not help with this image.")
    if message.stop_reason == "max_tokens":
        raise ReaderError("The answer was too long and got cut off. Try a shorter bill.")


def _structured(system: str, content: List[dict], output_format, effort: str, client=None):
    client = client or _client()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=32000,
        system=system,
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        output_format=output_format,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        messages=[{"role": "user", "content": content}],
    ) as stream:
        message = stream.get_final_message()
    _check_stop(message)
    parsed = message.parsed_output
    if parsed is None:
        raise ReaderError("Claude's answer could not be read. Please try again.")
    return parsed


def read_bill(bill: Bill, client=None) -> BillExtraction:
    """Step 1: read every line of the bill and map it to an emission factor."""
    bill.validate()
    content = [bill.to_block(), {"type": "text", "text": "Read this bill line by line."}]
    return _structured(READ_SYSTEM, content, BillExtraction, "high", client)


def suggest_swaps(fp: Footprint, lang: str = "en", client=None) -> SwapPlan:
    """Step 2: suggest cheaper, greener swaps for what is on the bill."""
    summary = fp.model_dump_json(include={"bill", "lines", "total_kg_co2e", "by_category", "tariff_inr_per_kwh"}, indent=1)
    content = [{"type": "text", "text": (
        f"Here is the bill and its computed footprint:\n{summary}\n\n"
        "Suggest swaps for the next bill period. " + language_instruction(lang)
    )}]
    return _structured(SWAP_SYSTEM, content, SwapPlan, "medium", client)


def analyze(bill: Bill, lang: str = "en", client=None) -> Footprint:
    """Read a bill, compute its footprint from the factor table, and add swaps."""
    extraction = read_bill(bill, client)
    fp = calculator.compute(extraction)
    if not fp.lines:
        return fp
    plan = suggest_swaps(fp, lang, client)
    return calculator.apply_swaps(fp, plan)
