# Sprint 2 — Data + Financial Model

## Sprint Goal

Data + Financial Model.

## Completed

- Datasets for regions, programmes, competitor offers and historical indicators.
- Data validation for structure, missing values, numeric ranges, statuses and historical calculations.
- Financial calculations for a Region × Program combination.
- Automated tests.
- Streamlit MVP.

## Data

- 3 regions
- 5 programmes
- 45 competitor observations
- 15 historical observations

All current data is **DEMO**.

## Financial Model

- **Expected Students:** group capacity × expected fill rate, rounded to a whole student.
- **Market Price:** mean, median, minimum, maximum and count of comparable competitor offers.
- **Required Price:** cost per student adjusted for target margin.
- **Recommended Price:** the higher of required price and market median, capped by the regional price limit.
- **Revenue:** recommended price × expected students.
- **Costs:** fixed costs + variable cost per expected student.
- **Profit:** revenue − total costs.
- **Margin:** profit / revenue.
- **Break-even:** minimum student count to cover fixed costs, rounded up.

## Sprint Result

Sprint 2 produced a working financial assessment module for a Region × Program combination.

The result becomes an input for the scoring model planned for Sprint 3.
