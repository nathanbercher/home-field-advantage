"""Step 2: convert debt_to_income_ratio into a numeric column.

Reads data_clean/hmda_nwa_2020_2024_clean.csv (made by clean_exempt.py)
and adds debt_to_income_ratio_num: each band becomes the midpoint of its range,
a plain number stays as the number it shows, and Exempt and blank become
missing. The two open-ended bands use the bound itself (<20% -> 20, >60% -> 60).
The original column is kept and no row is removed. Appends one line to
output/cleaning_log.md.
"""
import pandas as pd

ROOT = "/Users/nathanbercher/fda1-housing"
FILE = f"{ROOT}/data_clean/hmda_nwa_2020_2024_clean.csv"
LOG = f"{ROOT}/output/cleaning_log.md"
COL = "debt_to_income_ratio"
CONTROL = "loan_amount"

BANDS = {"<20%": 20.0, "20%-<30%": 25.0, "30%-<36%": 33.0, "50%-60%": 55.0, ">60%": 60.0}

df = pd.read_csv(FILE, dtype=str, keep_default_na=False)
rows0, cols0 = df.shape
control0 = pd.to_numeric(df[CONTROL]).sum()

s = df[COL]
plain = pd.to_numeric(s.where(~s.isin(list(BANDS) + ["Exempt", ""])), errors="coerce")
unknown = s[~s.isin(list(BANDS) + ["Exempt", ""]) & plain.isna()]
assert unknown.empty, unknown.value_counts().to_dict()
df[f"{COL}_num"] = s.map(BANDS).fillna(plain)

counts = s.where(s.isin(list(BANDS) + ["Exempt", ""]), "plain number").value_counts()
n_ex, n_blank = int(counts.get("Exempt", 0)), int(counts.get("", 0))
n_missing = int(df[f"{COL}_num"].isna().sum())
band_text = "; ".join(f"{b} -> {BANDS[b]:g} ({int(counts.get(b, 0)):,})" for b in BANDS)
with open(LOG, "a") as f:
    f.write(
        f"- {COL}: new column {COL}_num; bands to midpoints ({band_text}); "
        f"{int(counts.get('plain number', 0)):,} plain numbers kept as shown; Exempt ({n_ex:,}) and blank "
        f"({n_blank:,}) set to missing; {len(df) - n_missing:,} rows converted, {n_missing:,} rows missing.\n"
    )

df.to_csv(FILE, index=False)

out = pd.read_csv(FILE, dtype=str, keep_default_na=False)
print("value counts:", counts.to_dict())
print("rows before/after:", rows0, len(out))
print("cols before/after:", cols0, out.shape[1])
print(f"control total {CONTROL} before/after:", control0, pd.to_numeric(out[CONTROL]).sum())
print("plain number range:", plain.min(), plain.max(), "distinct", plain.nunique())
print("missing in new column:", n_missing)
print("original column unchanged vs step-1 file:", out[COL].equals(s))
