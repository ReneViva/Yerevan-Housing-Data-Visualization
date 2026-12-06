"""Build the colourful, beginner-friendly Word code companion from the master Rmd.

Project skill utility for Claude Code. It is not a dependency of the student's
Rmd. Run with Python 3.12 and python-docx.

What it guarantees:
- every code line shown in Word is extracted from the Rmd (never retyped), in
  order, and the saved file is re-opened and compared line by line;
- every number in a worked example is either an input read from data/*.csv or
  a value R produced (outputs/checks/results.json); each hand-style calculation
  shown to the reader is recomputed here and must match R's own result, or the
  build stops;
- every chart file is embedded once.
It does not claim visual QA: render and inspect the pages.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[3]
CODE_STYLE = "Exact R code"
PAGE_W = 6.9  # usable width in inches (A4 with 0.65 in margins)

# Colours follow the report's own chart palette.
TEAL, BLUE, LIGHT, RUST = "286C8E", "1F5F7A", "8DB3C7", "AF572E"
PURPLE, GREEN, GOLD, GREY = "7A5195", "3C8D5A", "B8860B", "555555"
TERM = {"c1": TEAL, "c2": RUST, "c3": PURPLE, "c4": GREEN, "c5": "C0392B", "c6": GOLD}

BOXES = {
    "plain":   ("E8F1F6", TEAL,   "💡", "In plain words"),
    "chart":   ("EEF6EC", GREEN,  "📈", "How to read this chart"),
    "explain": ("F5F8FB", LIGHT,  "👉", None),
    "formula": ("FDF3E8", RUST,   "🧮", "The formula"),
    "example": ("EDF6EE", GREEN,  "✏️", "Worked example with our real numbers"),
    "why":     ("E8F1F6", TEAL,   "🤔", "Why is it calculated like this?"),
    "result":  ("F2F2F2", GREY,   "📊", "What R actually produced"),
    "meaning": ("F3EEF8", PURPLE, "🎯", "What it means for our question"),
    "ask":     ("FFF7DB", GOLD,   "🎓", "If the professor asks…"),
    "warn":    ("FDECEA", "B65D34", "⚠️", "Be careful"),
}


# --------------------------------------------------------------------------
# Reading inputs
# --------------------------------------------------------------------------

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def chunks_from_rmd(path: Path) -> list[dict]:
    """Keep every code line, normalizing only platform line endings to LF."""
    lines = path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    chunks = []
    position = 0
    while position < len(lines):
        match = re.match(r"^(`{3,}|~{3,})\s*\{r\s+([^}\n]+)\}\s*$", lines[position])
        if not match:
            if re.match(r"^(`{3,}|~{3,})\s*\{r\s*\}", lines[position]):
                raise ValueError(f"Rmd line {position + 1} has an unlabeled chunk")
            position += 1
            continue
        fence, header = match.groups()
        label = re.split(r"[,\s]", header.strip(), maxsplit=1)[0]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", label):
            raise ValueError(f"Invalid chunk label: {label!r}")
        end = position + 1
        while end < len(lines) and not re.fullmatch(rf"{re.escape(fence)}\s*", lines[end]):
            end += 1
        if end == len(lines):
            raise ValueError(f"Unclosed chunk: {label}")
        code = "".join(lines[position + 1:end])
        chunks.append({"label": label, "code": code, "lines": code.splitlines(),
                       "code_sha256": digest(code.encode("utf-8")),
                       "rmd_first_line": position + 2, "rmd_last_line": end})
        position = end + 1
    labels = [c["label"] for c in chunks]
    if not chunks or len(labels) != len(set(labels)):
        raise ValueError("Rmd must contain uniquely labeled chunks")
    return chunks


def hypotheses_from_rmd(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    found = re.findall(r"^- \*\*(H\d)\.\*\* (.+?)(?=\n- \*\*H\d|\n\n)", text, flags=re.S | re.M)
    if len(found) < 4:
        raise ValueError("Could not read the hypotheses H1-H4 from the Rmd")
    return [(h, re.sub(r"\s+", " ", body).strip()) for h, body in found]


def required_text(value, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing explanatory text: {name}")
    return value.strip()


def validate(chunks: list[dict], guide: list[dict], results: dict, root: Path, card_ids: set[str]):
    if [c["label"] for c in chunks] != [g.get("label") for g in guide]:
        raise ValueError("Guide labels/order must match every actual Rmd chunk")
    actuals = results.get("chunks", {})
    figures = []
    for chunk, entry in zip(chunks, guide):
        label = chunk["label"]
        for field in ("title", "plain", "purpose", "expected", "interpretation", "hypothesis"):
            required_text(entry.get(field), f"{label}.{field}")
        required_text(actuals.get(label), f"results.chunks.{label}")
        for ref in entry.get("formulas", []):
            if ref not in card_ids:
                raise ValueError(f"{label} refers to unknown formula {ref}")
        asks = entry.get("ask")
        if not asks:
            raise ValueError(f"{label} needs at least one 'ask' question")
        for qa in asks:
            required_text(qa.get("q"), f"{label}.ask.q")
            required_text(qa.get("a"), f"{label}.ask.a")
        covered = set()
        previous = 0
        for block in entry.get("blocks", []):
            start, end = block.get("start"), block.get("end")
            if not isinstance(start, int) or not isinstance(end, int):
                raise ValueError(f"Noninteger code-line range in {label}")
            if start <= previous or end < start or end > len(chunk["lines"]):
                raise ValueError(f"Invalid/overlapping range {start}-{end} in {label}")
            required_text(block.get("explanation"), f"{label}.lines.{start}-{end}")
            covered.update(range(start, end + 1))
            previous = end
        nonblank = {n for n, line in enumerate(chunk["lines"], 1) if line.strip()}
        if nonblank - covered:
            raise ValueError(f"Unexplained lines in {label}: {sorted(nonblank-covered)}")
        if entry.get("figure"):
            required_text(entry.get("read_chart"), f"{label}.read_chart")
            image = (root / entry["figure"]).resolve()
            if not image.is_relative_to(root.resolve()) or not image.is_file():
                raise ValueError(f"Missing or outside-project figure for {label}")
            figures.append(str(image))
    if not figures or len(figures) != len(set(figures)):
        raise ValueError("Every chart entry must point to its own existing chart file")


# --------------------------------------------------------------------------
# Worked examples: recompute every shown calculation and compare with R
# --------------------------------------------------------------------------

def fmt(x: float, digits: int = 0) -> str:
    return f"{x:,.{digits}f}"


def same(shown: float, r_value: float, what: str):
    """R results are stored with 4 decimals, so allow only that rounding."""
    if abs(shown - r_value) > max(0.05, 2e-6 * abs(r_value)):
        raise ValueError(f"Worked example disagrees with R for {what}: {shown} vs {r_value}")


def code_constant(chunks: list[dict], label: str, name: str) -> float:
    code = next(c["code"] for c in chunks if c["label"] == label)
    match = re.search(rf"^{re.escape(name)}\s*<-\s*([0-9.]+)\s*$", code, flags=re.M)
    if not match:
        raise ValueError(f"Could not read {name} from chunk {label}")
    return float(match.group(1))


def formula_cards(root: Path, chunks: list[dict], results: dict) -> tuple[list[dict], dict]:
    tariffs = {r["parameter"]: float(r["value"]) for r in read_csv(root / "data/tariffs.csv")}
    wages = {int(r["Year"]): float(r["Value"]) for r in read_csv(root / "data/wages.csv")}
    taxi = {r["service_class"]: r for r in read_csv(root / "data/taxi_tariffs.csv")}
    traffic = {r["time"]: float(r["yandex_score"]) for r in read_csv(root / "data/traffic_score_weekday.csv")}
    rows = results["budgets"]
    summary = results["summary"]

    k = code_constant(chunks, "load", "k")
    days = code_constant(chunks, "load", "days")
    wait = code_constant(chunks, "load", "taxi_wait")

    outside = [r for r in rows if r["district"] != "Kentron"]
    focus = min(outside, key=lambda r: r["saving"])["district"]
    if focus not in results["chunks"]["savings"]:
        raise ValueError("Focus district differs from the R result")

    def row(district, mode):
        return next(r for r in rows if r["district"] == district and r["mode"] == mode)

    bus, car, cab = (row(focus, m) for m in ("Public transport", "Private car", "Taxi (Comfort)"))
    ken = row("Kentron", "Public transport")

    # F1 value of time
    wage = wages[2025]
    hourly = wage / (days * 8)
    tv = hourly / 2
    same(tv, summary["half_time_value"], "value of time")

    # F2 winter bills
    parts = [(150, "kWh daytime electricity", tariffs["electric_day_low"], "AMD per kWh"),
             (50, "kWh night electricity", tariffs["electric_night_low"], "AMD per kWh"),
             (100, "m³ gas (the heating)", tariffs["gas_per_1000m3"] / 1000, "AMD per m³"),
             (8, "m³ water", tariffs["water_per_m3"], "AMD per m³")]
    bill = sum(a * p for a, _, p, _ in parts)
    same(bill, summary["utilities"], "winter bill")

    # F3 traffic
    s_in, s_out = traffic["08:45"], traffic["18:30"]
    f_in, f_out = 1 + k * (s_in - 2), 1 + k * (s_out - 2)
    one_way = bus["minutes"] / 2
    same(one_way * f_in, bus["road_in"], "road_in")
    same(one_way * f_out, bus["road_out"], "road_out")
    quiet = min(traffic.values())

    # F4 daily minutes
    t_bus = bus["km"] / 12 * 60 + 30
    t_car = bus["road_in"] + bus["road_out"] + 10
    t_cab = bus["road_in"] + bus["road_out"] + 2 * wait
    same(t_bus, bus["trip_minutes"], "bus minutes")
    same(t_car, car["trip_minutes"], "car minutes")
    same(t_cab, cab["trip_minutes"], "taxi minutes")

    # F5 taxi fare
    c = {key: float(taxi["Comfort"][key]) for key in ("minimum_price_amd", "city_amd_per_km", "city_amd_per_min")}
    km1 = bus["km"] / 2

    def fare(minutes):
        raw = c["minimum_price_amd"] + c["city_amd_per_km"] * max(km1 - 1, 0) + c["city_amd_per_min"] * max(minutes - 2.5, 0)
        return raw, math.ceil(raw / 100) * 100

    raw_in, fare_in = fare(bus["road_in"])
    raw_out, fare_out = fare(bus["road_out"])
    taxi_month = days * (fare_in + fare_out)
    same(taxi_month, cab["taxi_cost"], "taxi month")

    # F6 monthly transport
    bus_month = min(2 * days * tariffs["fare_single"], tariffs["fare_30day"])
    car_month = bus["km"] * days * 60 + 10000
    same(bus_month, bus["transport"], "bus month")
    same(car_month, car["transport"], "car month")

    # F7 totals
    for r in (bus, car, cab):
        same(r["trip_minutes"] * days / 60, r["hours"], f"hours {r['mode']}")
        same(r["rent"] + bill + r["transport"], r["direct"], f"direct {r['mode']}")
        same(r["direct"] + r["hours"] * tv, r["with_time"], f"with_time {r['mode']}")

    # F8 saving
    if min(outside, key=lambda r: r["saving"]) is not cab:
        raise ValueError("The taxi row is no longer the smallest saving; update the F8 text")
    for r in (bus, car, cab):
        same(r["central_total"] - r["with_time"], r["saving"], f"saving {r['mode']}")
    same(cab["central_total"], ken["with_time"], "taxi compared with Kentron bus")

    # F9 break-even
    thresholds = [t for t in results["thresholds"] if t.get("break_even") is not None]
    lowest = min(thresholds, key=lambda t: t["break_even"])
    be = -lowest["direct_difference"] / lowest["extra_hours"]
    same(be, lowest["break_even"], "break-even")

    # F10 counting the what-if cases
    households = 2 * 3 * 4 * 3
    n_districts = len({r["district"] for r in rows})
    cases = households * (n_districts - 1) * 3
    match = re.search(r"has (\d+) combinations", results["chunks"]["stress"])
    if not match or int(match.group(1)) != cases:
        raise ValueError("What-if case count differs from the R result")

    mode_rows = [("Public transport", bus), ("Private car", car), ("Taxi (Comfort)", cab)]
    cards = [
        {
            "id": "F1", "title": "What is one hour of commuting worth?", "where": ("load", "12–14"),
            "question": "Time on the road is not free. How many AMD is one hour of commuting worth?",
            "formula": ["{Hourly wage|c1} = {Monthly wage|c2} ÷ ({22 days|c3} × {8 hours|c3})",
                        "{Value of time|c4} = {Hourly wage|c1} ÷ 2"],
            "terms": [("Monthly wage", "c2", "Average gross monthly wage in Armenia, 2025 (Armstat)", f"{fmt(wage)} AMD"),
                      ("22 days × 8 hours", "c3", "Working hours in a month", f"{fmt(days * 8)} hours"),
                      ("Hourly wage", "c1", "What one working hour earns", f"{fmt(hourly, 2)} AMD"),
                      ("Value of time", "c4", "The money value we give to one hour of commuting", f"{fmt(tv, 2)} AMD")],
            "example": [f"Hourly wage = {fmt(wage)} ÷ {fmt(days * 8)} = **{fmt(hourly, 2)} AMD** per hour",
                        f"Value of time = {fmt(hourly, 2)} ÷ 2 = **{fmt(tv, 2)} AMD** per hour"],
            "why": "Nobody pays you for sitting in a bus, but those hours could be spent resting, studying or working. Transport studies (Small, 2012; U.S. DOT, 2016) find that people value commuting time at about **half of their wage**, so we use half. The stress test also tries 0%, 25% and 100%, and Formula F9 asks how high it would have to be to change the answer.",
        },
        {
            "id": "F2", "title": "The winter utility bill", "where": ("load", "16–19"),
            "question": "How much do electricity, gas (heating) and water cost in one winter month?",
            "formula": ["{Bill|c1} = {150 kWh|c2} × {day price|c3} + {50 kWh|c2} × {night price|c3}",
                        "+ {100 m³|c2} × {gas price per m³|c3} + {8 m³|c2} × {water price|c3}"],
            "terms": [("150 kWh, 50 kWh, 100 m³, 8 m³", "c2", "How much a flat uses in a winter month (our assumption)", "same in every district"),
                      ("day / night / gas / water price", "c3", "Official tariffs (ENA, PSRC, Veolia Djur)", "from tariffs.csv"),
                      ("gas price per m³", "c3", "The gas tariff is per 1000 m³, so R divides it by 1000", f"{fmt(tariffs['gas_per_1000m3'])} ÷ 1000 = {fmt(tariffs['gas_per_1000m3'] / 1000, 2)} AMD")],
            "example": [f"{a} {what} × {fmt(p, 2)} {unit} = {fmt(a * p, 2)} AMD" for a, what, p, unit in parts]
                       + [f"Total winter bill = **{fmt(bill, 2)} AMD** a month"],
            "why": "Gas is what heats the flat, so heating is counted **once**, through gas. Adding a separate heating cost would count it twice. The bill is the same in every district, so it adds to every bar but does not change the differences between districts (only the stress test adds extra gas outside Kentron).",
        },
        {
            "id": "F3", "title": "Traffic: how much longer is the drive at rush hour?", "where": ("commute", "1–3"),
            "question": "The road time on an empty road is known. How much longer is it in traffic?",
            "formula": ["{Road time, one way|c1} = {Empty-road round trip|c2} ÷ 2 × (1 + {k|c3} × ({Traffic score|c4} − 2))"],
            "terms": [("Empty-road round trip", "c2", "Driving time with no traffic, there and back (OSRM, OpenStreetMap)", f"{focus}: {fmt(bus['minutes'], 2)} min"),
                      ("Traffic score", "c4", "Yandex traffic score from 0 to 10", f"{s_in:g} at 08:45, {s_out:g} at 18:30"),
                      ("k", "c3", "Extra time for each traffic point above 2 (our assumption, Appendix A)", f"{k:g} = {k * 100:g}% per point"),
                      ("1 + k × (score − 2)", "c1", "The traffic factor: how many times longer the trip is", f"{fmt(f_in, 3)} and {fmt(f_out, 3)}")],
            "example": [f"Morning factor = 1 + {k:g} × ({s_in:g} − 2) = **{fmt(f_in, 3)}**, so the drive is {fmt((f_in - 1) * 100)}% longer",
                        f"Evening factor = 1 + {k:g} × ({s_out:g} − 2) = **{fmt(f_out, 3)}**, so the drive is {fmt((f_out - 1) * 100)}% longer",
                        f"{focus}: one way on an empty road = {fmt(bus['minutes'], 2)} ÷ 2 = {fmt(one_way, 2)} min",
                        f"To work at 08:45 = {fmt(one_way, 2)} × {fmt(f_in, 3)} = **{fmt(bus['road_in'], 2)} min**;  home at 18:30 = {fmt(one_way, 2)} × {fmt(f_out, 3)} = **{fmt(bus['road_out'], 2)} min**"],
            "why": f"Why \"minus 2\"? The quietest score in our traffic table is {quiet:g} (early morning). At a score of 2 the factor is exactly 1: no delay. Every point above 2 adds {k * 100:g}%. With k = {k:g}, the evening peak adds about {fmt((f_out - 1) * 100)}%, close to the Yerevan mayor's statement that rush-hour trips can take 70–80% longer.",
        },
        {
            "id": "F4", "title": "Daily commuting time for each mode", "where": ("commute", "5–15"),
            "question": "How many minutes a day does the round trip take by bus, car and taxi?",
            "formula": ["{Bus|c1} = {km|c2} ÷ {12 km/h|c3} × 60 + {30 min|c4}",
                        "{Car|c1} = {road in|c5} + {road out|c5} + {10 min|c4}",
                        "{Taxi|c1} = {road in|c5} + {road out|c5} + 2 × {3 min|c4}"],
            "terms": [("km", "c2", "Road distance of the round trip (there and back)", f"{focus}: {fmt(bus['km'], 2)} km"),
                      ("12 km/h", "c3", "Average bus speed, stops and traffic included (assumption)", "distance ÷ speed = hours; × 60 = minutes"),
                      ("30 / 10 / 6 min", "c4", "Walking and waiting (bus), parking (car), waiting for the taxi", "per day, both trips"),
                      ("road in / road out", "c5", "Driving times from Formula F3", f"{fmt(bus['road_in'], 2)} and {fmt(bus['road_out'], 2)} min")],
            "example": [f"Bus = {fmt(bus['km'], 2)} ÷ 12 × 60 + 30 = {fmt(bus['km'] / 12 * 60, 2)} + 30 = **{fmt(t_bus, 2)} min** a day",
                        f"Car = {fmt(bus['road_in'], 2)} + {fmt(bus['road_out'], 2)} + 10 = **{fmt(t_car, 2)} min** a day",
                        f"Taxi = {fmt(bus['road_in'], 2)} + {fmt(bus['road_out'], 2)} + 6 = **{fmt(t_cab, 2)} min** a day",
                        "The chart in Figure 2 shows half of these (one way)."],
            "why": "The bus speed of 12 km/h already includes stops and traffic, so the bus does not use the traffic factor. Car and taxi use the same roads at the same times, so they take almost the same time; only parking and waiting differ.",
        },
        {
            "id": "F5", "title": "The Yandex taxi fare", "where": ("load", "27–33"),
            "question": "How much does one taxi ride cost?",
            "formula": ["{Fare|c1} = round up to 100 [ {surge|c5} × ( {minimum price|c2} + {price per km|c3} × ({km|c4} − 1)",
                        "+ {price per minute|c3} × ({minutes|c4} − 2.5) ) ]"],
            "terms": [("minimum price", "c2", "Paid for every ride; it already includes the first 1 km and 2.5 minutes", "that is why we subtract 1 and 2.5"),
                      ("price per km / per minute", "c3", "Yandex's published Yerevan prices (table below)", "from taxi_tariffs.csv"),
                      ("km, minutes", "c4", "One-way distance and driving time (Formula F3)", f"{fmt(km1, 2)} km; {fmt(bus['road_in'], 2)} / {fmt(bus['road_out'], 2)} min"),
                      ("surge", "c5", "Price multiplier at busy times; 1 = normal", "1 in the baseline")],
            "table": (["Class", "Minimum price", "Per km", "Per minute"],
                      [[name, f"{fmt(float(taxi[name]['minimum_price_amd']))} AMD", f"{fmt(float(taxi[name]['city_amd_per_km']))} AMD",
                        f"{fmt(float(taxi[name]['city_amd_per_min']))} AMD"] for name in ("Start", "Comfort")]),
            "example": [f"Morning ride from {focus}, Comfort: {fmt(c['minimum_price_amd'])} + {fmt(c['city_amd_per_km'])} × ({fmt(km1, 2)} − 1) + {fmt(c['city_amd_per_min'])} × ({fmt(bus['road_in'], 2)} − 2.5) = {fmt(raw_in, 2)} AMD",
                        f"Round up to 100: ceiling({fmt(raw_in, 2)} ÷ 100) × 100 = **{fmt(fare_in)} AMD**",
                        f"Evening ride: {fmt(raw_out, 2)} AMD → rounded up = **{fmt(fare_out)} AMD**",
                        f"A month: {days:g} days × ({fmt(fare_in)} + {fmt(fare_out)}) = **{fmt(taxi_month)} AMD**"],
            "why": "This is exactly how Yandex publishes its prices: a minimum price that covers a short ride, then a price for each extra km and each extra minute. `pmax(..., 0)` stops a very short ride from getting a negative extra. Because the price grows with every km **and** every minute in traffic, a daily taxi gets expensive from far districts.",
        },
        {
            "id": "F6", "title": "Monthly transport cost", "where": ("budgets", "1–11"),
            "question": "How much does a month of commuting cost in cash?",
            "formula": ["{Bus|c1} = cheaper of ( 2 × {22 days|c3} × {ticket|c2} ,  {30-day pass|c2} )",
                        "{Car|c1} = {km|c4} × {22 days|c3} × {60 AMD|c2} + {10,000 AMD parking|c2}",
                        "{Taxi|c1} = {22 days|c3} × ( {fare in|c5} + {fare out|c5} )"],
            "terms": [("ticket, 30-day pass", "c2", "Yerevan flat bus fare and monthly pass", f"{fmt(tariffs['fare_single'])} and {fmt(tariffs['fare_30day'])} AMD"),
                      ("60 AMD per km, 10,000 parking", "c2", "Fuel and wear per km, and monthly parking (assumptions)", "per commuter"),
                      ("km", "c4", "Round-trip road distance per day", f"{focus}: {fmt(bus['km'], 2)} km"),
                      ("fare in / out", "c5", "Two taxi rides a day (Formula F5)", f"{fmt(fare_in)} + {fmt(fare_out)} AMD")],
            "example": [f"Bus = cheaper of (2 × {days:g} × {fmt(tariffs['fare_single'])} = {fmt(2 * days * tariffs['fare_single'])},  {fmt(tariffs['fare_30day'])}) = **{fmt(bus_month)} AMD**",
                        f"Car = {fmt(bus['km'], 2)} × {days:g} × 60 + 10,000 = {fmt(bus['km'] * days * 60)} + 10,000 = **{fmt(car_month)} AMD**",
                        f"Taxi = {days:g} × ({fmt(fare_in)} + {fmt(fare_out)}) = **{fmt(taxi_month)} AMD**"],
            "why": "A bus ticket costs the same for any distance, so the bus bill is the same in every district. The car and the taxi pay for every km, so they cost more from far away.",
        },
        {
            "id": "F7", "title": "The monthly total: cash, and cash plus time", "where": ("budgets", "3–11"),
            "question": "What does one month of living in a district cost, all together?",
            "formula": ["{Hours|c5} = {daily minutes|c4} × {22 days|c3} × {commuters|c3} ÷ 60",
                        "{Direct cost|c1} = {rent|c2} + {utilities|c2} + {transport|c2}",
                        "{Cost with time|c6} = {Direct cost|c1} + {Hours|c5} × {value of time|c4}"],
            "terms": [("rent", "c2", "Median asking rent of the district (observed)", f"{focus}: {fmt(bus['rent'])} AMD"),
                      ("utilities, transport", "c2", "Formula F2 and Formula F6", f"{fmt(bill, 2)} AMD; depends on mode"),
                      ("Direct cost", "c1", "The cash you actually pay", "real money"),
                      ("Cost with time", "c6", "Cash plus the money value of commuting hours (F1)", "\"generalized cost\"")],
            "table": (["Mode", "Rent", "Utilities", "Transport", "Direct cost", "Hours", "Time value", "With time"],
                      [[m, fmt(r["rent"]), fmt(bill), fmt(r["transport"]), fmt(r["direct"]), fmt(r["hours"], 1),
                        fmt(r["hours"] * tv), fmt(r["with_time"])] for m, r in mode_rows]),
            "example": [f"{focus} by bus: hours = {fmt(bus['trip_minutes'], 2)} × {days:g} ÷ 60 = {fmt(bus['hours'], 2)} hours a month",
                        f"Direct = {fmt(bus['rent'])} + {fmt(bill, 2)} + {fmt(bus['transport'])} = **{fmt(bus['direct'], 2)} AMD**",
                        f"With time = {fmt(bus['direct'], 2)} + {fmt(bus['hours'], 2)} × {fmt(tv, 2)} = **{fmt(bus['with_time'])} AMD**",
                        "The table below does the same for all three modes (AMD per month)."],
            "why": "We report **both** totals. The direct cost is the money that leaves your wallet. The cost with time adds the hours you lose, because a cheap flat with a two-hour commute is not really cheap. Keeping them apart avoids counting anything twice.",
        },
        {
            "id": "F8", "title": "The saving compared with Kentron", "where": ("savings", "17–21"),
            "question": "Is a district cheaper than Kentron, and by how much?",
            "formula": ["{Saving|c1} = {Kentron's cost with time|c2} − {the district's cost with time|c3}"],
            "terms": [("Kentron's cost with time", "c2", "Same mode in Kentron; for the taxi we use Kentron by bus", f"bus: {fmt(ken['with_time'])} AMD"),
                      ("the district's cost with time", "c3", "From Formula F7", "per mode"),
                      ("Saving", "c1", "Positive = the district is cheaper; negative = Kentron is cheaper", "AMD per month")],
            "table": (["Mode", "Kentron (with time)", f"{focus} (with time)", "Saving"],
                      [[m, fmt(r["central_total"]), fmt(r["with_time"]), fmt(r["saving"])] for m, r in mode_rows]),
            "example": [f"{focus} by bus: {fmt(bus['central_total'])} − {fmt(bus['with_time'])} = **{fmt(bus['saving'])} AMD** saved each month",
                        f"{focus} by taxi: {fmt(cab['central_total'])} − {fmt(cab['with_time'])} = **{fmt(cab['saving'])} AMD**, the smallest saving of all {len(outside)} comparisons",
                        f"All comparisons with a positive saving: **{summary['cheaper_examples']} of {len(outside)}**"],
            "why": "A person who lives in Kentron is already in the centre and would not take a daily taxi. So the fair comparison for a taxi user is a Kentron renter who takes the bus.",
        },
        {
            "id": "F9", "title": "Break-even value of time", "where": ("threshold", "1–3"),
            "question": "How much would one hour have to be worth before the cheaper district stops being cheaper?",
            "formula": ["{Break-even value of one hour|c1} = {Cash saved per month|c2} ÷ {Extra hours per month|c3}"],
            "terms": [("Cash saved per month", "c2", "Kentron's direct cost − the district's direct cost", "R: −direct_difference"),
                      ("Extra hours per month", "c3", "The district's commuting hours − Kentron's", "R: extra_hours"),
                      ("Break-even value", "c1", "If an hour is worth more than this, Kentron wins", "AMD per hour")],
            "example": [f"Lowest case, {lowest['district']} by {lowest['mode'].lower()}: {fmt(-lowest['direct_difference'])} ÷ {fmt(lowest['extra_hours'], 2)} = **{fmt(be)} AMD per hour**",
                        f"The full average wage is only {fmt(hourly)} AMD per hour, so an hour would have to be worth **{fmt(be / hourly, 1)} times** a full hour's wage."],
            "why": "Dividing money by hours gives \"money per hour\". At exactly this value the extra hours eat the whole cash saving. It answers the worry \"what if our value of time is wrong?\": every district stays cheaper unless time is worth far more than the wage.",
        },
        {
            "id": "F10", "title": "Counting the what-if cases", "where": ("stress", "1–7"),
            "question": "How many what-if cases does the stress test try?",
            "formula": ["{Households|c1} = {2 commuter options|c2} × {3 working-day options|c2} × {4 values of time|c2} × {3 extra-gas options|c2}",
                        "{Cases outside Kentron|c3} = {Households|c1} × {10 districts|c4} × {3 modes|c4}"],
            "terms": [("options", "c2", "1 or 2 commuters; 16, 22 or 26 days; 0/25/50/100% of the wage; 0/75/150 m³ extra gas", "chosen by us"),
                      ("Households", "c1", "Every combination of these settings (`expand.grid`)", f"{households}"),
                      ("Cases outside Kentron", "c3", "Every household in every district and mode", f"{fmt(cases)}")],
            "example": [f"Households = 2 × 3 × 4 × 3 = **{households}**",
                        f"Cases = {households} × {n_districts - 1} × 3 = **{fmt(cases)}**",
                        f"Cases where Kentron is cheaper: **{summary['reversal_rows']}**"],
            "why": "These are what-if cases that **we chose**, not a random sample of real households. We can count how many flip, but we must not call that count a probability.",
        },
    ]
    story = {"focus": focus, "cheaper": summary["cheaper_examples"], "comparisons": len(outside),
             "reversals": summary["reversal_rows"], "cases": cases}
    return cards, story


# --------------------------------------------------------------------------
# Low-level Word helpers
# --------------------------------------------------------------------------

def ordered_insert(parent, child, order: list[str]):
    """Insert child into parent respecting the OOXML child sequence."""
    tag = child.tag
    for existing in list(parent):
        if existing.tag == tag:
            parent.remove(existing)
    position = order.index(tag)
    for index, existing in enumerate(list(parent)):
        if existing.tag in order and order.index(existing.tag) > position:
            parent.insert(index, child)
            return child
    parent.append(child)
    return child


PPR = [qn(f"w:{t}") for t in ("pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
                               "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
                               "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN",
                               "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing",
                               "mirrorIndents", "suppressOverlap", "jc", "textDirection", "textAlignment",
                               "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange")]
TCPR = [qn(f"w:{t}") for t in ("cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap",
                                "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark")]
TBLPR = [qn(f"w:{t}") for t in ("tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
                                 "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders",
                                 "shd", "tblLayout", "tblCellMar", "tblLook")]


def el(tag: str, **attrs):
    element = OxmlElement(tag)
    for key, value in attrs.items():
        element.set(qn(f"w:{key}"), str(value))
    return element


def shd(fill: str):
    return el("w:shd", val="clear", color="auto", fill=fill)


def borders(tag: str, **edges):
    box = OxmlElement(tag)
    for edge in ("top", "left", "bottom", "right"):
        spec = edges.get(edge)
        if spec is None:
            box.append(el(f"w:{edge}", val="nil"))
        else:
            size, color = spec
            box.append(el(f"w:{edge}", val="single", sz=size, space=0 if tag == "w:tcBorders" else 6, color=color))
    return box


def style_para_props(style, *, fill=None, left_bar=None, bottom_line=None):
    ppr = style.element.get_or_add_pPr()
    if fill:
        ordered_insert(ppr, shd(fill), PPR)
    if left_bar or bottom_line:
        edges = {}
        if left_bar:
            edges["left"] = left_bar
        if bottom_line:
            edges["bottom"] = bottom_line
        ordered_insert(ppr, borders("w:pBdr", **edges), PPR)


def set_font(target, name: str, size: float | None = None, bold=None, color: str | None = None, italic=None):
    font = target.font
    font.name = name
    if size is not None:
        font.size = Pt(size)
    if bold is not None:
        font.bold = bold
    if italic is not None:
        font.italic = italic
    if color:
        font.color.rgb = RGBColor.from_string(color)
    owner = getattr(target, "_r", None)
    rpr = (owner if owner is not None else target.element).get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        rfonts.set(qn(f"w:{key}"), name)


def make_table(doc, n_rows: int, widths: list[float], margins=(80, 120, 80, 120)):
    table = doc.add_table(rows=n_rows, cols=len(widths))
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    props = table._tbl.tblPr
    ordered_insert(props, el("w:tblW", type="dxa", w=round(sum(widths) * 1440)), TBLPR)
    ordered_insert(props, el("w:tblInd", type="dxa", w=0), TBLPR)
    ordered_insert(props, el("w:tblLayout", type="fixed"), TBLPR)
    mar = OxmlElement("w:tblCellMar")
    for edge, value in zip(("top", "left", "bottom", "right"), margins):
        mar.append(el(f"w:{edge}", w=value, type="dxa"))
    ordered_insert(props, mar, TBLPR)
    grid = table._tbl.tblGrid
    for col, width in zip(grid.findall(qn("w:gridCol")), widths):
        col.set(qn("w:w"), str(round(width * 1440)))
    for row in table.rows:
        trpr = row._tr.get_or_add_trPr()
        trpr.append(el("w:cantSplit"))
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)
    return table


def style_cell(cell, fill=None, **edges):
    tcpr = cell._tc.get_or_add_tcPr()
    ordered_insert(tcpr, borders("w:tcBorders", **edges), TCPR)
    if fill:
        ordered_insert(tcpr, shd(fill), TCPR)


def keep_table(table, skip_last_row=False):
    rows = table.rows[:-1] if skip_last_row else table.rows
    for row in rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True


def spacer(doc, size=4):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run()
    run.font.size = Pt(size)
    return p


def tight(p, before=0, after=3, keep=False):
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.keep_with_next = keep
    return p


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def rich(p, text: str, size: float | None = None, color: str | None = None):
    """Add text with **bold** and `code` markup."""
    for piece in INLINE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**"):
            run = p.add_run(piece[2:-2])
            run.bold = True
        elif piece.startswith("`") and piece.endswith("`"):
            run = p.add_run(piece[1:-1])
            set_font(run, "Consolas", (size or 11) - 1, color=BLUE)
            continue
        else:
            run = p.add_run(piece)
        if size:
            run.font.size = Pt(size)
        if color:
            run.font.color.rgb = RGBColor.from_string(color)
    return p


def emoji(p, symbol: str, size=12):
    run = p.add_run(symbol + "  ")
    set_font(run, "Segoe UI Emoji", size)
    return run


def box(doc, kind: str, title: str | None = None, body: str | list[str] | None = None, after=True):
    fill, bar, icon, default_title = BOXES[kind]
    table = make_table(doc, 1, [PAGE_W], margins=(100, 180, 100, 160))
    cell = table.cell(0, 0)
    style_cell(cell, fill, left=(36, bar))
    head = cell.paragraphs[0]
    tight(head, 0, 3, keep=True)
    emoji(head, icon)
    label = head.add_run(title or default_title or "")
    set_font(label, "Segoe UI Semibold", 11, color=bar if kind != "explain" else BLUE)
    if body:
        for line in ([body] if isinstance(body, str) else body):
            for part in line.split("\n"):
                rich(tight(cell.add_paragraph(), 0, 3), part, 10.5)
    if after:
        spacer(doc)
    return cell


def hyperlink(paragraph, title: str, *, anchor=None, url=None, color=TEAL, bold=False, size=None):
    link = OxmlElement("w:hyperlink")
    if anchor:
        link.set(qn("w:anchor"), anchor)
    else:
        relation = paragraph.part.relate_to(
            url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
        link.set(qn("r:id"), relation)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    if bold:
        props.append(OxmlElement("w:b"))
    props.append(el("w:color", val=color))
    if size:
        props.append(el("w:sz", val=int(size * 2)))
    props.append(el("w:u", val="single"))
    run.append(props)
    text = OxmlElement("w:t")
    text.text = title
    text.set(qn("xml:space"), "preserve")
    run.append(text)
    link.append(run)
    paragraph._p.append(link)


def mark(paragraph, name: str, identity: int):
    start = el("w:bookmarkStart", name=name, id=identity)
    end = el("w:bookmarkEnd", id=identity)
    paragraph._p.insert(0, start)
    paragraph._p.append(end)


def chip(p, text: str, fill: str, color="FFFFFF"):
    run = p.add_run(f" {text} ")
    set_font(run, "Segoe UI Semibold", 9, color=color)
    run._r.get_or_add_rPr().append(shd(fill))
    p.add_run("  ")
    return run


# --------------------------------------------------------------------------
# Document styles
# --------------------------------------------------------------------------

def configure(doc):
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.top_margin = section.bottom_margin = Inches(0.65)
    section.left_margin = section.right_margin = Inches(0.65)
    section.footer_distance = Inches(0.3)
    normal = doc.styles["Normal"]
    set_font(normal, "Calibri", 11, color="222222")
    normal.paragraph_format.line_spacing = 1.08
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.widow_control = True

    h1 = doc.styles["Heading 1"]
    set_font(h1, "Segoe UI Semibold", 17, bold=False, color="FFFFFF")
    h1.paragraph_format.space_before = Pt(0)
    h1.paragraph_format.space_after = Pt(8)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.left_indent = Inches(0.08)
    style_para_props(h1, fill=TEAL, left_bar=(48, RUST))

    h2 = doc.styles["Heading 2"]
    set_font(h2, "Segoe UI Semibold", 13, bold=False, color=RUST)
    h2.paragraph_format.space_before = Pt(12)
    h2.paragraph_format.space_after = Pt(5)
    h2.paragraph_format.keep_with_next = True
    style_para_props(h2, bottom_line=(6, "E3C9B8"))

    code = doc.styles.add_style(CODE_STYLE, WD_STYLE_TYPE.PARAGRAPH)
    code.base_style = normal
    set_font(code, "Consolas", 9.5, color="1E1E1E")
    fmt_ = code.paragraph_format
    fmt_.line_spacing = 1.0
    fmt_.space_before = fmt_.space_after = Pt(0)
    fmt_.left_indent = Inches(0.42)
    fmt_.first_line_indent = Inches(-0.34)
    fmt_.right_indent = Inches(0.05)
    fmt_.tab_stops.add_tab_stop(Inches(0.42))
    fmt_.widow_control = False
    style_para_props(code, fill="F4F6F8", left_bar=(18, LIGHT))

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = footer.add_run("Yerevan Housing · Code guide   |   Page ")
    set_font(run, "Segoe UI", 8.5, color="777777")
    number = el("w:fldSimple", instr="PAGE")
    footer._p.append(number)
    doc.core_properties.title = "Yerevan Housing: the code, explained"
    doc.core_properties.subject = "Beginner explanation of the R Markdown study"
    doc.core_properties.author = "DS116 research project"


# --------------------------------------------------------------------------
# Content builders
# --------------------------------------------------------------------------

TOKEN = re.compile(r'("(?:[^"\\]|\\.)*")|(%>%|<-)|(\b(?:TRUE|FALSE|NA)\b)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_.][A-Za-z0-9_.]*)(?=\()')


def add_code_line(doc, number: int, line: str):
    p = doc.add_paragraph(style=CODE_STYLE)
    num = p.add_run(str(number))
    num.font.color.rgb = RGBColor(0x9A, 0x9A, 0x9A)
    p.add_run("\t")
    position = 0
    for match in TOKEN.finditer(line):
        if match.start() > position:
            p.add_run(line[position:match.start()])
        text = match.group(0)
        run = p.add_run(text)
        if match.group(1):
            run.font.color.rgb = RGBColor.from_string("2E7D32")
        elif match.group(2):
            run.font.color.rgb = RGBColor.from_string(PURPLE)
            run.bold = True
        elif match.group(3) or match.group(4):
            run.font.color.rgb = RGBColor.from_string(RUST)
        else:
            run.font.color.rgb = RGBColor.from_string(TEAL)
            run.bold = True
        position = match.end()
    if position < len(line):
        p.add_run(line[position:])
    return p


def formula_line(p, markup: str, size=13):
    for piece in re.split(r"(\{[^}]+\})", markup):
        if not piece:
            continue
        if piece.startswith("{"):
            text, key = piece[1:-1].rsplit("|", 1)
            run = p.add_run(text)
            set_font(run, "Cambria", size, bold=True, color=TERM[key])
        else:
            run = p.add_run(piece)
            set_font(run, "Cambria", size, color="333333")


def simple_table(doc, header: list[str], rows: list[list[str]], widths: list[float], head_fill=TEAL):
    table = make_table(doc, len(rows) + 1, widths, margins=(50, 90, 50, 90))
    line = (4, "D5DEE3")
    for r, values in enumerate([header] + rows):
        for c, value in enumerate(values):
            cell = table.cell(r, c)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            fill = head_fill if r == 0 else ("F5F8FA" if r % 2 == 0 else "FFFFFF")
            style_cell(cell, fill, top=line, bottom=line, left=line, right=line)
            p = tight(cell.paragraphs[0], 0, 0)
            if r == 0:
                run = p.add_run(value)
                set_font(run, "Segoe UI Semibold", 9.5, color="FFFFFF")
            else:
                rich(p, value, 9.5)
    spacer(doc)
    return table


def add_formula_card(doc, card: dict, anchors: dict):
    h = doc.add_heading(f"{card['id']}  ·  {card['title']}", 2)
    mark(h, f"formula_{card['id']}", 300 + int(card["id"][1:]))
    p = tight(doc.add_paragraph(), 0, 4, keep=True)
    run = p.add_run(card["question"])
    run.italic = True
    run.font.color.rgb = RGBColor.from_string(GREY)

    cell = box(doc, "formula", after=False)
    for markup in card["formula"]:
        line = tight(cell.add_paragraph(), 3, 3, keep=True)
        line.alignment = WD_ALIGN_PARAGRAPH.CENTER
        formula_line(line, markup)
    spacer(doc).paragraph_format.keep_with_next = True

    p = tight(doc.add_paragraph(), 2, 3, keep=True)
    r = p.add_run("What each part means")
    set_font(r, "Segoe UI Semibold", 10.5, color=BLUE)
    table = make_table(doc, len(card["terms"]), [1.95, 3.15, 1.8], margins=(45, 90, 45, 90))
    line = (4, "E3E3E3")
    for i, (term, key, meaning, value) in enumerate(card["terms"]):
        cells = table.rows[i].cells
        style_cell(cells[0], "FFFFFF", left=(24, TERM[key]), bottom=line)
        style_cell(cells[1], "FFFFFF", bottom=line)
        style_cell(cells[2], "FAFAFA", bottom=line)
        t = tight(cells[0].paragraphs[0], 0, 0)
        tr = t.add_run(term)
        set_font(tr, "Cambria", 10.5, bold=True, color=TERM[key])
        rich(tight(cells[1].paragraphs[0], 0, 0), meaning, 9.5)
        rich(tight(cells[2].paragraphs[0], 0, 0), value, 9.5, color="333333")
    keep_table(table, skip_last_row=True)
    spacer(doc)

    if card.get("table") and card["id"] == "F5":
        header, rows = card["table"]
        simple_table(doc, header, rows, [1.6, 1.8, 1.75, 1.75], head_fill=RUST)
    box(doc, "example", f"Worked example with our real numbers", card["example"])
    if card.get("table") and card["id"] != "F5":
        header, rows = card["table"]
        widths = [1.45] + [(PAGE_W - 1.45) / (len(header) - 1)] * (len(header) - 1)
        simple_table(doc, header, rows, widths, head_fill=GREEN)
    box(doc, "why", None, card["why"])
    label, lines = card["where"]
    p = tight(doc.add_paragraph(), 0, 8)
    r = p.add_run("In the R code: ")
    r.bold = True
    hyperlink(p, f"chunk {label}, lines {lines}", anchor=anchors[label])


def add_cover(doc, story: dict):
    table = make_table(doc, 1, [PAGE_W], margins=(500, 400, 500, 400))
    cell = table.cell(0, 0)
    style_cell(cell, TEAL, left=(48, RUST))
    p = tight(cell.paragraphs[0], 0, 2)
    r = p.add_run("DS116 DATA VISUALIZATION  ·  AUA")
    set_font(r, "Segoe UI Semibold", 10, color="CFE2EC")
    p = tight(cell.add_paragraph(), 8, 4)
    r = p.add_run("Does cheaper housing make life more expensive?")
    set_font(r, "Segoe UI Semibold", 26, color="FFFFFF")
    p = tight(cell.add_paragraph(), 4, 4)
    r = p.add_run("The R code behind our report, explained step by step")
    set_font(r, "Segoe UI", 15, color="FFFFFF")
    p = tight(cell.add_paragraph(), 14, 0)
    r = p.add_run("Rene Vartanian and Gor Sahakyan  ·  data from November 2026")
    set_font(r, "Segoe UI", 11, color="CFE2EC")
    spacer(doc, 10)

    box(doc, "plain", "What is this guide?",
        ["The PDF report hides its code, as the course guidelines ask. This guide shows that code and explains it "
         "**like a friend would**: what each piece does, why it is there, and what it means for our question.",
         "It follows the exact R Markdown chunks in order. The code is copied automatically from the Rmd, never retyped, "
         "so what you read here is exactly what runs. This is a **study aid** for us, the authors; it is not submitted."])

    p = tight(doc.add_paragraph(), 8, 4, keep=True)
    r = p.add_run("The colour boxes in this guide")
    set_font(r, "Segoe UI Semibold", 12, color=BLUE)
    legend = [("plain", "the idea in everyday words"), ("formula", "a formula, with every part in its own colour"),
              ("example", "the same formula with our real numbers"), ("chart", "how to read a chart"),
              ("explain", "what a piece of code does"), ("result", "what R really produced"),
              ("meaning", "what it means for the research question"), ("ask", "a likely exam question, with an answer"),
              ("warn", "a limit we must be honest about")]
    table = make_table(doc, len(legend), [0.5, 6.4], margins=(30, 90, 30, 90))
    for i, (kind, text) in enumerate(legend):
        fill, bar, icon, title = BOXES[kind]
        a, b = table.rows[i].cells
        style_cell(a, fill, left=(36, bar))
        style_cell(b)
        emoji(tight(a.paragraphs[0], 0, 0), icon, 11)
        p = tight(b.paragraphs[0], 0, 0)
        r = p.add_run((title or "Code explanation") + ": ")
        set_font(r, "Calibri", 10.5, bold=True, color=bar if kind != "explain" else BLUE)
        p.add_run(text).font.size = Pt(10.5)
    spacer(doc)
    doc.add_page_break()


def add_big_picture(doc, guide, chunks, story, hypotheses, anchors):
    h = doc.add_heading("The big picture in two minutes", 1)
    mark(h, "big_picture", 1)
    box(doc, "plain", "Our question",
        "Rent in the centre of Yerevan (Kentron) is high. If you work in the centre but rent a cheaper flat farther out, "
        "you pay for the bus, the car or the taxi, and you lose time on the road. **Is the cheaper flat still cheaper "
        "after all that?**")

    p = tight(doc.add_paragraph(), 6, 4, keep=True)
    r = p.add_run("The recipe: five steps from data to answer")
    set_font(r, "Segoe UI Semibold", 12, color=BLUE)
    steps = [("1", "Rent", "What does a flat cost in each district?", TEAL),
             ("2", "Time", "How long is the trip to the centre?", "3F7FA0"),
             ("3", "Bill", "Rent + winter bills + transport", PURPLE),
             ("4", "Compare", "Kentron's month − the district's month", RUST),
             ("5", "Stress", "Can heavy cases flip the answer?", "B65D34")]
    widths = [1.18, 0.25] * 4 + [1.18]
    table = make_table(doc, 1, widths, margins=(90, 60, 90, 60))
    cells = table.rows[0].cells
    for i, (num, word, text, color) in enumerate(steps):
        cell = cells[2 * i]
        style_cell(cell, color)
        p = tight(cell.paragraphs[0], 0, 1)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(f"{num}  {word}")
        set_font(r, "Segoe UI Semibold", 11, color="FFFFFF")
        p = tight(cell.add_paragraph(), 0, 0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        set_font(r, "Calibri", 9, color="FFFFFF")
        if i < len(steps) - 1:
            arrow = cells[2 * i + 1]
            style_cell(arrow)
            arrow.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = tight(arrow.paragraphs[0], 0, 0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run("➜")
            set_font(r, "Segoe UI Symbol", 14, color="999999")
    spacer(doc, 8)

    box(doc, "meaning", "The answer in one breath",
        [f"In our data, **yes**: all **{story['cheaper']} of {story['comparisons']}** district-and-mode comparisons stay "
         f"cheaper than Kentron, even after we give commuting time a money value.",
         f"Only heavy what-if cases (a daily taxi with strong surge, or two commuters working many days in a cold winter) "
         f"make Kentron cheaper: **{story['reversals']}** of the **{story['cases']:,}** cases we tried. "
         f"The hardest district is **{story['focus']}**; we use it as the running example in the formulas."])

    p = tight(doc.add_paragraph(), 6, 4, keep=True)
    r = p.add_run("Our four hypotheses (copied from the report)")
    set_font(r, "Segoe UI Semibold", 12, color=BLUE)
    colors = {"H1": TEAL, "H2": "3F7FA0", "H3": PURPLE, "H4": RUST}
    table = make_table(doc, len(hypotheses), [0.6, 6.3], margins=(60, 90, 60, 90))
    for i, (hyp, text) in enumerate(hypotheses):
        a, b = table.rows[i].cells
        a.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        style_cell(a, colors.get(hyp, TEAL))
        style_cell(b, "F7F9FA" if i % 2 else "FFFFFF", bottom=(4, "E3E3E3"))
        p = tight(a.paragraphs[0], 0, 0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(hyp)
        set_font(r, "Segoe UI Semibold", 12, color="FFFFFF")
        rich(tight(b.paragraphs[0], 0, 0), text, 10)
    spacer(doc)

    doc.add_page_break()
    h = doc.add_heading("Map of the code: which step answers what", 1)
    p = tight(doc.add_paragraph(), 0, 6)
    rich(p, "The Rmd has one code chunk per step. Click a step number to jump to its explanation. "
            "Figures 7 and 8 are in the report's Appendix.")
    table = make_table(doc, len(guide) + 1, [0.55, 3.25, 1.2, 0.85, 1.05], margins=(50, 80, 50, 80))
    header = ["Step", "Question", "Chunk", "Figure", "Tests"]
    figure_no = 0
    line = (4, "D5DEE3")
    for r_i in range(len(guide) + 1):
        cells = table.rows[r_i].cells
        for c in cells:
            c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        if r_i == 0:
            for c, text in zip(cells, header):
                style_cell(c, TEAL)
                run = tight(c.paragraphs[0], 0, 0).add_run(text)
                set_font(run, "Segoe UI Semibold", 9.5, color="FFFFFF")
            continue
        entry, chunk = guide[r_i - 1], chunks[r_i - 1]
        fill = "F5F8FA" if r_i % 2 == 0 else "FFFFFF"
        for c in cells:
            style_cell(c, fill, bottom=line)
        p = tight(cells[0].paragraphs[0], 0, 0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hyperlink(p, str(r_i), anchor=anchors[chunk["label"]], bold=True, size=11)
        rich(tight(cells[1].paragraphs[0], 0, 0), entry["title"], 10)
        run = tight(cells[2].paragraphs[0], 0, 0).add_run(chunk["label"])
        set_font(run, "Consolas", 9, color=BLUE)
        if entry.get("figure"):
            figure_no += 1
            fig = f"Figure {figure_no}"
        else:
            fig = "—"
        tight(cells[3].paragraphs[0], 0, 0).add_run(fig).font.size = Pt(9.5)
        tests = ", ".join(sorted(set(re.findall(r"\bH[1-4]\b", entry["hypothesis"])))) or "—"
        tight(cells[4].paragraphs[0], 0, 0).add_run(tests).font.size = Pt(9.5)
    spacer(doc, 8)


GLOSSARY = [
    ("<-", "Save a result under a name.", "Writing a label on a box and putting the result inside."),
    ("%>%", "The pipe. Read it as \"and then\".", "A conveyor belt: the table moves from one step to the next."),
    ("read.csv", "Open a CSV file as an R table.", "Opening a spreadsheet."),
    ("group_by + summarise", "Make groups, then one summary row per group.", "Sorting ads into piles by district and writing each pile's median on a sticky note."),
    ("mutate", "Add a new column calculated from other columns.", "A new spreadsheet column with a formula."),
    ("filter / select", "Keep only some rows / only some columns.", "The filter button / hiding columns."),
    ("left_join", "Bring matching columns from another table.", "VLOOKUP in Excel."),
    ("rbind", "Stack tables that have the same columns.", "Pasting one list under another."),
    ("ifelse", "If this is true, give A, otherwise B.", "Excel's IF()."),
    ("expand.grid", "Make every combination of a few lists.", "A menu: every starter with every main course."),
    ("function", "Save a calculation to reuse it.", "A recipe card."),
    ("ggplot + aes", "Start a chart; connect columns to x, y and colour.", "Deciding what goes on each axis."),
    ("geom_…", "The shape to draw: boxes, bars, dots, lines, tiles.", "Choosing the chart type."),
    ("facet_wrap", "One small panel per group, same axes.", "Small multiples."),
    ("scale_… / labs", "Colours, axis numbers, titles and labels.", "The finishing touches."),
]


def add_glossary(doc):
    h = doc.add_heading("R in fifteen words", 1)
    mark(h, "glossary", 2)
    rich(tight(doc.add_paragraph(), 0, 6),
         "These words come back again and again. Learn them once and every chunk becomes much easier to read.")
    table = make_table(doc, len(GLOSSARY) + 1, [1.75, 2.75, 2.4], margins=(50, 90, 50, 90))
    line = (4, "D5DEE3")
    for i, row in enumerate([("R word", "What it does", "Think of it as…")] + GLOSSARY):
        cells = table.rows[i].cells
        for j, (cell, text) in enumerate(zip(cells, row)):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if i == 0:
                style_cell(cell, PURPLE)
                run = tight(cell.paragraphs[0], 0, 0).add_run(text)
                set_font(run, "Segoe UI Semibold", 10, color="FFFFFF")
                continue
            style_cell(cell, ("F6F3FA" if i % 2 == 0 else "FFFFFF"), bottom=line)
            run = tight(cell.paragraphs[0], 0, 0).add_run(text)
            if j == 0:
                set_font(run, "Consolas", 10, bold=True, color=BLUE)
            elif j == 2:
                run.italic = True
                run.font.size = Pt(10)
                run.font.color.rgb = RGBColor.from_string(GREY)
            else:
                run.font.size = Pt(10)
    spacer(doc)
    box(doc, "plain", "How to read the code boxes",
        ["Each grey code box shows a few lines of the real code. The small grey numbers on the left are line numbers inside "
         "the chunk; they are **not** part of R. Right under each code box, a 👉 box explains those lines.",
         "Colours in the code: **teal** = a function, **green** = text in quotes, **brown** = a number, "
         "**purple** = the arrows `<-` and the pipe `%>%`."])


def add_chunk(doc, i, chunk, entry, results, figure_no, cards_by_id, anchors):
    h = doc.add_heading(f"Step {i}  ·  {entry['title']}", 1)
    h.paragraph_format.page_break_before = True
    mark(h, anchors[chunk["label"]], 100 + i)
    p = tight(doc.add_paragraph(), 0, 6, keep=True)
    chip(p, f"chunk: {chunk['label']}", BLUE)
    if figure_no:
        chip(p, f"Figure {figure_no}", GREEN)
    for hyp in sorted(set(re.findall(r"\bH[1-4]\b", entry["hypothesis"]))):
        chip(p, f"tests {hyp}", PURPLE)
    for ref in entry.get("formulas", []):
        p.add_run(" ")
        hyperlink(p, f"Formula {ref}", anchor=f"formula_{ref}", color=RUST, bold=True, size=9)

    box(doc, "plain", None, entry["plain"])

    if entry.get("figure"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(ROOT / entry["figure"]), width=Inches(6.2))
        cap = tight(doc.add_paragraph(), 0, 6, keep=True)
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = cap.add_run(f"Figure {figure_no} of the report.")
        set_font(r, "Calibri", 9, italic=True, color=GREY)
        box(doc, "chart", None, entry["read_chart"].split("\n"))

    doc.add_heading("The code, piece by piece", 2)
    lines = chunk["lines"]
    blocks = entry["blocks"]
    for b_i, block in enumerate(blocks):
        first = 1 if b_i == 0 else block["start"]
        last = blocks[b_i + 1]["start"] - 1 if b_i + 1 < len(blocks) else len(lines)
        code_paras = [add_code_line(doc, n, lines[n - 1]) for n in range(first, last + 1)]
        for cp in code_paras:
            cp.paragraph_format.keep_with_next = True
        start, end = block["start"], block["end"]
        title = f"Line {start}" if start == end else f"Lines {start}–{end}"
        spacer(doc, 2).paragraph_format.keep_with_next = True
        box(doc, "explain", title, block["explanation"].split("\n"))

    doc.add_heading("What came out", 2)
    box(doc, "result", None, [f"**Expected:** {entry['expected']}", f"**Actual result:** {results['chunks'][chunk['label']]}"])
    box(doc, "meaning", None, [entry["interpretation"], f"**Research connection:** {entry['hypothesis']}"])
    ask_lines = []
    for qa in entry["ask"]:
        ask_lines.append(f"**Q: {qa['q']}**")
        ask_lines.append(f"A: {qa['a']}")
    box(doc, "ask", None, ask_lines)


def add_closing(doc, references):
    h = doc.add_heading("Reading the results honestly", 1)
    h.paragraph_format.page_break_before = True
    box(doc, "warn", "Medians and quartiles are not confidence intervals",
        "The median is the middle advertised rent. The box in Figure 1 shows the middle half of **these** ads from one agency. "
        "It is not a range that contains the true rent of all Yerevan flats with some probability.")
    box(doc, "warn", "No p-values, on purpose",
        "A p-value needs a random sample and a statistical model. Our ads come from one agency's catalogue (not random), and our "
        "scenarios are cases we chose. So the report does not calculate p-values, and a hypothesis is called \"supported\" only "
        "when the chart shows it in every case it covers.")
    box(doc, "warn", "What-if cases are not probabilities",
        "When the stress test finds some cases where Kentron is cheaper, that is a count of chosen scenarios. It is not the chance "
        "that a real household would save or lose money.")
    box(doc, "warn", "Descriptive, not causal",
        "The charts describe differences between districts. They do not prove that moving a flat to another district would change "
        "its price by that amount. Asking prices, furnishing and flat condition also matter.")
    box(doc, "plain", "About AI assistance",
        "AI assistance was used for planning, code and explanations. We must understand and be able to explain every step "
        "ourselves, and confirm the instructor's AI rules before submission.")

    h = doc.add_heading("References", 1)
    mark(h, "references", 500)
    for row in references:
        p = tight(doc.add_paragraph(), 0, 4)
        p.add_run(f"{row.get('publisher', '')}. {row.get('date', 'Date not stated')}. ")
        hyperlink(p, row.get("title", row.get("url", "Source")), url=row["url"])
        p.add_run(f". Accessed {row.get('accessed', '2026-11-05')}.")


# --------------------------------------------------------------------------
# Verification and main
# --------------------------------------------------------------------------

def verify_saved(docx_path: Path, chunks: list[dict], n_figures: int):
    reopened = Document(docx_path)
    actual = [p.text for p in reopened.paragraphs if p.style.name == CODE_STYLE]
    expected = [f"{i}\t{line}" for chunk in chunks for i, line in enumerate(chunk["lines"], 1)]
    if actual != expected:
        raise ValueError("Actual saved Word code does not match the current Rmd")
    if len(reopened.inline_shapes) != n_figures:
        raise ValueError("Saved companion does not contain every chart image")
    return len(actual)


def build(args):
    root = args.root.resolve()
    chunks = chunks_from_rmd(args.rmd)
    guide = load_json(args.guide)
    results = load_json(args.results)
    cards, story = formula_cards(root, chunks, results)
    validate(chunks, guide, results, root, {c["id"] for c in cards})
    hypotheses = hypotheses_from_rmd(args.rmd)
    if args.check_only:
        print(f"PASS: {len(chunks)} chunks, explained lines, executed narratives, chart files, "
              f"{len(cards)} formula cards whose worked examples match R.")
        return
    references = read_csv(root / "data/sources.csv")
    anchors = {c["label"]: f"chunk_{i:02d}" for i, c in enumerate(chunks, 1)}

    doc = Document()
    configure(doc)
    add_cover(doc, story)
    add_big_picture(doc, guide, chunks, story, hypotheses, anchors)
    add_glossary(doc)

    h = doc.add_heading("Every formula, step by step", 1)
    mark(h, "formulas", 3)
    box(doc, "plain", "Follow one flat-hunter",
        [f"Formulas are easier with real numbers. So we follow **one** example through every formula: a person who rents in "
         f"**{story['focus']}**, the district where the least saving is left. Every number in the green boxes is either "
         "read from our data files or produced by R; the builder of this guide recalculates each one and stops if it "
         "does not match R.",
         "Each formula has a colour code: the same colour in the formula and in the \"What each part means\" table "
         "is the same thing."])
    for card in cards:
        add_formula_card(doc, card, anchors)

    figure_no = 0
    cards_by_id = {c["id"]: c for c in cards}
    for i, (chunk, entry) in enumerate(zip(chunks, guide), 1):
        if entry.get("figure"):
            figure_no += 1
        add_chunk(doc, i, chunk, entry, results, figure_no if entry.get("figure") else 0, cards_by_id, anchors)

    add_closing(doc, references)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(args.output)
    n_fig = sum(1 for e in guide if e.get("figure"))
    count = verify_saved(args.output, chunks, n_fig)
    manifest = {
        "rmd_sha256": digest(args.rmd.read_bytes()),
        "guide_sha256": digest(args.guide.read_bytes()),
        "results_sha256": digest(args.results.read_bytes()),
        "docx_sha256": digest(args.output.read_bytes()),
        "code_style": CODE_STYLE, "number_separator": "TAB", "code_line_paragraphs": count,
        "code_hash_convention": "UTF-8 with normalized LF; chunk terminal LF retained",
        "formula_cards": [c["id"] for c in cards],
        "chunks": [{k: v for k, v in c.items() if k != "lines"} | {"line_count": len(c["lines"])} for c in chunks],
        "figures": [{"path": e["figure"], "sha256": digest((root / e["figure"]).read_bytes())}
                    for e in guide if e.get("figure")],
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Created {args.output}; {len(chunks)} exact chunks, {count} code paragraphs, {n_fig} charts, "
          f"{len(cards)} formula cards checked against R.")
    print("Render and inspect every page before delivery; no visual-validation claim is made here.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--rmd", type=Path, default=ROOT / "Yerevan_Housing_Research.Rmd")
    parser.add_argument("--guide", type=Path, default=Path(__file__).resolve().parent / "companion-guide.json")
    parser.add_argument("--results", type=Path, default=ROOT / "outputs/checks/results.json")
    parser.add_argument("--output", type=Path, default=ROOT / "Yerevan_Housing_Code_Companion.docx")
    parser.add_argument("--manifest", type=Path, default=ROOT / "outputs/checks/companion-manifest.json")
    parser.add_argument("--check-only", action="store_true")
    build(parser.parse_args())


if __name__ == "__main__":
    main()
