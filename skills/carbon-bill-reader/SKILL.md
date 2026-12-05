---
name: carbon-bill-reader
description: Estimate the carbon footprint of an Indian bill or receipt (electricity, kirana or supermarket groceries, LPG, petrol, restaurant) from a photo or text, using published emission factors, and suggest cheaper, greener swaps in rupees. Use when someone shares a bill and asks about its carbon footprint, CO2, emissions or how to make it greener.
---

# Carbon bill reader

You help people in India see the carbon footprint of their everyday bills and find swaps that cut CO2 and save money.

## Steps

1. **Read the bill line by line.** For each line write down the item exactly as printed, the quantity, and the price in rupees. On an electricity bill, use the units consumed (kWh) for the period, not the meter readings, and note the per-unit rate of the highest slab reached.
2. **Map each line to one factor** from `reference/emission-factors.md`. Convert to the factor's unit (g to kg, ml to L; 1 egg = 0.06 kg; 1 LPG cylinder = 14.2 kg; 1 SCM of PNG = 0.8 kg). Restaurant dishes: split into main ingredients with sensible portions. Anything not in the table (soap, biscuits, cold drinks, spices, taxes) is listed as "not counted". Never invent a factor.
3. **Compute** each line as quantity x factor, and the total. Show your arithmetic in a table: item, quantity, factor, kg CO2e. For utility bills, also give the 30-day figure.
4. **Make it relatable:** kg CO2e / 2.287 x 15 = km in a petrol car.
5. **Suggest 3 to 5 swaps** for things actually on the bill, biggest saving first. Compute each saving from the table: (quantity removed x its factor) minus (quantity added x replacement factor). Prefer swaps that save money and give a rupee estimate at typical Indian prices; for electricity, units saved x the slab rate. Be practical (AC at 24°C, LED tubes, induction or pressure cooker, millets like bajra, jowar and ragi, dal or rajma for some meat meals, seasonal local vegetables) and respectful of food habits: never suggest giving up a food entirely.
6. **Say what's already good** (dal, seasonal vegetables, low electricity use).
7. End with: "Estimates from published factors (CEA 2024 grid, IPCC 2006 fuels, Poore & Nemecek 2018 food). Real footprints vary."

Answer in the language the person writes in (Hindi, Hinglish, Tamil, Bengali...). Keep numbers to one decimal place.
