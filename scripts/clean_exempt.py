"""Step 1: convert every column that contains 'Exempt' into a numeric column.

Reads the raw loan file from data_raw/ (never changed) and writes
data_clean/hmda_nwa_2020_2024_clean.csv with every original column kept
as text and a new <column>_num column for each converted column, where Exempt
and blank become missing. A column is converted only when every other value
in it is a plain number; any other column that contains Exempt is skipped and
reported. No row is removed. Appends one line per converted column to
output/cleaning_log.md.
"""
import os
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
RAW = f"{ROOT}/data_raw/hmda_lar_nwa_2020_2024_2026-10-27.csv.gz"
OUT = f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
CONTROL = "loan_amount"

df = pd.read_csv(RAW, dtype=str, keep_default_na=False)
rows0, cols0 = df.shape
control0 = pd.to_numeric(df[CONTROL]).sum()

converted, skipped, log_lines = [], [], []
for c in list(df.columns):
    s = df[c]
    n_ex = int((s == "Exempt").sum())
    if n_ex == 0:
        continue
    num = pd.to_numeric(s.where(~s.isin(["Exempt", ""])), errors="coerce")
    n_blank = int((s == "").sum())
    bad = int(((s != "Exempt") & (s != "") & num.isna()).sum())
    if bad:
        skipped.append((c, n_ex, n_blank, bad))
        continue
    df[f"{c}_num"] = num
    converted.append(c)
    log_lines.append(
        f"- {c}: new column {c}_num holds the number; Exempt ({n_ex:,}) and blank "
        f"({n_blank:,}) set to missing; {len(df) - n_ex - n_blank:,} rows converted, "
        f"{n_ex + n_blank:,} rows missing."
    )

df.to_csv(OUT, index=False)

if not os.path.exists(LOG):
    with open(LOG, "w") as f:
        f.write("# Cleaning log\n\nOne line per step: column, what changed, rows affected.\n\n")
with open(LOG, "a") as f:
    f.write("\n".join(log_lines) + "\n")

# checks against the raw file and the written file
raw = pd.read_csv(RAW, dtype=str, keep_default_na=False)
out = pd.read_csv(OUT, dtype=str, keep_default_na=False)
print("rows before/after:", rows0, len(out))
print("cols before/after:", cols0, out.shape[1])
print(f"control total {CONTROL} before/after:", control0, pd.to_numeric(out[CONTROL]).sum())
print("original columns identical to raw:", out[list(raw.columns)].equals(raw))
print("converted:", len(converted), converted)
print("skipped:", skipped)
ir = pd.to_numeric(out["interest_rate_num"].replace("", pd.NA))
print("interest_rate Exempt:", int((raw.interest_rate == "Exempt").sum()),
      "blank:", int((raw.interest_rate == "").sum()),
      "median:", ir.median(), "n:", int(ir.notna().sum()))
