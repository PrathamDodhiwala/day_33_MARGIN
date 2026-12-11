# Assumptions and limitations
- All product and customer records are synthetic allocations of historical monthly amounts. No actual customer, factory or transaction evidence exists.
- Day 31 annual and Day 32 FY2026 monthly revenue, COGS and cash operating expenses retained. Depreciation separately allocated at 80/12 each month. Interest and tax outside operating profitability.
- Production equals sales; finished goods and WIP unchanged. Prior total inventory increase is assumed to represent raw material holdings. No full inventory valuation or cash flow rebuild.
- Fixed factory overhead uses actual machine-hour allocation for internal profitability, not statutory normal-capacity absorption. All depreciation retained below EBITDA for Day 31 continuity.
- Capacity is an illustrative monthly product limit (135% of reference base quantity, rounded upward); capacity in sales rows apportioned by segment. Shared-resource optimisation is a separate pilot run, not annual production plan. Minimum/maximum demand in product master refer to that pilot.
- Price and volume responses are explicitly set, not estimated. No demand elasticity, capacity capex, tax or incremental financing analysis.
- Workbook fixed costs link to allocation formulas; driver values are baseline snapshots. Rebuild driver weights for a changed historical mix; CSVs are fixed exports.
- Excel scenario models are sensitivities and do not enforce capacity/demand automatically. Application must flag infeasible inputs; optimisation example enforces constraints.
- No application output supplied yet. Financial workbook inspected with artifact_tool; desktop Excel and full application tests not executed. Data dictionary uses schema labels; detailed definitions are in methodology and handoff.
