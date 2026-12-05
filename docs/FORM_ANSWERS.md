# Claude Student Builds: draft form answers

These are drafts. Rewrite them in your own words, especially "How did you build it?", because it should describe what you actually did.

**Title**
Carbon Saathi: snap a bill, see its carbon footprint

**Category**
Climate

**How did you build it?** (a few sentences)
Carbon calculators ask questions nobody can answer, like how many kilometres you drive in a year. But every Indian household already has real data in its electricity bills and grocery receipts. I built Carbon Saathi with Claude Code: you take a photo of an electricity bill, a kirana receipt, an LPG memo or a restaurant bill, and it shows the carbon footprint line by line and suggests swaps that save CO2 and money, like setting the AC to 24°C or making one mutton meal a rajma night. Claude (via the Claude API, with vision and structured outputs) only reads the bill and matches each item to an emission factor. The maths is plain Python using published sources: India's CEA grid factor, IPCC fuel factors and Poore & Nemecek's food data. That way every number can be traced, and Claude never makes up a carbon figure. Electricity savings use the bill's own slab rate. I also made it an MCP server for Claude Desktop and Claude Code, and a Claude Skill. I chose the problem, the trust design and the Indian context, and I tested it on electricity, grocery and restaurant bills.

**Which Claude products did you use?**
Claude Code, Claude API, MCP, Skills

**Repo link**
https://github.com/Tarun-554/carbon-saathi

**Photos or video (optional)**
Upload the four screenshots in `docs/screenshots/`. A 60-second screen recording is even better: open the app, click the kirana receipt sample, scroll through the footprint bars and the swaps, add it to "My month", then do the electricity bill. With an API key, also upload a photo of your own electricity bill and choose Hindi.
