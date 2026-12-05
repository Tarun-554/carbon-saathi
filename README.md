# 🌱 Carbon Saathi

**Snap an electricity bill or grocery receipt. See its carbon footprint, and get cheaper, greener swaps in rupees.**

Most carbon calculators ask you to guess: "How many km do you drive? How often do you eat meat?" Nobody knows those numbers. But everyone in India has the real data sitting in a drawer: the BESCOM or MSEDCL bill, the DMart receipt, the LPG cash memo. Carbon Saathi reads those bills with Claude and turns them into a footprint you can trust and swaps you can actually afford.

![Grocery receipt footprint](docs/screenshots/2-grocery-footprint.png)

## What it does

- **Reads any bill**: phone photo, PDF or pasted text, from electricity bills, kirana and supermarket receipts, LPG cash memos, petrol pump slips and restaurant bills. Claude can also read bills printed in Hindi or mixed languages.
- **Computes the footprint from published factors**: the Indian grid factor from the Central Electricity Authority, IPCC fuel factors and peer-reviewed food data. Each line shows its quantity, its share and where the number came from.
- **Suggests swaps that save money**: AC at 24°C, LED tubes, rajma night instead of one mutton meal, bajra roti for some of the rice. Each swap shows the CO₂ saved and the rupees saved. Electricity savings use your bill's own slab rate.
- **Tracks your month**: add bills to "My month" to see your total by category. It is stored only in your browser.
- **Explains in 7 languages**: English, Hindi, Hinglish, Bengali, Tamil, Telugu and Marathi.

## Why the numbers can be trusted

Language models are great at reading messy receipts and bad at making up emission factors. So Carbon Saathi splits the job:

1. **Claude reads.** Claude Opus 5.5 (vision + structured outputs) copies each line of the bill and picks one factor key from a fixed list (`rice`, `mutton`, `grid_electricity`, `lpg`…), converting packs to kg ("Amul Paneer 200g × 4 = 0.8 kg"). Anything without a reliable factor (soap, biscuits, cold drinks) is listed as *not counted* instead of guessed.
2. **Python calculates.** `carbon/calculator.py` multiplies each quantity by the factor in `carbon/factors.py`. Every factor cites its source. This part is plain code and fully unit tested.
3. **Claude suggests, Python checks.** Claude proposes swaps as structured data ("0.5 kg mutton → 0.5 kg pulses"). The app recomputes the saving from the factor table, drops any swap that wouldn't cut emissions, and never lets a swap remove more than the bill actually has.

## Emission factors

| What | kg CO₂e | Per | Source |
|---|---|---|---|
| Grid electricity (India, FY 2023-24) | 0.727 | kWh | CEA CO₂ Baseline Database v20.0 |
| LPG | 2.985 | kg (14.2 kg cylinder = 42.4 kg) | IPCC 2006 |
| Petrol / Diesel | 2.287 / 2.651 | L | IPCC 2006 |
| Mutton / lamb | 39.72 | kg | Poore & Nemecek 2018 |
| Chicken | 9.87 | kg | Poore & Nemecek 2018 |
| Paneer, butter, ghee (cheese factor) | 23.88 | kg | Poore & Nemecek 2018 |
| Milk | 3.15 | L | Poore & Nemecek 2018 |
| Rice | 4.45 | kg | Poore & Nemecek 2018 |
| Wheat / atta | 1.57 | kg | Poore & Nemecek 2018 |
| Dal and pulses | 1.79 | kg | Poore & Nemecek 2018 |

…and 27 more in [`carbon/factors.py`](carbon/factors.py) (full table: [`emission-factors.md`](skills/carbon-bill-reader/reference/emission-factors.md)).

- **CEA**: Central Electricity Authority, [CO₂ Baseline Database for the Indian Power Sector](https://cea.nic.in/cdm-co2-baseline-database/?lang=en), Version 20.0 (Dec 2024). Weighted average all-India grid factor including renewables.
- **IPCC**: [2006 IPCC Guidelines for National Greenhouse Gas Inventories](https://www.ipcc-nggip.iges.or.jp/public/2006gl/vol2.html), Vol. 2, Ch. 1, Tables 1.2 and 1.4 (default emission factors × net calorific values).
- **Poore & Nemecek (2018)**: *Reducing food's environmental impacts through producers and consumers*, Science 360(6392). Global median farm-to-retail emissions, via [Our World in Data](https://ourworldindata.org/grapher/ghg-per-kg-poore).

Food factors are global medians: Indian produce may be higher or lower (open-field tomatoes are likely lower, flooded paddy rice is high everywhere). Results are estimates, good for comparing choices, not for carbon accounting.

## Try it

```bash
git clone https://github.com/Tarun-554/carbon-saathi
cd carbon-saathi
pip install -r requirements.txt

# Demo mode: no API key, three sample bills
CARBON_DEMO_MODE=1 uvicorn app:app
# open http://localhost:8000 and click a sample (or go to /?sample=kirana_receipt)
```

To read your own bills, sign in once and run without demo mode:

```bash
ant auth login            # or: export ANTHROPIC_API_KEY=...
uvicorn app:app
```

There are photo versions of the sample bills in `samples/bills/*.png` to test the image reading.

### Command line

```bash
python -m carbon samples/bills/kirana_receipt.png --lang hinglish
python -m carbon my-electricity-bill.pdf --json
```

### In Claude Desktop or Claude Code (MCP)

`mcp_server.py` exposes three tools: `analyze_bill` (read a bill file), `estimate_footprint` (a known quantity, no AI involved: "how much CO₂ is 3 LPG cylinders?") and `list_emission_factors`.

```bash
pip install -r requirements.txt
claude mcp add carbon-saathi -- python /path/to/carbon-saathi/mcp_server.py
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "carbon-saathi": {
      "command": "python",
      "args": ["/path/to/carbon-saathi/mcp_server.py"]
    }
  }
}
```

Then ask: *"What's the carbon footprint of ~/Downloads/dmart.jpg, and what should I swap?"*

### As a Claude Skill (no code)

[`skills/carbon-bill-reader`](skills/carbon-bill-reader) teaches Claude the same method with the same factor table. Zip the folder and upload it in Claude.ai under Settings → Capabilities → Skills, then share a photo of any bill.

## Screenshots

| Home | Electricity bill | Restaurant bill |
|---|---|---|
| ![Home](docs/screenshots/1-home.png) | ![Electricity swaps](docs/screenshots/3-electricity-swaps.png) | ![Restaurant](docs/screenshots/4-restaurant.png) |

## Project layout

```
carbon/
  factors.py      emission factors and their sources
  schema.py       what Claude returns (structured outputs) and what we compute
  reader.py       Claude API calls: read the bill, suggest swaps
  calculator.py   the arithmetic: footprint, monthly scaling, swap savings
  prompts.py      system prompts
  samples.py      demo mode
app.py            FastAPI web app       static/   front end
mcp_server.py     MCP server            skills/   Claude Skill
samples/          fictional bills (text + photos) and example results
tests/            pytest, no API key needed
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests check every factor against its source, the arithmetic, swap validation, the web app in demo mode, the MCP tools, and that the real Anthropic SDK builds a valid structured-output request.

## Built with

Claude Code, the Claude API (Claude Opus 5.5 with vision, structured outputs and adaptive thinking), MCP and Agent Skills. Sample bills and people in them are fictional.

## License

MIT
