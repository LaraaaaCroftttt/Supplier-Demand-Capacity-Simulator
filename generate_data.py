"""Recreate the fictional 12-week supplier planning dataset."""
from datetime import date, timedelta
from pathlib import Path
import csv
import random

BASE = Path(__file__).resolve().parent
# Each part has one dedicated fictional supplier. Capacities cannot be shared.
PARTS = [
    ("SUP-01", "Aster Components", "EC-1001", "Power MOSFET", "High", 11800, 11500),
    ("SUP-01", "Aster Components", "EC-1002", "Gate driver IC", "High", 7900, 9800),
    ("SUP-02", "Boreal Circuits", "EC-1003", "Microcontroller", "High", 9400, 9200),
    ("SUP-02", "Boreal Circuits", "EC-1004", "Voltage regulator", "Standard", 7300, 9000),
    ("SUP-03", "Cedar Passives", "EC-1005", "Ceramic capacitor", "Standard", 26800, 33500),
    ("SUP-03", "Cedar Passives", "EC-1006", "Power inductor", "High", 8600, 10300),
    ("SUP-04", "Dune Sensors", "EC-1007", "Current sensor", "High", 10200, 9400),
    ("SUP-04", "Dune Sensors", "EC-1008", "Temperature sensor", "Standard", 5800, 7000),
    ("SUP-05", "Ember Interconnect", "EC-1009", "Board connector", "Standard", 15500, 18200),
    ("SUP-05", "Ember Interconnect", "EC-1010", "Terminal assembly", "Standard", 13200, 15100),
    ("SUP-06", "Fjord Power", "EC-1011", "IGBT module", "High", 7600, 7600),
    ("SUP-06", "Fjord Power", "EC-1012", "DC link capacitor", "High", 5900, 7000),
]
PROFILE = (0.94, 1.02, 1.06, 1.13, 1.18, 1.15, 1.06, 1.21, 1.24, 1.15, 1.08, 0.98)
HEADER = ("week", "supplier_id", "supplier", "part_number", "component",
          "criticality", "demand_units", "capacity_units")


def generate(path=BASE / "capacity_data.csv"):
    rng = random.Random(42)
    start = date(2027, 1, 4)
    rows = []
    for i, factor in enumerate(PROFILE):
        week = (start + timedelta(weeks=i)).isoformat()
        for sid, supplier, pn, component, criticality, demand, capacity in PARTS:
            # Small weekly fluctuations and two planned capacity reductions.
            maintenance = 0.84 if (sid == "SUP-02" and i == 4 or
                                   sid == "SUP-04" and i == 8) else 1.0
            d = round(demand * factor * rng.uniform(.96, 1.04))
            c = round(capacity * maintenance * rng.uniform(.97, 1.03))
            rows.append((week, sid, supplier, pn, component, criticality, d, c))
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerows(rows)
    print(f"Generated {len(rows)} fictional supplier-part-week records.")
    return len(rows)


if __name__ == "__main__":
    generate()
