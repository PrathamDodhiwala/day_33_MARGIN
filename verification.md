# Verification
- 36 monthly reconciliation differences checked in Python; all within 1e-8 lakh.
- Seven workbook reconciliation checks inspected with artifact_tool; maximum absolute difference 1.71e-12 lakh.
- Formula cells: 3658; cached formula error cells: 0.
- Integer pilot solved by scipy.optimize.milp; feasibility checked.
- No separate full formula-by-formula numerical comparison or desktop Excel test. Application acceptance cases pending.
