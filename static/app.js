// Carbon Saathi front end: upload a bill, show the footprint, keep a monthly tally.

const $ = (id) => document.getElementById(id);
const state = { file: null, sampleId: "", footprint: null, config: null };
const TRACKER_KEY = "carbon-saathi-tracker";
const CATEGORY = { electricity: "Electricity", cooking_fuel: "Cooking gas", transport_fuel: "Vehicle fuel", food: "Food" };

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
const fmt = (n, d = 1) => Number(n).toLocaleString("en-IN", { maximumFractionDigits: d });
const rupees = (n) => "₹" + Number(Math.abs(n)).toLocaleString("en-IN", { maximumFractionDigits: 0 });

async function init() {
  const cfg = await fetch("/api/config").then((r) => r.json());
  state.config = cfg;
  $("demo-banner").hidden = !cfg.demo_mode;
  $("model").textContent = cfg.demo_mode ? "" : ` Bills are read by ${cfg.model}.`;
  $("lang").innerHTML = cfg.languages.map((l) => `<option value="${l.code}">${esc(l.name)}</option>`).join("");
  $("sample-buttons").innerHTML = cfg.samples
    .map((s) => `<button class="btn chip" data-sample="${s.id}">${esc(s.title)}</button>`).join("");
  document.querySelectorAll("[data-sample]").forEach((b) =>
    b.addEventListener("click", () => loadSample(b.dataset.sample)));
  loadFactors();
  renderTracker();
  // Link straight to a sample: /?sample=kirana_receipt
  const sample = new URLSearchParams(location.search).get("sample");
  if (sample && cfg.samples.some((s) => s.id === sample)) loadSample(sample);
}

async function loadSample(id) {
  const s = await fetch(`/api/samples/${id}`).then((r) => r.json());
  state.sampleId = id;
  state.file = null;
  $("file-name").textContent = "";
  $("text").value = s.text;
  $("text").closest("details").open = true;
  analyze();
}

// ----- input -----
const drop = $("drop");
$("pick").addEventListener("click", (e) => { e.stopPropagation(); $("file").click(); });
drop.addEventListener("click", () => $("file").click());
$("file").addEventListener("change", (e) => setFile(e.target.files[0]));
drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); setFile(e.dataTransfer.files[0]); });
$("text").addEventListener("input", () => { state.sampleId = ""; });
$("go").addEventListener("click", analyze);

function setFile(f) {
  if (!f) return;
  state.file = f;
  state.sampleId = "";
  $("file-name").textContent = `Selected: ${f.name}`;
}

async function analyze() {
  const form = new FormData();
  form.append("lang", $("lang").value);
  if (state.sampleId) form.append("sample_id", state.sampleId);
  else if (state.file) form.append("file", state.file);
  else form.append("text", $("text").value);

  $("error").hidden = true;
  $("result").hidden = true;
  $("loading").hidden = false;
  $("go").disabled = true;
  try {
    const res = await fetch("/api/analyze", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Something went wrong.");
    state.footprint = data.footprint;
    renderResult(data.footprint);
  } catch (err) {
    $("error").textContent = err.message;
    $("error").hidden = false;
  } finally {
    $("loading").hidden = true;
    $("go").disabled = false;
  }
}

// ----- result -----
function renderResult(fp) {
  const b = fp.bill;
  $("r-merchant").textContent = [b.merchant, b.bill_date].filter(Boolean).join(" · ");
  $("r-total").textContent = fmt(fp.total_kg_co2e);
  let compare = `About the same CO₂ as driving a petrol car <strong>${fmt(fp.car_km_equivalent, 0)} km</strong>.`;
  if (b.period_days) compare += `<br>That's ${fmt(fp.monthly_kg_co2e)} kg a month (bill covers ${b.period_days} days).`;
  $("r-compare").innerHTML = compare;
  $("r-headline").textContent = fp.headline || "";
  $("add-tracker").disabled = false;
  $("add-tracker").textContent = "+ Add to my month";

  const max = Math.max(...fp.lines.map((l) => l.kg_co2e), 0.0001);
  $("r-lines").innerHTML = fp.lines.length ? fp.lines.map((l) => `
    <div class="bar-row" title="${esc(l.factor_label)}: ${l.quantity} ${l.unit}. Source: ${esc(l.source)}">
      <div class="bar-label"><span>${esc(l.text_on_bill)} <span class="qty">${fmt(l.quantity, 2)} ${l.unit}</span></span>
        <strong>${fmt(l.kg_co2e)} kg</strong></div>
      <div class="bar-track"><div class="bar-fill" style="width:${(l.kg_co2e / max) * 100}%"></div></div>
      ${l.conversion_note ? `<div class="bar-note">${esc(l.conversion_note)}</div>` : ""}
    </div>`).join("") : `<p class="muted">Nothing on this bill could be matched to an emission factor.</p>`;
  $("r-notcounted").textContent = fp.not_counted.length
    ? `Not counted (no reliable factor): ${fp.not_counted.join(", ")}` : "";
  if (fp.bill.unreadable.length) $("r-notcounted").textContent += ` Could not read: ${fp.bill.unreadable.join("; ")}`;

  const pills = [];
  if (fp.total_saving_kg_co2e > 0) pills.push(`<span class="pill">−${fmt(fp.total_saving_kg_co2e)} kg CO₂e</span>`);
  if (fp.total_rupee_change < 0) pills.push(`<span class="pill money">save ~${rupees(fp.total_rupee_change)}</span>`);
  $("r-savings").innerHTML = pills.length ? `<span class="muted small">All swaps together:</span> ${pills.join("")}` : "";

  $("r-swaps").innerHTML = fp.swaps.map((s) => {
    const money = s.rupee_change < 0 ? `save ${rupees(s.rupee_change)}` : s.rupee_change > 0 ? `costs ${rupees(s.rupee_change)} more` : "same cost";
    const est = s.rupee_change_is_computed ? "₹ worked out from your bill's own tariff" : "₹ is an estimate at typical prices";
    return `<div class="swap">
      <h3>${esc(s.title)}</h3>
      <div class="tags"><span class="pill">−${fmt(s.kg_co2e_saved)} kg CO₂e</span>
        <span class="pill money" title="${est}">${money}</span></div>
      <p>${esc(s.how)}</p>
      <p class="assume">${esc(s.assumption)} · ${est}</p>
    </div>`;
  }).join("");
  $("r-good").innerHTML = fp.already_good.length
    ? `<div class="good"><strong>Already good</strong><ul>${fp.already_good.map((g) => `<li>${esc(g)}</li>`).join("")}</ul></div>` : "";

  $("result").hidden = false;
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

// ----- monthly tracker (browser only) -----
const loadTracker = () => JSON.parse(localStorage.getItem(TRACKER_KEY) || "[]");
const saveTracker = (t) => localStorage.setItem(TRACKER_KEY, JSON.stringify(t));

$("add-tracker").addEventListener("click", () => {
  const fp = state.footprint;
  if (!fp) return;
  const t = loadTracker();
  t.push({
    merchant: fp.bill.merchant || fp.bill.bill_type, type: fp.bill.bill_type, date: fp.bill.bill_date,
    kg: fp.monthly_kg_co2e, by_category: fp.by_category, saving: fp.total_saving_kg_co2e, added: Date.now(),
  });
  saveTracker(t);
  $("add-tracker").disabled = true;
  $("add-tracker").textContent = "✓ Added";
  renderTracker();
});

function renderTracker() {
  const t = loadTracker();
  if (!t.length) {
    $("tracker-body").innerHTML = `<p class="muted">Add a few bills (electricity, groceries, LPG, fuel) to see your month's footprint.</p>`;
    return;
  }
  const total = t.reduce((s, x) => s + x.kg, 0);
  const saving = t.reduce((s, x) => s + (x.saving || 0), 0);
  const cats = {};
  t.forEach((x) => Object.entries(x.by_category || {}).forEach(([k, v]) => {
    const scale = x.kg && x.by_category ? x.kg / Object.values(x.by_category).reduce((a, b) => a + b, 0) : 1;
    cats[k] = (cats[k] || 0) + v * scale;
  }));
  $("tracker-body").innerHTML = `
    <div class="tracker-total">${fmt(total)} kg CO₂e this month</div>
    <p class="muted small">Doing the suggested swaps would cut about ${fmt(saving)} kg.
      ${Object.entries(cats).map(([k, v]) => `${CATEGORY[k] || k}: ${fmt(v)} kg`).join(" · ")}</p>
    <table><thead><tr><th>Bill</th><th>Type</th><th class="num">kg CO₂e / month</th><th></th></tr></thead><tbody>
    ${t.map((x, i) => `<tr><td>${esc(x.merchant)} <span class="muted small">${esc(x.date)}</span></td><td>${esc(x.type)}</td>
      <td class="num">${fmt(x.kg)}</td><td class="num"><button class="btn chip" data-remove="${i}">Remove</button></td></tr>`).join("")}
    </tbody></table>`;
  document.querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", () => {
    const tt = loadTracker(); tt.splice(Number(b.dataset.remove), 1); saveTracker(tt); renderTracker();
  }));
}

// ----- factor table -----
async function loadFactors() {
  const data = await fetch("/api/factors").then((r) => r.json());
  $("factor-table").innerHTML = `
    <table><thead><tr><th>What</th><th class="num">kg CO₂e</th><th>Per</th><th>Source</th></tr></thead><tbody>
    ${data.factors.map((f) => `<tr><td>${esc(f.label)}${f.note ? `<div class="muted small">${esc(f.note)}</div>` : ""}</td>
      <td class="num">${f.kg_co2e_per_unit}</td><td>${f.unit}</td><td>${f.source.toUpperCase()}</td></tr>`).join("")}
    </tbody></table>
    <ul class="sources small">${Object.entries(data.sources).map(([k, s]) =>
      `<li><strong>${k.toUpperCase()}</strong>: ${esc(s.name)}. ${esc(s.detail)} <a href="${esc(s.url)}" target="_blank" rel="noopener">Link</a></li>`).join("")}</ul>`;
}

init();
