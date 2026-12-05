"""Carbon Saathi as an MCP server.

Add it to Claude Desktop or Claude Code, then ask Claude things like
"What's the carbon footprint of ~/Downloads/dmart-receipt.jpg?" or
"How much CO2 is 3 LPG cylinders a month?"

Claude Code:     claude mcp add carbon-saathi -- python /path/to/carbon-saathi/mcp_server.py
Claude Desktop:  see README.md for the JSON config.
"""

from __future__ import annotations

import mimetypes
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from carbon import calculator, factors, reader
from carbon.prompts import LANGUAGES
from carbon.reader import Bill, ReaderError
from carbon.samples import SAMPLES, sample_bill

server = MCPServer(
    name="carbon-saathi",
    instructions=(
        "Tools to estimate the carbon footprint of Indian bills and receipts (electricity, groceries, LPG, "
        "fuel, restaurants) from published emission factors, and to suggest cheaper, greener swaps. "
        "Use estimate_footprint for single items when you already know the quantity; it never calls a model. "
        f"Language codes: {', '.join(LANGUAGES)}."
    ),
)


def _load(path: str = "", text: str = "") -> Bill:
    if path:
        p = Path(path).expanduser()
        if not p.is_file():
            raise ReaderError(f"File not found: {p}")
        return Bill(mimetypes.guess_type(p.name)[0] or "application/octet-stream", p.read_bytes(), p.name)
    if text.strip():
        return Bill.from_text(text)
    raise ReaderError("Give either a file path or the bill text.")


@server.tool()
def analyze_bill(path: str = "", text: str = "", language: str = "en") -> str:
    """Read a bill or receipt and return its carbon footprint with greener swaps.

    Claude reads each line and picks an emission factor; the footprint and
    savings are computed from published factors (CEA, IPCC, Poore & Nemecek).

    Args:
        path: Local path to a photo (JPG/PNG/WEBP), PDF or .txt of the bill.
        text: The bill text, if there is no file.
        language: en, hi, hinglish, bn, ta, te or mr.
    """
    fp = reader.analyze(_load(path, text), language)
    return calculator.footprint_to_markdown(fp)


@server.tool()
def estimate_footprint(factor_key: str, quantity: float) -> str:
    """Carbon footprint of a known quantity of one thing, from the factor table. No AI involved.

    Args:
        factor_key: One of the keys from list_emission_factors, e.g. grid_electricity, lpg, petrol, rice, mutton.
        quantity: Amount in that factor's unit (kWh, kg or L). An LPG cylinder is 14.2 kg.
    """
    if factor_key not in factors.FACTORS:
        return f"Unknown factor {factor_key!r}. Use list_emission_factors to see the keys."
    f = factors.FACTORS[factor_key]
    kg = quantity * f.kg_co2e_per_unit
    return (
        f"{quantity:g} {f.unit} of {f.label} = {kg:.2f} kg CO2e "
        f"(about {factors.car_km_equivalent(kg):.0f} km in a petrol car).\n"
        + calculator.explain_factor(factor_key)
    )


@server.tool()
def list_emission_factors() -> str:
    """The full emission factor table with units and sources."""
    return factors.factor_table_markdown()


@server.resource("carbon://samples/{sample_id}")
def sample(sample_id: str) -> str:
    """A fictional sample bill: electricity_bill, kirana_receipt or restaurant_bill."""
    return sample_bill(sample_id).text or ""


@server.prompt()
def monthly_footprint(paths: str, language: str = "en") -> str:
    """Add up the footprint of several bills for one month."""
    return (
        f"Use analyze_bill on each of these bills: {paths} (language {language}). "
        "Scale utility bills to 30 days, add everything up, and tell me my month's footprint, "
        "the biggest source, and the three swaps that would save the most CO2 and money together."
    )


if __name__ == "__main__":
    server.run()
