"""Run with python -m unittest -v. No extra test package required."""
import unittest
from pathlib import Path
import pandas as pd
from planning_model import validate_data, run_scenario, summarize, weekly_summary, load_data


def small():
    rows = []
    # Part A builds 20 backlog in week 1, serves it in week 2.
    # Part B has plenty of unused capacity; it cannot help unrelated A.
    for sid, part, demand, capacity in [
        ("S1", "A", [100, 50, 60], [80, 90, 60]),
        ("S2", "B", [30, 30, 30], [100, 100, 100]),
    ]:
        for i, wk in enumerate(["2027-01-04", "2027-01-11", "2027-01-18"]):
            rows.append(dict(week=wk, supplier_id=sid, supplier=sid, part_number=part,
                             component=part, criticality="High",
                             demand_units=demand[i], capacity_units=capacity[i]))
    return pd.DataFrame(rows)


class PlanningTests(unittest.TestCase):
    def test_fifo_and_no_pooling(self):
        plan = run_scenario(small())
        a = plan[plan.part_number.eq("A")]
        self.assertEqual(a.ending_backlog.tolist(), [20, 0, 0])
        self.assertEqual(a.backlog_shipped.tolist(), [0, 20, 0])
        self.assertEqual(a.on_time_units.tolist(), [80, 50, 60])
        first = weekly_summary(plan).iloc[0]
        self.assertEqual(first.closing_backlog, 20)  # despite total capacity > demand
        self.assertGreater(first.unused_capacity, 0)

    def test_balance_and_aggregation(self):
        data = load_data(Path(__file__).parent / "capacity_data.csv")
        p = run_scenario(data)
        self.assertEqual(len(p), 144)
        self.assertTrue((p.opening_backlog + p.scenario_demand ==
                         p.shipped_units + p.ending_backlog).all())
        self.assertTrue((p.shipped_units <= p.scenario_capacity).all())
        self.assertTrue((p.newly_late + p.on_time_units == p.scenario_demand).all())
        overall = summarize(p).iloc[0]
        self.assertEqual(overall.demand, overall.shipped + overall.closing_backlog)
        self.assertEqual(overall.closing_backlog, weekly_summary(p).iloc[-1].closing_backlog)
        self.assertLessEqual(overall.capacity_used_pct, 100)

    def test_scenario_monotonicity(self):
        base = summarize(run_scenario(small())).iloc[0]
        surge = summarize(run_scenario(small(), demand_change=20)).iloc[0]
        relief = summarize(run_scenario(small(), capacity_change=20)).iloc[0]
        self.assertGreaterEqual(surge.newly_late, base.newly_late)
        self.assertLessEqual(relief.newly_late, base.newly_late)

    def test_outage_and_zero_capacity(self):
        p = run_scenario(small(), disruption_supplier="S1",
                         disruption_week="2027-01-04", disruption_pct=100)
        first = p[p.part_number.eq("A")].iloc[0]
        self.assertEqual(first.scenario_capacity, 0)
        self.assertEqual(first.shipped_units, 0)
        self.assertEqual(first.ending_backlog, 100)
        self.assertEqual(first.capacity_used_pct, 0)

    def test_reject_invalid_data(self):
        base = small()
        for broken in [base.iloc[:-1], pd.concat([base, base.iloc[:1]]),
                       base.assign(capacity_units=-1), base.assign(demand_units=0.5)]:
            with self.assertRaises(ValueError):
                validate_data(broken)


if __name__ == "__main__":
    unittest.main()
