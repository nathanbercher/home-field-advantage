"""Write output/county_table.xlsx from data_clean/county_table.csv.

Adds row_number (1..n) as the first column; GEOID and USPS are written as text cells,
the population columns as numbers; missing values stay empty cells.
Run with: .venv/bin/python -I scripts/write_county_table_xlsx.py
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
d = pd.read_csv(f"{ROOT}/data_clean/county_table.csv", dtype={"GEOID": str, "USPS": str, "NAME": str})
d.insert(0, "row_number", range(1, len(d) + 1))
with pd.ExcelWriter(f"{ROOT}/output/county_table.xlsx", engine="openpyxl") as w:
    d.to_excel(w, sheet_name="county_table", index=False)
    ws = w.sheets["county_table"]
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=3):
        for c in row:
            c.number_format = "@"
