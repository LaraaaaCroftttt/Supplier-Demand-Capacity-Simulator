# Supplier Demand & Capacity Planning Simulator

An interactive Python and Streamlit portfolio project for demand and capacity planning in a fictional automotive electronics supply chain. The simulator evaluates 144 supplier-part-week records across six suppliers, twelve components and twelve planning weeks in Q1 2027.

## Application Dashboard

### Baseline Scenario

![Baseline Dashboard](Dashboard.png)

### Capacity Improvement Scenario (+15%)

![Capacity Improvement](Capacity-Improvement.png)

### Combined Scenario (+20% Demand, +15% Capacity)

![Combined Scenario](Combined-Scenario.png)

### Component-Level Risk Analysis

![Risk Analysis](Risk-Analysis.png)

## Key Business Findings

- The baseline scenario identifies an outstanding backlog of 67,153 units.
- A 15% capacity increase reduces the simulated closing backlog by 83.5%, to 11,068 units.
- On-time fill improves from 79.7% to 94.6% under the capacity improvement scenario.
- A combined scenario of 20% demand growth and 15% capacity improvement results in a closing backlog of 108,204 units.
- Supplier and component-level analysis supports the identification of capacity bottlenecks and prioritization of supplier reviews.

All findings are based on simulated data for a fictional automotive electronics supply chain.

## Features

- Supplier and part filtering
- Demand and capacity what-if analysis
- One-week supplier disruption simulation
- FIFO backlog propagation and on-time fill calculation
- Baseline versus scenario comparison
- Supplier and part-level risk visualization
- Downloadable weekly detail, supplier summaries and scenario comparisons

## Run locally

Requires Python 3 and the packages listed in requirements.txt.

Windows PowerShell:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe generate_data.py
    .\.venv\Scripts\python.exe -m unittest -v
    .\.venv\Scripts\python.exe -m streamlit run app.py

Open http://127.0.0.1:8501 if a browser does not open automatically. Stop the server with Ctrl+C.

## Example scenarios

All suppliers and parts included; no disruption; all quantities are units.

| Metric | Baseline | Demand +20% | Capacity +15% |
|---|---:|---:|---:|
| Demand | 1,714,349 | 2,057,222 | 1,714,349 |
| Capacity | 1,766,548 | 1,766,548 | 2,031,462 |
| Closing backlog | 67,153 | 299,598 | 11,068 |
| On-time fill | 79.75% | 40.23% | 94.59% |
| Capacity used | 93.24% | 99.49% | 83.85% |

The baseline illustrates why aggregate capacity can exceed aggregate demand without eliminating shortages: individual part capacities are dedicated, and weekly capacity cannot be stored for future use. Dune Sensors has the largest baseline closing backlog (22,355 units).

## Calculation logic

For each supplier-part-week, capacity first serves opening backlog and then current demand.

- Total due = opening backlog + current demand.
- Shipped = minimum of total due and available capacity.
- Ending backlog = total due - shipped.
- On-time fill = units fulfilled in their requested week / current demand.
- Capacity used = shipped units / available capacity.
- Closing backlog = sum of final-week backlog across distinct planning pairs.

Horizon rates are calculated from summed numerators and denominators rather than simple averages. The disruption reduces capacity after the general capacity adjustment. Demand rounds half up and available capacity rounds down. Zero denominators are reported as 0%. Five automated tests check flow conservation, scenario monotonicity, input validation, FIFO priority, no capacity pooling and disruption behavior.

## Project files

- app.py — interactive Streamlit dashboard
- planning_model.py — scenario engine and aggregation
- generate_data.py — reproducible fictional dataset generator
- capacity_data.csv — generated example data
- test_planning_model.py — automated unit tests
- requirements.txt — dependencies
- .streamlit/config.toml — local application settings
- .gitignore — excludes virtual environments and temporary files

## Limitations

This educational model uses simulated data only; it is not based on any employer's confidential information. It assumes zero initial backlog, no opening inventory, dedicated supplier-part capacity, no early production, no capacity sharing, and no transport delays. It is not a real-time ERP system, optimization model, or operational recommendation engine.
