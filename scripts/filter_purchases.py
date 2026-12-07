"""Filter steps 8 to 11: keep originated, 1-unit, principal-residence home purchases.

Reads data_clean/hmda_nwa_2020_2024_clean.csv and keeps, in this order, rows
where action_taken is 1, then total_units is 1, then occupancy_type is 1, then
loan_purpose is 1. Saves data_clean/hmda_nwa_purchases.csv and appends one line
per filter to output/cleaning_log.md (run after write_cleaning_log.py).
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
LOG = f"{ROOT}/output/cleaning_log.md"
df = pd.read_csv(f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv", dtype=str, keep_default_na=False)

def total(d):
    return pd.to_numeric(d["loan_amount"]).sum()

print(f"start: rows {len(df):,}, columns {df.shape[1]}, loan_amount total {total(df):,.0f}")
lines = []
for i, (col, label) in enumerate([("action_taken", "loan originated"), ("total_units", "1 unit"),
                                  ("occupancy_type", "principal residence"), ("loan_purpose", "home purchase")], start=8):
    before = len(df)
    df = df[df[col] == "1"]
    print(f"{col} == 1 ({label}): rows before {before:,}, after {len(df):,}, columns {df.shape[1]}, loan_amount total {total(df):,.0f}")
    lines.append(f"{i}. {col}: filter, keep rows where {col} is 1 ({label}); rows before {before:,}, after {len(df):,}, removed {before - len(df):,}.")

df.to_csv(f"{ROOT}/data_clean/hmda_nwa_purchases.csv", index=False)
with open(LOG, "a") as f:
    f.write("\n".join(lines) + "\n")

out = pd.read_csv(f"{ROOT}/data_clean/hmda_nwa_purchases.csv", dtype=str, keep_default_na=False)
print("saved rows", len(out), "columns", out.shape[1])
ir = pd.to_numeric(out["interest_rate_num"].replace("", pd.NA))
g = ir.groupby(out["activity_year"])
print("interest_rate_num median by year:", g.median().to_dict())
print("interest_rate_num non-missing by year:", g.count().to_dict(), "| missing:", int(ir.isna().sum()), "of", len(out))
print("overall interest_rate median:", ir.median())
print("loan_amount median:", pd.to_numeric(out["loan_amount"]).median())
print("rows by year:", out.activity_year.value_counts().sort_index().to_dict())
