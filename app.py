"""Carbon Saathi web app.

Run:  uvicorn app:app --reload   then open http://localhost:8000
Demo: CARBON_DEMO_MODE=1 uvicorn app:app   (no API key, built-in samples only)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Optional

import anthropic
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from carbon import factors, reader
from carbon.prompts import LANGUAGES
from carbon.reader import Bill, ReaderError
from carbon.samples import SAMPLES, example_footprint, sample_bill

STATIC = Path(__file__).resolve().parent / "static"


def demo_mode() -> bool:
    return os.environ.get("CARBON_DEMO_MODE", "0") == "1"


app = FastAPI(title="Carbon Saathi")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _api_error(exc: Exception) -> HTTPException:
    no_creds = "No Claude API credentials. Run `ant auth login` or set ANTHROPIC_API_KEY, or start with CARBON_DEMO_MODE=1."
    if isinstance(exc, ReaderError):
        return HTTPException(400, str(exc))
    if isinstance(exc, anthropic.AuthenticationError):
        return HTTPException(503, no_creds)
    if isinstance(exc, anthropic.RateLimitError):
        return HTTPException(429, "Too many requests right now. Please wait a minute and try again.")
    if isinstance(exc, anthropic.APIConnectionError):
        return HTTPException(502, "Could not reach the Claude API. Check your internet connection.")
    if isinstance(exc, anthropic.APIStatusError):
        return HTTPException(502, f"The Claude API returned an error: {exc.message}")
    if isinstance(exc, TypeError) and "auth" in str(exc).lower():
        return HTTPException(503, no_creds)
    raise exc


def _media_type(file: UploadFile) -> str:
    media_type = (file.content_type or "").split(";")[0]
    if media_type in ("", "application/octet-stream"):
        name = (file.filename or "").lower()
        for ext, mt in ((".pdf", "application/pdf"), (".jpg", "image/jpeg"), (".jpeg", "image/jpeg"),
                        (".png", "image/png"), (".webp", "image/webp"), (".txt", "text/plain")):
            if name.endswith(ext):
                return mt
    return media_type


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config() -> Dict:
    return {
        "demo_mode": demo_mode(),
        "model": reader.MODEL,
        "languages": [{"code": k, "name": v.split(" (")[0]} for k, v in LANGUAGES.items()],
        "samples": [{"id": k, "title": v} for k, v in SAMPLES.items()],
    }


@app.get("/api/factors")
def get_factors() -> Dict:
    return {
        "factors": [
            {"key": f.key, "label": f.label, "category": f.category, "unit": f.unit,
             "kg_co2e_per_unit": f.kg_co2e_per_unit, "source": f.source, "note": f.note}
            for f in factors.FACTORS.values()
        ],
        "sources": factors.SOURCES,
    }


@app.get("/api/samples/{sample_id}")
def get_sample(sample_id: str) -> Dict:
    try:
        bill = sample_bill(sample_id)
    except KeyError:
        raise HTTPException(404, "Unknown sample")
    return {"id": sample_id, "title": SAMPLES[sample_id], "text": bill.text}


@app.post("/api/analyze")
async def analyze(
    lang: str = Form("en"),
    text: str = Form(""),
    sample_id: str = Form(""),
    file: Optional[UploadFile] = File(None),
) -> Dict:
    if lang not in LANGUAGES:
        lang = "en"
    if sample_id:
        try:
            bill = sample_bill(sample_id)
        except KeyError:
            raise HTTPException(404, "Unknown sample")
    elif file is not None and file.filename:
        bill = Bill(_media_type(file), await file.read(), file.filename)
    elif text.strip():
        bill = Bill.from_text(text)
    else:
        raise HTTPException(400, "Upload a photo of a bill, paste its text, or pick a sample.")

    try:
        bill.validate()
    except ReaderError as exc:
        raise HTTPException(400, str(exc))

    if demo_mode():
        fp = example_footprint(sample_id) if sample_id else None
        if fp is None:
            raise HTTPException(400, "Demo mode only works with the built-in samples. Add an API key to read your own bills.")
    else:
        try:
            fp = reader.analyze(bill, lang)
        except Exception as exc:  # noqa: BLE001 - mapped to a friendly HTTP error
            raise _api_error(exc)

    return {"footprint": fp.model_dump(), "demo": demo_mode()}
