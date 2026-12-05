"""Emission factors, each with its source.

Claude never invents a carbon number. It reads the bill and picks one of the
keys below for each line; the footprint is then computed here, in plain
Python, from these published factors. Every result can be traced to a row in
this table.

Units: kg CO2e per unit. Food factors are per kg of product (milk per litre,
taken as ~1 kg). Fuels are CO2 from combustion only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

SOURCES: Dict[str, Dict[str, str]] = {
    "cea": {
        "name": "Central Electricity Authority (Govt. of India), CO2 Baseline Database for the Indian Power Sector, Version 20.0 (Dec 2024)",
        "detail": "Weighted average emission factor of the all-India grid for FY 2023-24, including renewables: 0.727 tCO2/MWh.",
        "url": "https://cea.nic.in/cdm-co2-baseline-database/?lang=en",
    },
    "ipcc": {
        "name": "IPCC 2006 Guidelines for National Greenhouse Gas Inventories, Vol. 2 (Energy), Ch. 1, Tables 1.2 and 1.4",
        "detail": "Default CO2 emission factors (kg/TJ) times default net calorific values (TJ/Gg). Petrol and diesel converted to litres with densities of 0.745 and 0.832 kg/L.",
        "url": "https://www.ipcc-nggip.iges.or.jp/public/2006gl/vol2.html",
    },
    "poore": {
        "name": "Poore, J. & Nemecek, T. (2018). Reducing food's environmental impacts through producers and consumers. Science 360(6392), 987-992",
        "detail": "Global median life-cycle emissions (farm to retail) per kg of food, as published by Our World in Data.",
        "url": "https://ourworldindata.org/grapher/ghg-per-kg-poore",
    },
}


@dataclass(frozen=True)
class Factor:
    key: str
    label: str
    category: str  # electricity, cooking_fuel, transport_fuel, food
    unit: str  # kWh, kg, L
    kg_co2e_per_unit: float
    source: str  # key into SOURCES
    note: str = ""


def _f(key, label, category, unit, value, source, note=""):
    return Factor(key, label, category, unit, value, source, note)


# IPCC 2006 defaults: EF (kg CO2/TJ) x NCV (TJ/Gg) / 1e6 = kg CO2 per kg of fuel
_LPG = 63_100 * 47.3 / 1e6  # 2.985 kg/kg
_PETROL = 69_300 * 44.3 / 1e6 * 0.745  # 2.287 kg/L
_DIESEL = 74_100 * 43.0 / 1e6 * 0.832  # 2.651 kg/L
_CNG = 56_100 * 48.0 / 1e6  # 2.693 kg/kg

FACTORS: Dict[str, Factor] = {f.key: f for f in [
    # Energy
    _f("grid_electricity", "Grid electricity (India)", "electricity", "kWh", 0.727, "cea"),
    _f("lpg", "LPG (cooking gas)", "cooking_fuel", "kg", round(_LPG, 3), "ipcc", "A domestic cylinder holds 14.2 kg."),
    _f("png_cng", "Piped natural gas / CNG", "cooking_fuel", "kg", round(_CNG, 3), "ipcc", "PNG bills in SCM: 1 SCM is about 0.8 kg."),
    _f("petrol", "Petrol", "transport_fuel", "L", round(_PETROL, 3), "ipcc"),
    _f("diesel", "Diesel", "transport_fuel", "L", round(_DIESEL, 3), "ipcc"),
    # Food: Poore & Nemecek (2018) global medians, kg CO2e per kg
    _f("beef", "Beef / buffalo meat", "food", "kg", 99.48, "poore", "Beef herd figure; buffalo meat is mapped here too."),
    _f("mutton", "Mutton / lamb / goat", "food", "kg", 39.72, "poore"),
    _f("chicken", "Chicken / poultry", "food", "kg", 9.87, "poore"),
    _f("pork", "Pork", "food", "kg", 12.31, "poore"),
    _f("fish", "Fish (farmed)", "food", "kg", 13.63, "poore"),
    _f("prawns", "Prawns (farmed)", "food", "kg", 26.87, "poore"),
    _f("eggs", "Eggs", "food", "kg", 4.67, "poore", "One egg is about 0.06 kg."),
    _f("milk", "Milk, curd, buttermilk", "food", "L", 3.15, "poore"),
    _f("cheese", "Cheese / paneer / butter / ghee", "food", "kg", 23.88, "poore",
       "Paneer, butter and ghee are mapped to cheese, the closest dairy product in the dataset."),
    _f("soy_milk", "Soy milk", "food", "L", 0.98, "poore"),
    _f("tofu", "Tofu / soya chunks", "food", "kg", 3.16, "poore"),
    _f("rice", "Rice", "food", "kg", 4.45, "poore", "Flooded paddy fields release methane."),
    _f("wheat", "Wheat, atta, maida, suji, bread", "food", "kg", 1.57, "poore"),
    _f("millets_maize", "Millets (bajra, jowar, ragi), maize, corn", "food", "kg", 1.70, "poore",
       "Maize figure; millets are mapped here as the closest dryland cereal."),
    _f("oats", "Oats", "food", "kg", 2.48, "poore"),
    _f("pulses", "Dal and pulses (toor, moong, chana, rajma)", "food", "kg", 1.79, "poore"),
    _f("peas", "Peas", "food", "kg", 0.98, "poore"),
    _f("groundnuts", "Groundnuts / peanuts", "food", "kg", 3.23, "poore"),
    _f("nuts", "Tree nuts (almonds, cashews)", "food", "kg", 0.43, "poore"),
    _f("potatoes", "Potatoes", "food", "kg", 0.46, "poore"),
    _f("onions", "Onions, garlic", "food", "kg", 0.50, "poore"),
    _f("tomatoes", "Tomatoes", "food", "kg", 2.09, "poore", "Global figure includes heated greenhouses; open-field Indian tomatoes are likely lower."),
    _f("root_veg", "Root vegetables (carrot, radish, beetroot)", "food", "kg", 0.43, "poore"),
    _f("brassicas", "Cabbage, cauliflower", "food", "kg", 0.51, "poore"),
    _f("other_veg", "Other vegetables (greens, gourds, bhindi, brinjal)", "food", "kg", 0.53, "poore"),
    _f("bananas", "Bananas", "food", "kg", 0.86, "poore"),
    _f("apples", "Apples", "food", "kg", 0.43, "poore"),
    _f("citrus", "Citrus (oranges, mosambi, lemon)", "food", "kg", 0.39, "poore"),
    _f("other_fruit", "Other fruit (mango, papaya, guava)", "food", "kg", 1.05, "poore"),
    _f("cane_sugar", "Sugar, jaggery", "food", "kg", 3.20, "poore", "Cane sugar figure."),
    _f("coffee", "Coffee", "food", "kg", 28.53, "poore"),
    _f("chocolate", "Chocolate", "food", "kg", 46.65, "poore", "Dark chocolate figure."),
]}

UNKNOWN = "unknown"

# The keys Claude may choose from, plus "unknown" for things not in the table
# (soap, packaged snacks, medicine...). Unknown lines are listed but not counted.
FACTOR_KEYS: List[str] = list(FACTORS) + [UNKNOWN]

# Used only to turn kg CO2e into something people can picture.
CAR_KM_PER_LITRE = 15.0  # assumed petrol car mileage


def get(key: str) -> Factor:
    return FACTORS[key]


def car_km_equivalent(kg_co2e: float) -> float:
    """Kilometres a 15 km/L petrol car drives for the same CO2."""
    return kg_co2e / FACTORS["petrol"].kg_co2e_per_unit * CAR_KM_PER_LITRE


def factor_table_markdown() -> str:
    lines = ["| Key | What | kg CO2e per | Source |", "|---|---|---|---|"]
    for f in FACTORS.values():
        lines.append(f"| `{f.key}` | {f.label} | {f.kg_co2e_per_unit} per {f.unit} | {f.source} |")
    lines.append("")
    for k, s in SOURCES.items():
        lines.append(f"- **{k}**: {s['name']}. {s['detail']} {s['url']}")
    return "\n".join(lines)
